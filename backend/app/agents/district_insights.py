"""Read-only district projections. Keep historical and operational populations separate."""

from collections import Counter, defaultdict
from datetime import timedelta
from statistics import median

from sqlalchemy import func, select

from backend.app.agents.civic import MIN_GROUP, day, eligible
from backend.app.agents.incident_matching import locality_key as sql_locality
from backend.app.agents.locality_catalog import locality_index
from backend.app.models.registry import (
    CitizenDispute,
    Department,
    Grievance,
    GrievanceCategory,
    ResolutionRecord,
)
from backend.app.services.worker_isolation import case_filter


def disclose(count):
    return count if count >= MIN_GROUP else None


def historical_view(rows, *, start=None, end=None, department=None, category=None, status=None):
    """Filter before aggregation. Never include free text or street-level coordinates."""
    source = eligible(rows)
    areas = defaultdict(list)
    durations = []
    feedback = Counter()
    slow = 0
    selected = 0
    for row in source:
        submitted = day(row["submission_date"])
        if (
            (start and submitted < start)
            or (end and submitted > end)
            or (department and row["department_id"] != department)
            or (category and row["category_id"] != category)
            or (status and row["status"] != status)
        ):
            continue
        selected += 1
        duration = None
        if row.get("resolution_date") and row["status"] in ("Resolved", "Closed"):
            duration = (day(row["resolution_date"]) - submitted).days
            if duration >= 0:
                durations.append(duration)
                slow += int(duration > int(row["sla_days"]))
            if row.get("citizen_feedback") in {"Satisfied", "Partially satisfied", "Not satisfied"}:
                feedback[row["citizen_feedback"]] += 1
        areas[row["broad_location_taluka"]].append((row, submitted, duration))
    hotspots = []
    for area, reports in sorted(areas.items()):
        if len(reports) < MIN_GROUP:
            continue
        dates = [submitted for _, submitted, _ in reports]
        counts = Counter(r["category_id"] for r, _, _ in reports)
        frequent = sorted(k for k, n in counts.items() if n >= MIN_GROUP)
        late = sum(d is not None and d > int(r["sla_days"]) for r, _, d in reports)
        hotspots.append(
            {
                "area": area,
                "count": len(reports),
                "start": min(dates),
                "end": max(dates),
                "category": category or "All categories",
                "recurrence_candidate": bool(frequent),
                "recurring_categories": frequent,
                "late": disclose(late),
                "departments": sorted(
                    k
                    for k, n in Counter(r["department_id"] for r, _, _ in reports).items()
                    if n >= MIN_GROUP
                ),
            }
        )
    return {
        "hotspots": sorted(hotspots, key=lambda x: -x["count"]),
        "departments": sorted({r["department_id"] for r in source}),
        "categories": sorted({(r["category_id"], r["subcategory"]) for r in source}),
        "statuses": sorted({r["status"] for r in source}),
        "sample": disclose(selected),
        "dated_resolutions": disclose(len(durations)),
        "median_days": median(durations) if len(durations) >= MIN_GROUP else None,
        "late": disclose(slow),
        "feedback": {
            label: disclose(feedback[label])
            for label in ("Satisfied", "Partially satisfied", "Not satisfied")
        },
    }


def detect_spikes(groups, catalog):
    """Map exact, unambiguous catalog matches only. Never echo an entered location."""
    areas = defaultdict(lambda: [0, 0])
    for key, category, current, previous in groups:
        matches = catalog.get(key, {})
        if len(matches) != 1:
            continue
        _, taluka = next(iter(matches.values()))
        totals = areas[(taluka, category)]
        totals[0] += current
        totals[1] += previous
    signals = []
    for (area, category), (current, previous) in sorted(areas.items()):
        baseline = previous / 4
        if current >= max(MIN_GROUP, 2 * baseline, baseline + 3):
            signals.append(
                {
                    "area": area,
                    "category": category,
                    "count": current,
                    "weekly_average": baseline if previous >= MIN_GROUP else None,
                }
            )
    return sorted(signals, key=lambda item: -item["count"])[:25]


