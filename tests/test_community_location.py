from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from backend.app.api.v1.endpoints import community


def test_public_locality_label_uses_town_and_hides_street_details():
    result = community._public_locality_label({
        "house_number": "12", "road": "Main Road", "town": "Loha",
        "county": "Nanded", "state": "Maharashtra", "country": "India",
    })
    assert result == {"locality": "Loha", "display_name": "Loha, Nanded, Maharashtra, India"}
    assert "Main Road" not in str(result)
    assert "12" not in str(result)


def test_public_locality_label_rejects_missing_locality():
    with pytest.raises(HTTPException) as error:
        community._public_locality_label({"state": "Maharashtra", "country": "India"})
    assert error.value.status_code == 404


@pytest.mark.asyncio
async def test_reverse_geocode_calls_nominatim_and_returns_broad_address(monkeypatch):
    captured = {}

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"address": {
                "house_number": "12", "road": "Main Road", "town": "Loha",
                "county": "Nanded", "state": "Maharashtra", "country": "India",
            }}

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def get(self, url, params, headers):
            captured.update(url=url, params=params, headers=headers)
            return FakeResponse()

    async def no_quota(*_args, **_kwargs):
        return None

    monkeypatch.setattr(community.httpx, "AsyncClient", lambda **_kwargs: FakeClient())
    monkeypatch.setattr(community.svc, "take_quota", no_quota)
    request = SimpleNamespace(client=SimpleNamespace(host="127.0.0.1"), headers={"accept-language": "en"})
    result = await community.reverse_geocode_location(
        request, community.LocationLookup(latitude=18.4, longitude=73.2)
    )
    assert result == {"locality": "Loha", "display_name": "Loha, Nanded, Maharashtra, India"}
    assert captured["url"] == "https://nominatim.openstreetmap.org/reverse"
    assert captured["params"]["lat"] == 18.4 and captured["params"]["lon"] == 73.2
    assert captured["headers"]["User-Agent"] == "JanSahayakAI/1.0"
