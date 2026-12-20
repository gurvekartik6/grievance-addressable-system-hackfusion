from backend.app.services.citizen_receipt import receipt_text


def test_receipt_contains_tracking_reference_without_complaint_details():
    message = receipt_text("JS-TEST-123")

    assert "Tracking reference: JS-TEST-123" in message
    assert "Current status: Submitted" in message
    assert "Sign in to the JanSahayak AI portal" in message
    assert "<html" not in message.lower()
