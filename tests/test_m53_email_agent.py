from backend.app.services.email_agent import compose, MESSAGES


def test_registration_templates():
    for language, messages in MESSAGES.items():
        result = compose("grievance.submitted", language, citizen=True)
        assert messages[0] in result["subject"]
        assert messages[1] in result["text"]
        assert messages[1] in result["html"]


def test_staff_notification_is_not_citizen_confirmation():
    result = compose("grievance.submitted", "en", citizen=False)
    assert "Account update" in result["subject"]


def test_language_fallback_and_locale():
    assert compose("grievance.submitted", "unknown", citizen=True) == compose("grievance.submitted", "en", citizen=True)
    assert compose("grievance.submitted", "gu-IN", citizen=True) == compose("grievance.submitted", "gu", citizen=True)


def test_untrusted_reply_is_escaped():
    result = compose("reply", reply="<script>alert(1)</script>")
    assert "<script>" not in result["html"]
    assert "&lt;script&gt;" in result["html"]
