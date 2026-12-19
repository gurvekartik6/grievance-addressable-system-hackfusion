"""Versioned policy contract; advisory signals do not themselves authorize closure."""
import math

LEGACY = {"schema_version": 1, "require_human_review": True}
ROUTINE_KEYS = {"schema_version", "require_human_review", "routine_tool", "minimum_confidence"}


def supported(rules):
    if rules == LEGACY:
        return True
    if not isinstance(rules, dict) or set(rules) != ROUTINE_KEYS:
        return False
    threshold = rules["minimum_confidence"]
    return (type(rules["schema_version"]) is int and rules["schema_version"] == 2
            and rules["require_human_review"] is False
            and rules["routine_tool"] == "isolated_mock_fulfillment"
            and type(threshold) in (int, float) and math.isfinite(threshold)
            and 0.85 <= threshold <= 1.0)


def evaluate(rules, grievance, category):
    if not supported(rules):
        raise ValueError("Unsupported policy")
    sensitive = bool(grievance.is_sensitive or category.sensitive or grievance.identity_hidden or category.identity_hiding)
    # Legacy review snapshots remain backward compatible. Even a v2 policy cannot
    # authorize closure from a review or model score alone.
    return {"outcome": "human_review_required", "sensitive": sensitive, "auto_close_allowed": False}


def routine_gate(rules, grievance, category, signal, *, isolated, missing_fields):
    """Separate allowlisted execution gate; no legal or real-world decisions."""
    if not supported(rules) or rules == LEGACY or isolated is not True:
        return False
    if evaluate(rules, grievance, category)["sensitive"] or missing_fields != []:
        return False
    if getattr(grievance, "priority", "").lower() not in ("low", "normal", "medium"):
        return False
    metadata = getattr(category, "policy_metadata", None)
    record = metadata.get("record") if isinstance(metadata, dict) else None
    # Imported and normalized policy must positively agree, even for a stale signal.
    if not isinstance(record, dict) or not isinstance(signal, dict):
        return False
    if (record.get("sensitive") != "FALSE" or record.get("identity_hiding") != "FALSE"
            or record.get("auto_resolution_allowed") != "TRUE"):
        return False
    if str(record.get("default_priority", "")).upper() not in ("LOW", "NORMAL", "MEDIUM"):
        return False
    if (category.auto_resolution_allowed is not True
            or signal.get("automatic_routing_candidate") is not True
            or signal.get("protected") is not False):
        return False
    if signal.get("urgent") is not False:
        return False
    confidence = signal.get("confidence_heuristic")
    return (type(confidence) in (int, float) and math.isfinite(confidence)
            and rules["minimum_confidence"] <= confidence <= 1)
