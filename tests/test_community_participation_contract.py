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