async def operations_view(db, rows, now):
    """Seven complete rolling days vs the previous four weeks, plus 35-day outcomes."""
    start = now - timedelta(days=35)
    boundary = now - timedelta(days=7)
    clean = (
        select(
            Grievance.id.label("gid"),
            Grievance.status,
            Grievance.submitted_at,
            Grievance.locality_code,
            GrievanceCategory.source_category_id.label("category"),
        )
        .join(GrievanceCategory, Grievance.category_id == GrievanceCategory.id)
        .where(
            case_filter(),
            Grievance.source_grievance_id.is_(None),
            Grievance.submitted_at >= start,
            Grievance.submitted_at < now,
            Grievance.is_sensitive.is_(False),
            Grievance.identity_hidden.is_(False),
            GrievanceCategory.sensitive.is_(False),
            GrievanceCategory.identity_hiding.is_(False),
            GrievanceCategory.policy_metadata["record"]["sensitive"].astext == "FALSE",
            GrievanceCategory.policy_metadata["record"]["identity_hiding"].astext == "FALSE",
        )
        .subquery()
    )
    catalog = locality_index(eligible(rows))
    key = sql_locality(clean.c.locality_code)
    groups = await db.execute(
        select(
            key,
            clean.c.category,
            func.count().filter(clean.c.submitted_at >= boundary),
            func.count().filter(clean.c.submitted_at < boundary),
        )
        .where(key.in_(list(catalog)), clean.c.category.is_not(None))
        .group_by(key, clean.c.category)
    )
    # District-only totals are separate from privacy-filtered geographic warnings.
    operational = select(Grievance.id.label("gid"), Grievance.status,
        Grievance.submitted_at, Grievance.category_id).where(
        case_filter(), Grievance.source_grievance_id.is_(None),
        Grievance.submitted_at < now).subquery()
    confirmed = (
        select(ResolutionRecord.id)
        .where(
            ResolutionRecord.grievance_id == operational.c.gid,
            ResolutionRecord.citizen_confirmed.is_(True),
        )
        .exists()
    )
    disputed = select(CitizenDispute.id).where(CitizenDispute.grievance_id == operational.c.gid).exists()
    quality = (
        await db.execute(
            select(
                func.count().filter((operational.c.status == "closed") & confirmed),
                func.count().filter(disputed),
                func.count().filter(operational.c.status == "reopened"),
            ).select_from(operational)
        )
    ).one()
    group_rows = list(groups)
    warnings = detect_spikes(group_rows, catalog)
    matched = sum(current + previous for location, category, current, previous in group_rows if len(catalog.get(location, {})) == 1)
    category_rows = (await db.execute(
        select(GrievanceCategory.id, GrievanceCategory.name, Department.name,
               func.count(operational.c.gid),
               func.count(operational.c.gid).filter(operational.c.submitted_at >= boundary))
        .select_from(GrievanceCategory)
        .outerjoin(Department, Department.id == GrievanceCategory.responsible_department_id)
        .outerjoin(operational, operational.c.category_id == GrievanceCategory.id)
        .group_by(GrievanceCategory.id, GrievanceCategory.name, Department.name)
        .order_by(func.count(operational.c.gid).desc(), GrievanceCategory.name)
    )).all()
    department_rows = (await db.execute(
        select(Department.id, Department.name, func.count(operational.c.gid))
        .select_from(Department)
        .outerjoin(GrievanceCategory, GrievanceCategory.responsible_department_id == Department.id)
        .outerjoin(operational, operational.c.category_id == GrievanceCategory.id)
        .group_by(Department.id, Department.name)
        .order_by(Department.name)
    )).all()
    total = await db.scalar(select(func.count()).select_from(clean))
    operational_total = await db.scalar(select(func.count()).select_from(operational))
    category_trends = [
        {"id": str(cid), "category": name, "department": department, "count": count, "recent_count": recent}
        for cid, name, department, count, recent in category_rows
    ]
    return {
        "start": start,
        "end": now,
        "warnings": warnings,
        "eligible_reports": total or 0,
        "operational_total": operational_total or 0,
        "department_totals": [{"id": str(did), "department": name, "count": count} for did, name, count in department_rows],
        "unmapped_department_total": (operational_total or 0) - sum(count for _, _, count in department_rows),
        "matched_reports": matched,
        "category_trends": category_trends,
        "preventive_recommendations": [
            {**warning, "action": "investigate recurring service disruption", "approval_required": True,
             "execution_authorized": False, "provenance": "operational_grievance_aggregates"}
            for warning in warnings
        ],
        "confirmed": quality[0],
        "disputed": quality[1],
        "reopened": quality[2],
    }
