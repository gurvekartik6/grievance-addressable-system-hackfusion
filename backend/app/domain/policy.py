"""Versioned policy contract; advisory signals never authorize real-world closure."""
import math

LEGACY = {"schema_version": 1, "require_human_review": True}
ROUTINE_KEYS = {"schema_version", "require_human_review", "routine_tool", "minimum_confidence"}
DEPARTMENT_KEYS = {"policy_type", "schema_version", "department_id", "department_code", "categories"}


def _valid_category(item):
    if not isinstance(item, dict):
        return False
    return (
        isinstance(item.get("code"), str) and bool(item["code"].strip())
        and isinstance(item.get("name"), str) and bool(item["name"].strip())
        and type(item.get("sla_days")) is int and 1 <= item["sla_days"] <= 365
        and type(item.get("warning_hours")) is int and 1 <= item["warning_hours"] <= 720
        and item.get("priority") in {"low", "normal", "medium", "high", "critical"}
        and isinstance(item.get("required_documents"), list)
        and len(item["required_documents"]) <= 3
        and all(isinstance(value, str) and value.strip() for value in item["required_documents"])
        and len({value.strip().casefold() for value in item["required_documents"]}) == len(item["required_documents"])
        and type(item.get("sensitive")) is bool
        and type(item.get("identity_hiding")) is bool
        and type(item.get("auto_resolution_allowed")) is bool
        and type(item.get("require_human_review")) is bool
        and type(item.get("escalation_days")) is int and 0 <= item["escalation_days"] <= 365
    )


def supported(rules):
    if rules == LEGACY:
        return True
    if not isinstance(rules, dict):
        return False
    if rules.get("policy_type") == "department_scoped":
        if set(rules) != DEPARTMENT_KEYS or rules.get("schema_version") != 1:
            return False
        categories = rules.get("categories")
        if not isinstance(categories, list) or not categories:
            return False
        codes = [str(item.get("code") or "").strip().upper() for item in categories if isinstance(item, dict)]
        return len(codes) == len(categories) and len(codes) == len(set(codes)) and all(_valid_category(item) for item in categories)
    if set(rules) != ROUTINE_KEYS:
        return False
    threshold = rules["minimum_confidence"]
    return (type(rules["schema_version"]) is int and rules["schema_version"] == 2
            and rules["require_human_review"] is False
            and rules["routine_tool"] == "isolated_mock_fulfillment"
            and type(threshold) in (int, float) and math.isfinite(threshold)
            and 0.85 <= threshold <= 1.0)


def category_policy(rules, category):
    """Return the effective department-scoped category settings, if present."""
    if not isinstance(rules, dict) or rules.get("policy_type") != "department_scoped":
        return {}
    if not supported(rules):
        raise ValueError("Unsupported department policy")
    code = str(getattr(category, "code", "")).strip().upper()
    matches = [item for item in rules["categories"] if item["code"].strip().upper() == code]
    if len(matches) != 1:
        raise ValueError("Department policy does not contain the grievance category")
    return matches[0]


def evaluate(rules, grievance, category):
    if not supported(rules):
        raise ValueError("Unsupported policy")
    sensitive = bool(grievance.is_sensitive or category.sensitive or grievance.identity_hidden or category.identity_hiding)
    if isinstance(rules, dict) and rules.get("policy_type") == "department_scoped":
        config = category_policy(rules, category)
        sensitive = bool(sensitive or config["sensitive"] or config["identity_hiding"])
        # Assignment and closure still pass through the existing human-review lifecycle.
        # This policy flag is recorded for audit; it cannot bypass mandatory review.
        return {
            "outcome": "human_review_required",
            "sensitive": sensitive,
            "auto_close_allowed": False,
            "require_human_review": True,
            "configured_human_review": config["require_human_review"],
            "required_documents": config["required_documents"],
            "department_policy_version": rules["schema_version"],
            "policy_priority": config["priority"],
        }
    # Legacy and v2 review snapshots remain backward compatible.
    return {"outcome": "human_review_required", "sensitive": sensitive, "auto_close_allowed": False}


def routine_gate(rules, grievance, category, signal, *, isolated, missing_fields):
    """Separate allowlisted execution gate; no legal or real-world decisions."""
    if not supported(rules) or rules == LEGACY or isolated is not True:
        return False
    if isinstance(rules, dict) and rules.get("policy_type") == "department_scoped":
        try:
            department_config = category_policy(rules, category)
        except ValueError:
            return False
        if (department_config["require_human_review"] or not department_config["auto_resolution_allowed"]
                or department_config["required_documents"]):
            return False
        minimum_confidence = 0.85
    else:
        minimum_confidence = rules["minimum_confidence"]
    if evaluate(rules, grievance, category)["sensitive"] or missing_fields != []:
        return False
    if getattr(grievance, "priority", "").lower() not in ("low", "normal", "medium"):
        return False
    metadata = getattr(category, "policy_metadata", None)
    record = metadata.get("record") if isinstance(metadata, dict) else None
    if not isinstance(record, dict) or not isinstance(signal, dict):
        return False
    if (record.get("sensitive") != "FALSE" or record.get("identity_hiding") != "FALSE"
            or record.get("auto_resolution_allowed") != "TRUE"):
        return False
    if (category.auto_resolution_allowed is not True
            or signal.get("automatic_routing_candidate") is not True
            or signal.get("protected") is not False):
        return False
    if signal.get("urgent") is not False:
        return False
    confidence = signal.get("confidence_heuristic")
    return (type(confidence) in (int, float) and math.isfinite(confidence)
            and minimum_confidence <= confidence <= 1)
