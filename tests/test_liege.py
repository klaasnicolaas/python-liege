"""Basic tests for the Open Data Platform API of Liège."""

import asyncio
import json
from unittest.mock import patch

import aiohttp
import pytest
from aiohttp.web import BaseRequest
from aresponses import Response, ResponsesMockServer

from liege import ODPLiege
from liege.exceptions import ODPLiegeConnectionError, ODPLiegeError

from . import load_fixtures


@pytest.mark.asyncio
async def test_json_request(
    aresponses: ResponsesMockServer,
    odp_liege_client: ODPLiege,
) -> None:
    """Test JSON response is handled correctly."""
    aresponses.add(
        "opendata.liege.be",
        "/api/records/1.0/test",
        "GET",
        aresponses.Response(
            status=200,
            headers={"Content-Type": "application/json"},
            text=load_fixtures("garages.json"),
        ),
    )
    response = await odp_liege_client._request("test")
    assert response is not None
    await odp_liege_client.close()


@pytest.mark.asyncio
async def test_internal_session(aresponses: ResponsesMockServer) -> None:
    """Test internal session is handled correctly."""
    aresponses.add(
        "opendata.liege.be",
        "/api/records/1.0/test",
        "GET",
        aresponses.Response(
            status=200,
            headers={"Content-Type": "application/json"},
            text=load_fixtures("garages.json"),
        ),
    )
    async with ODPLiege() as client:
        await client._request("test")


@pytest.mark.asyncio
async def test_timeout(aresponses: ResponsesMockServer) -> None:
    """Test request timeout from the Open Data Platform API of Liège."""

    # Faking a timeout by sleeping
    async def response_handler(_: BaseRequest) -> Response:
        await asyncio.sleep(0.2)
        return aresponses.Response(
            body="Goodmorning!",
            text=load_fixtures("garages.json"),
        )

    aresponses.add(
        "opendata.liege.be",
        "/api/records/1.0/test",
        "GET",
        response_handler,
    )

    async with aiohttp.ClientSession() as session:
        client = ODPLiege(
            session=session,
            request_timeout=0.1,
        )
        with pytest.raises(ODPLiegeConnectionError):
            assert await client._request("test")


@pytest.mark.asyncio
async def test_content_type(
    aresponses: ResponsesMockServer,
    odp_liege_client: ODPLiege,
) -> None:
    """Test request content type error from Open Data Platform API of Liège."""
    aresponses.add(
        "opendata.liege.be",
        "/api/records/1.0/test",
        "GET",
        aresponses.Response(
            status=200,
            headers={"Content-Type": "blabla/blabla"},
        ),
    )
    with pytest.raises(ODPLiegeError):
        assert await odp_liege_client._request("test")


@pytest.mark.asyncio
async def test_client_error() -> None:
    """Test request client error from the Open Data Platform API of Liège."""
    async with aiohttp.ClientSession() as session:
        client = ODPLiege(session=session)
        with (
            patch.object(
                session,
                "request",
                side_effect=aiohttp.ClientError,
            ),
            pytest.raises(ODPLiegeConnectionError),
        ):
            assert await client._request("test")


@pytest.mark.asyncio
async def test_garage_pages(odp_liege_client: ODPLiege) -> None:
    """Follow short pages using the actual offset."""
    rows = json.loads(load_fixtures("garages.json"))["records"][:2]
    with patch.object(
        odp_liege_client,
        "_request",
        side_effect=[{"nhits": 2, "records": [row]} for row in rows],
    ) as request:
        garages = await odp_liege_client.all_garages()
    assert [garage.garage_id for garage in garages] == [181, 21]
    assert request.call_args.kwargs["params"]["start"] == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("total", "ids"),
    [(2, []), (3, [2]), (2, [1]), (2, [None]), (2, [2, 3]), (None, [2])],
)
async def test_invalid_garage_pages(
    odp_liege_client: ODPLiege, total: int | None, ids: list[int | None]
) -> None:
    """Reject inconsistent totals, incomplete pages and invalid IDs."""

    def row(gid: int | None) -> dict:
        return {"fields": {"gid": gid}, "geometry": {"coordinates": [5, 50]}}

    with (
        patch.object(
            odp_liege_client,
            "_request",
            side_effect=[
                {"nhits": 2, "records": [row(1)]},
                {"nhits": total, "records": [row(gid) for gid in ids]},
            ],
        ),
        pytest.raises(ODPLiegeError),
    ):
        await odp_liege_client.all_garages()
