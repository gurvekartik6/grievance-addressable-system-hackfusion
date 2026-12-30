from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from backend.app.api.v1.endpoints.community import ActivityCreate, ServiceRating, ProfileVisibility
from backend.app.core.auth import Principal
from backend.app.services.community_participation import department_manager


def test_activity_contract_requires_department_and_explicit_schedule():
    now = datetime.now(timezone.utc)
    payload = ActivityCreate(
        department_id=uuid4(),
        title="Ward cleanliness drive",
        description="Community-led cleanup of the public garden.",
        activity_type="cleanliness_drive",
        locality="Ward 4",
        starts_at=now,
        ends_at=now + timedelta(hours=2),
        capacity=25,
    )
    assert payload.activity_type == "cleanliness_drive"
    with pytest.raises(ValidationError):
        ActivityCreate.model_validate({**payload.model_dump(), "citizen_created": True})


def test_service_rating_contract_is_bounded_and_separate():
    resolution = ServiceRating(
        rating_type="resolution", rating=4, resolution_state="partially_resolved"
    )
    interaction = ServiceRating(rating_type="interaction", rating=5)
    assert resolution.rating == 4
    assert interaction.resolution_state is None
    with pytest.raises(ValidationError):
        ServiceRating(rating_type="interaction", rating=6)


def test_profile_visibility_requires_all_explicit_boolean_fields():
    payload = ProfileVisibility(
        public=False,
        resolved_grievances=True,
        issues_supported=False,
        activities_joined=True,
        improvements_verified=True,
    )
    assert payload.public is False
    with pytest.raises(ValidationError):
        ProfileVisibility.model_validate({"public": True})


def test_only_department_manager_can_publish_activities():
    department, user = uuid4(), uuid4()
    manager = Principal(frozenset({("department:manage", department)}), user)
    citizen = Principal(frozenset({("citizen:self", None)}), user)
    department_manager(manager, department)
    with pytest.raises(HTTPException) as error:
        department_manager(citizen, department)
    assert error.value.status_code == 403


def test_grievance_location_coordinates_must_be_paired_and_public_consent_is_optional():
    from backend.app.schemas.citizen import DraftFields, Confirm

    fields = DraftFields(
        description="Street light not working",
        locality_reference="Ward 4 near public library",
        latitude=19.123456,
        longitude=77.123456,
    )
    assert fields.latitude == pytest.approx(19.123456)
    with pytest.raises(ValidationError):
        DraftFields(description="Issue", locality_reference="Ward 4", latitude=19.1)
    confirmed = Confirm(
        expected_draft_version=1,
        citizen_confirmed=True,
        confirmed_fields=fields,
        public_sharing_consent=True,
    )
    assert confirmed.public_sharing_consent is True
    default = Confirm(
        expected_draft_version=1,
        citizen_confirmed=True,
        confirmed_fields=fields,
    )
    assert default.public_sharing_consent is False


def test_public_photo_consent_is_separate_and_requires_public_summary_consent():
    from backend.app.schemas.citizen import Confirm, DraftFields
    fields = DraftFields(description="Broken public streetlight", locality_reference="Ward 4")
    base = {"expected_draft_version": 1, "citizen_confirmed": True, "confirmed_fields": fields}
    with pytest.raises(ValidationError):
        Confirm(**base, public_photos_consent=True)
    accepted = Confirm(**base, public_sharing_consent=True, public_photos_consent=True)
    assert accepted.public_photos_consent is True


def test_public_verification_contract_requires_an_explicit_decision():
    from backend.app.api.v1.endpoints.community import PublicVerification, PublicPhotoDecision
    with pytest.raises(ValidationError):
        PublicVerification()
    photo = PublicPhotoDecision(evidence_id=uuid4(), status="verified")
    decision = PublicVerification(photos=[photo])
    assert decision.photos[0].status == "verified"
    with pytest.raises(ValidationError):
        PublicPhotoDecision(evidence_id=uuid4(), status="pending")


def test_public_verification_requires_review_before_verified_and_allows_re_review():
    from backend.app.services.community_incidents import public_verification_transition_allowed as allowed
    assert allowed("pending", "reviewed")
    assert not allowed("pending", "verified")
    assert allowed("reviewed", "verified")
    assert allowed("verified", "reviewed")
    assert allowed("not_verified", "reviewed")
    assert not allowed("not_verified", "verified")


@pytest.mark.asyncio
async def test_public_photo_projection_checks_integrity_and_labels_before_after():
    import base64
    from hashlib import sha256
    from types import SimpleNamespace
    from backend.app.services.community_incidents import _verified_public_photos

    raw = b"synthetic-sanitized-photo-bytes"
    encoded = base64.b64encode(raw).decode("ascii")
    row = SimpleNamespace(
        provenance={"image_base64": encoded, "phase": "before"},
        content_hash=sha256(raw).hexdigest(),
        evidence_type="resolution_photo",
    )

    class Rows:
        def all(self):
            return [row]

    class Session:
        async def scalars(self, _statement):
            return Rows()

    result = await _verified_public_photos(Session(), uuid4())
    assert result == [{"data_url": "data:image/jpeg;base64," + encoded, "phase": "before"}]
    row.content_hash = "0" * 64
    assert await _verified_public_photos(Session(), uuid4()) == []


@pytest.mark.asyncio
async def test_public_feed_filters_and_sort_are_database_ordered():
    from sqlalchemy.dialects import postgresql
    from backend.app.services.community_incidents import public_listing

    class EmptyRows:
        def all(self):
            return []

    class CaptureSession:
        statement = None
        async def scalars(self, statement):
            self.statement = statement
            return EmptyRows()

    db = CaptureSession()
    result = await public_listing(db, 0, "Ward 4", "supported", "resolved")
    compiled = db.statement.compile(dialect=postgresql.dialect())
    sql = str(compiled)
    assert result == {"incidents": [], "has_more": False}
    assert "community_supports" in sql
    assert "->>" in sql and {"locality_digest", "area"}.issubset(set(compiled.params.values()))
    assert "resolved" in compiled.params.values()
