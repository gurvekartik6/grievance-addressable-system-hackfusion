from uuid import UUID
from datetime import datetime
from typing import Literal
import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, StrictBool, StrictInt, Field, model_validator
from backend.app.core.auth import principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.services import community_incidents as svc
from backend.app.services import community_participation as participation

router = APIRouter()


class Publish(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    enabled: StrictBool
    public_summary: str | None = Field(None, min_length=20, max_length=600)


class Subscribe(Publish):
    affected: StrictBool = False


class PublicConsent(Publish):
    include_photos: StrictBool = False


class PossibleDuplicates(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    description: str = Field(min_length=12, max_length=10000)
    locality: str = Field(min_length=2, max_length=160)
    category: str = Field(min_length=1, max_length=120)


@router.get("/citizen/community-incidents")
async def listing(
    offset: int = Query(0, ge=0, le=10000),
    latitude: float | None = Query(None, ge=-90, le=90),
    longitude: float | None = Query(None, ge=-180, le=180),
    radius_km: float = Query(5, ge=1, le=50),
    actor=Depends(principal),
    db=Depends(get_db_session),
):
    if (latitude is None) != (longitude is None):
        raise HTTPException(422, "Latitude and longitude must be provided together")
    return await svc.listing(db, actor, offset, latitude, longitude, radius_km)


@router.put("/citizen/community-incidents/{pid}/subscription")
async def subscribe(
    pid: UUID, data: Subscribe, actor=Depends(principal), db=Depends(get_db_session)
):
    return await svc.subscribe(db, pid, actor, data.enabled, data.affected)


@router.put("/citizen/grievances/{gid}/community-consent")
async def public_consent(
    gid: UUID, data: PublicConsent, actor=Depends(principal), db=Depends(get_db_session)
):
    return await svc.set_public_consent(db, gid, actor, data.enabled, data.include_photos)


@router.post("/citizen/grievances/possible-duplicates")
async def possible_duplicates(
    data: PossibleDuplicates, actor=Depends(principal), db=Depends(get_db_session)
):
    return await svc.possible_duplicates(db, actor, data.description, data.locality, data.category)


class LocationLookup(BaseModel):
    model_config = ConfigDict(extra="forbid")
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


def _public_locality_label(address: dict) -> dict:
    """Return broad locality labels only; never expose a street-level geocode result."""
    locality = (
        address.get("city") or address.get("town") or address.get("village")
        or address.get("municipality") or address.get("suburb")
        or address.get("county") or address.get("state_district")
    )
    if not isinstance(locality, str) or not locality.strip():
        raise HTTPException(404, "No readable locality was found for these coordinates")
    district = address.get("county") or address.get("state_district")
    parts = []
    for value in (locality, district, address.get("state"), address.get("country")):
        if isinstance(value, str) and value.strip() and value.strip().casefold() not in {
            part.casefold() for part in parts
        }:
            parts.append(value.strip())
    return {"locality": locality.strip()[:100], "display_name": ", ".join(parts)[:240]}


@router.post("/community/location/reverse-geocode")
async def reverse_geocode_location(request: Request, data: LocationLookup):
    # Coordinates are transient POST-body data and are never written to the database.
    await svc.take_quota(
        request.client.host if request.client else "unknown",
        "community_reverse_geocode",
        10,
    )
    try:
        async with httpx.AsyncClient(timeout=6.0, follow_redirects=False) as client:
            response = await client.get(
                "https://nominatim.openstreetmap.org/reverse",
                params={
                    "format": "jsonv2", "lat": data.latitude, "lon": data.longitude,
                    "zoom": 14, "addressdetails": 1,
                },
                headers={
                    "User-Agent": "JanSahayakAI/1.0",
                    "Referer": request.headers.get("origin", ""),
                    "Accept": "application/json",
                    "Accept-Language": request.headers.get("accept-language", "en"),
                },
            )
            response.raise_for_status()
            payload = response.json()
    except httpx.HTTPError as exc:
        raise HTTPException(503, "Location address lookup is temporarily unavailable") from exc
    address = payload.get("address") if isinstance(payload, dict) else None
    if not isinstance(address, dict):
        raise HTTPException(404, "No readable locality was found for these coordinates")
    return _public_locality_label(address)


@router.get("/community/public-incidents")
async def public_listing(
    response: Response,
    offset: int = Query(0, ge=0, le=10000),
    locality: str | None = Query(None, min_length=2, max_length=100),
    sort: Literal["recent", "supported"] = Query("recent"),
    status: Literal["all", "resolved"] = Query("all"),
    latitude: float | None = Query(None, ge=-90, le=90),
    longitude: float | None = Query(None, ge=-180, le=180),
    radius_km: float = Query(5, ge=1, le=50),
    db=Depends(get_db_session),
):
    if (latitude is None) != (longitude is None):
        raise HTTPException(422, "Latitude and longitude must be provided together")
    response.headers["Cache-Control"] = "no-store"
    return await svc.public_listing(db, offset, locality, sort, status, latitude, longitude, radius_km)


@router.get("/citizen/community-consents")
async def consent_list(actor=Depends(principal), db=Depends(get_db_session)):
    return await svc.consent_list(db, actor)



class PublicPhotoDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    evidence_id: UUID
    status: Literal["verified", "rejected", "inconclusive"]


class PublicVerification(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    issue_status: Literal["reviewed", "verified", "needs_more_evidence", "not_verified"] | None = None
    photos: list[PublicPhotoDecision] = Field(default_factory=list, max_length=12)
    note: str | None = Field(None, max_length=1000)

    @model_validator(mode="after")
    def require_a_decision(self):
        if self.issue_status is None and not self.photos:
            raise ValueError("At least one issue or photo verification decision is required")
        if len({photo.evidence_id for photo in self.photos}) != len(self.photos):
            raise ValueError("Duplicate photo decisions are not allowed")
        return self


@router.get("/department/community-public-incidents/publication-queue")
async def public_publication_queue(actor=Depends(principal), db=Depends(get_db_session)):
    return await svc.public_publication_queue(db, actor)


@router.put("/department/community-public-incidents/{gid}/publication")
async def public_publication(gid: UUID, data: Publish, actor=Depends(principal), db=Depends(get_db_session)):
    return await svc.publish(db, gid, actor, data.enabled, data.public_summary)


@router.get("/department/community-public-incidents/publication-management")
async def public_publication_management(actor=Depends(principal), db=Depends(get_db_session)):
    return await svc.public_publication_management(db, actor)


@router.get("/department/community-public-incidents/review")
async def public_review_queue(actor=Depends(principal), db=Depends(get_db_session)):
    return await svc.public_review_queue(db, actor)


@router.put("/department/community-public-incidents/{pid}/verification")
async def public_verification(
    pid: UUID, data: PublicVerification, actor=Depends(principal), db=Depends(get_db_session)
):
    return await svc.set_public_verification(db, pid, actor, data.issue_status, data.photos, data.note)


class ActivityCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    department_id: UUID
    title: str = Field(min_length=4, max_length=180)
    description: str = Field(min_length=10, max_length=3000)
    activity_type: Literal[
        "cleanliness_drive",
        "tree_planting",
        "awareness_campaign",
        "neighbourhood_improvement",
        "other",
    ]
    locality: str = Field(min_length=2, max_length=120)
    starts_at: datetime
    ends_at: datetime
    capacity: StrictInt | None = Field(None, ge=1, le=10000)


class Volunteer(Publish):
    pass


class VolunteerVerification(BaseModel):
    model_config = ConfigDict(extra="forbid")
    verified: StrictBool


class ServiceRating(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    rating_type: Literal["resolution", "interaction"]
    rating: StrictInt = Field(ge=1, le=5)
    resolution_state: (
        Literal["completely_resolved", "partially_resolved", "not_resolved"] | None
    ) = None
    comment: str | None = Field(None, max_length=2000)


@router.post("/department/community-activities", status_code=201)
async def create_activity(
    data: ActivityCreate, actor=Depends(principal), db=Depends(get_db_session)
):
    return await participation.create_activity(db, actor, data.model_dump())


@router.get("/community/activities")
async def activities(offset: int = Query(0, ge=0, le=10000), db=Depends(get_db_session)):
    return await participation.list_activities(db, offset)


@router.put("/citizen/community-activities/{aid}/volunteer")
async def volunteer(
    aid: UUID, data: Volunteer, actor=Depends(principal), db=Depends(get_db_session)
):
    return await participation.volunteer(db, actor, aid, data.enabled)


@router.put("/department/community-activities/{aid}/volunteers/{uid}/verification")
async def verify_volunteer(
    aid: UUID,
    uid: UUID,
    data: VolunteerVerification,
    actor=Depends(principal),
    db=Depends(get_db_session),
):
    return await participation.verify_volunteer(db, actor, aid, uid, data.verified)


@router.put("/citizen/community-incidents/{pid}/support")
async def support_issue(
    pid: UUID, data: Publish, actor=Depends(principal), db=Depends(get_db_session)
):
    return await participation.support_issue(db, actor, pid, data.enabled)


@router.post("/citizen/grievances/{gid}/ratings")
async def rate_service(
    gid: UUID, data: ServiceRating, actor=Depends(principal), db=Depends(get_db_session)
):
    return await participation.rate_service(db, actor, gid, data.model_dump())


@router.get("/department/community-activities/departments")
async def managed_departments(actor=Depends(principal), db=Depends(get_db_session)):
    return await participation.managed_departments(db, actor)


@router.get("/department/community-activities")
async def department_activities(
    offset: int = Query(0, ge=0, le=10000), actor=Depends(principal), db=Depends(get_db_session)
):
    return await participation.department_activities(db, actor, offset)


@router.get("/department/community-activities/{aid}/volunteers")
async def volunteer_roster(aid: UUID, actor=Depends(principal), db=Depends(get_db_session)):
    return await participation.volunteer_roster(db, actor, aid)


class ActivityCompletion(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    summary: str = Field(min_length=5, max_length=500)


class ProfileVisibility(BaseModel):
    model_config = ConfigDict(extra="forbid")
    public: StrictBool
    resolved_grievances: StrictBool
    issues_supported: StrictBool
    activities_joined: StrictBool
    improvements_verified: StrictBool


@router.put("/department/community-activities/{aid}/complete")
async def complete_activity(
    aid: UUID, data: ActivityCompletion, actor=Depends(principal), db=Depends(get_db_session)
):
    return await participation.complete_activity(db, actor, aid, data.summary)


@router.get("/citizen/grievances/{gid}/rating-options")
async def rating_options(gid: UUID, actor=Depends(principal), db=Depends(get_db_session)):
    return await participation.rating_options(db, actor, gid)


@router.get("/citizen/community-profile")
async def contribution_profile(actor=Depends(principal), db=Depends(get_db_session)):
    return await participation.contribution_profile(db, actor)


@router.put("/citizen/community-profile/visibility")
async def profile_visibility(
    data: ProfileVisibility, actor=Depends(principal), db=Depends(get_db_session)
):
    return await participation.set_profile_visibility(db, actor, data.model_dump())


@router.get("/community/profiles/{uid}")
async def public_profile(response: Response, uid: UUID, db=Depends(get_db_session)):
    response.headers["Cache-Control"] = "no-store"
    return await participation.public_contribution_profile(db, uid)
