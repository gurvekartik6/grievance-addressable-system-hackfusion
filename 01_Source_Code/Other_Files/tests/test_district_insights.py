from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace as NS

import pytest
from fastapi import HTTPException

from backend.app.agents.civic import simulate
from backend.app.agents.district_insights import detect_spikes, historical_view
from backend.app.agents.intake_hints import review_priority
from backend.app.agents.locality_catalog import locality_index
from backend.app.api.v1.endpoints.civic import early_warning, explore
from backend.app.services.citizen_updates import public_deadline


def case(**changes):
    return {
        "category_id": "NEW",
        "department_id": "PUBLIC",
        "subcategory": "Street furniture",
        "sensitive": "FALSE",
        "identity_hiding": "FALSE",
        "data_origin": "SYNTHETIC_DEMO",
        "broad_location_taluka": "River",
        "broad_location_locality": "North",
        "submission_date": "09-03-2026",
        "resolution_date": "14-03-2026",
        "sla_days": "4",
        "status": "Closed",
        "citizen_feedback": "Not satisfied",
        "complaint_text": "Private test description",
        **changes,
    }


def test_filtered_history_uses_only_eligible_records_and_measures_feedback():
    rows = [case() for _ in range(5)]
    for changes in (
        {"sensitive": "TRUE"},
        {"identity_hiding": "TRUE"},
        {"data_origin": "LIVE"},
        {"department_id": "B"},
        {"category_id": "X"},
        {"status": "Submitted"},
        {"submission_date": "11-03-2026"},
    ):
        rows.append(case(**changes))
    result = historical_view(
        rows,
        start=date(2026, 3, 9),
        end=date(2026, 3, 9),
        department="PUBLIC",
        category="NEW",
        status="Closed",
    )
    assert result["sample"] == result["late"] == result["median_days"] == 5
    assert result["feedback"]["Not satisfied"] == 5
    assert result["feedback"]["Satisfied"] is None
    assert result["hotspots"][0]["area"] == "River"
    assert "North" not in str(result) and "Private" not in str(result)
    assert not historical_view(rows[:4])["hotspots"]
    assert historical_view([case(resolution_date="")] * 5)["median_days"] is None


def test_warning_excludes_ambiguous_and_unknown_localities():
    catalog = locality_index(
        [
            case(),
            case(broad_location_locality="Bank"),
            case(broad_location_locality="Bank", broad_location_taluka="Hill"),
        ]
    )
    warnings = detect_spikes(
        [
            ("north", "NEW", 8, 12),
            ("north", "OTHER", 6, 20),
            ("bank", "NEW", 100, 0),
            ("private", "NEW", 10, 0),
        ],
        catalog,
    )
    assert warnings == [{"area": "River", "category": "NEW", "count": 8, "weekly_average": 3}]
    assert not detect_spikes([("north", "NEW", 4, 0)], catalog)


@pytest.mark.asyncio
async def test_admin_permission_and_date_order_checked_before_queries():
    actor = NS(user_id=1, allows=lambda *args: False)
    for endpoint in (early_warning, explore):
        with pytest.raises(HTTPException) as exc:
            await endpoint(actor=actor, db=None)
        assert exc.value.status_code == 403
    actor.allows = lambda cap: cap == "intelligence:admin"
    with pytest.raises(HTTPException) as exc:
        await explore(start=date(2026, 3, 10), end=date(2026, 3, 9), actor=actor, db=None)
    assert exc.value.status_code == 422


def test_capacity_outage_and_shift_have_distinct_effects():
    args = (120, 5, 6, 20, 7, "synthetic")
    outage = simulate(*args, department_unavailable=True)
    assert outage["capacity_per_day"] == 0
    assert outage["initial_queue_service_days"] is None and outage["scenario_sla_risk"]
    assert outage["projected_week"] == 260 and outage["baseline_week"] == 50
    backup = simulate(*args, department_unavailable=True, staff_change=2)
    assert backup["projected_week"] == 176 and backup["effective_staff"] == 2
    assert simulate(*args, staff_change=-1, extra_arrivals=4)["projected_week"] == 120
    assert simulate(*args, revised_sla_days=1)["scenario_sla_risk"]
    with pytest.raises(ValueError):
        simulate(*args, staff_change=-6)


def test_deadline_state_never_describes_closed_case_as_active():
    now = datetime.now(UTC)
    g = NS(status="assigned", due_at=now - timedelta(hours=1))
    assert public_deadline(g, None, now)["state"] == "overdue"
    sla = NS(target_at=now + timedelta(hours=12), status="warning")
    assert public_deadline(g, sla, now)["state"] == "warning"
    g.status = "closed"
    assert public_deadline(g, None, now)["state"] == "completed"


@pytest.mark.parametrize("word", ["urgent", "तातडीने", "तुरंत"])
def test_explicit_urgency_raises_review_priority_only(word):
    assert review_priority("low", word) == "high"
    assert review_priority("critical", word) == "critical"
