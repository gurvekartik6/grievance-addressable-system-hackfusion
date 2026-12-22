import pytest
from pydantic import ValidationError
from backend.app.services.whatsapp_evidence import evidence_data
from backend.app.api.v1.endpoints.civic_access import Evidence

@pytest.mark.asyncio
async def test_untrusted_media_url_rejected():
    with pytest.raises(ValueError):
        await evidence_data({'NumMedia':'1','MessageSid':'SM'+'a'*32,
                             'MediaUrl0':'https://example.org/image.jpg',
                             'MediaContentType0':'image/jpeg'})

@pytest.mark.asyncio
async def test_location_validation():
    data=await evidence_data({'Latitude':'19.15','Longitude':'77.3'})
    assert Evidence(**data,consent=True).latitude == 19.15
    with pytest.raises(ValidationError):
        Evidence(latitude=91,longitude=77,consent=True)
    with pytest.raises(ValidationError):
        Evidence(**data,consent=False)

@pytest.mark.asyncio
async def test_multiple_attachments_rejected():
    with pytest.raises(ValueError):
        await evidence_data({'NumMedia':'2'})
