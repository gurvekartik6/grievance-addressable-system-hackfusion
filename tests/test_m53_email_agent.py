from backend.app.services.email_agent import compose, MESSAGES


def test_registration_templates():
    for language, messages in MESSAGES.items():
        result = compose("grievance.submitted", language, citizen=True)
        assert messages[0] in result["subject"]
        assert messages[1] in result["text"]
        assert messages[1] in result["html"]


def test_staff_notification_is_not_citizen_confirmation():
    result = compose("grievance.submitted", "en", citizen=False)
    assert "New grievance received" in result["subject"]


def test_language_fallback_and_locale():
    assert compose("grievance.submitted", "unknown", citizen=True) == compose("grievance.submitted", "en", citizen=True)
    assert compose("grievance.submitted", "gu-IN", citizen=True) == compose("grievance.submitted", "gu", citizen=True)


def test_untrusted_reply_is_escaped():
    result = compose("reply", reply="<script>alert(1)</script>")
    assert "<script>" not in result["html"]
    assert "&lt;script&gt;" in result["html"]


def test_staff_dashboard_destinations():
    for role, route in {"demo_admin": "admin", "staff_department": "department", "staff_officer": "officer", "staff_restricted_officer": "officer"}.items():
        result = compose("grievance.submitted", staff_role=role)
        url = "https://grievance-addressable-system-hackfu.vercel.app/" + route
        assert url in result["text"]
        assert f'href="{url}"' in result["html"]


def test_dashboard_rejects_untrusted_role_and_preserves_citizen_route():
    result = compose("grievance.submitted", staff_role="https://example.org")
    assert "example.org" not in result["html"]
    result = compose("grievance.submitted", citizen=True, staff_role="demo_admin")
    assert 'href="https://grievance-addressable-system-hackfu.vercel.app/citizen"' in result["html"]


def test_localized_lifecycle_messages_and_fields():
    from backend.app.services.email_agent import EVENT_MESSAGES, LOCALIZED_EVENTS, LOCALIZED_BODIES, FIELD_LABELS
    for lang in MESSAGES:
        for index, event in enumerate(EVENT_MESSAGES):
            result = compose(event, lang, details={"Tracking ID": "REF-123"})
            assert FIELD_LABELS[lang][0] in result["text"]
            assert FIELD_LABELS[lang][6] in result["html"]
            assert "REF-123" in result["text"]
            if lang != "en":
                assert LOCALIZED_EVENTS[lang][event] in result["subject"]
                assert LOCALIZED_BODIES[lang][index] in result["text"]


def test_localized_citizen_assignment():
    from backend.app.services.email_agent import CITIZEN_ASSIGNMENT
    for lang, variants in CITIZEN_ASSIGNMENT.items():
        for event, offset in (("execution.assignment_unavailable", 0), ("execution.officer_designated", 2), ("execution.officer_reassigned", 2)):
            result = compose(event, lang, citizen=True)
            assert variants[offset] in result["subject"]
            assert variants[offset + 1] in result["text"]
