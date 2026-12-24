"""Test the models."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import pytest
from aresponses import ResponsesMockServer
from syrupy.assertion import SnapshotAssertion

from liege import DisabledParking, Garage

from . import load_fixtures

if TYPE_CHECKING:
    from liege import ODPLiege


@pytest.mark.asyncio
async def test_all_garages(
    aresponses: ResponsesMockServer,
    snapshot: SnapshotAssertion,
    odp_liege_client: ODPLiege,
) -> None:
    """Test all garages function."""
    aresponses.add(
        "opendata.liege.be",
        "/api/records/1.0/search/",
        "GET",
        aresponses.Response(
            status=200,
            headers={"Content-Type": "application/json"},
            text=load_fixtures("garages.json"),
        ),
    )
    spaces: list[Garage] = await odp_liege_client.garages()
    assert spaces == snapshot


@pytest.mark.asyncio
async def test_disabled_parkings(
    aresponses: ResponsesMockServer,
    snapshot: SnapshotAssertion,
    odp_liege_client: ODPLiege,
) -> None:
    """Test disabled parking spaces function."""
    aresponses.add(
        "opendata.liege.be",
        "/api/records/1.0/search/",
        "GET",
        aresponses.Response(
            status=200,
            headers={"Content-Type": "application/json"},
            text=load_fixtures("disabled_parkings.json"),
        ),
    )
    spaces: list[DisabledParking] = await odp_liege_client.disabled_parkings()
    assert spaces == snapshot


@pytest.mark.parametrize(
    ("model", "fixture"),
    [(Garage, "garages.json"), (DisabledParking, "disabled_parkings.json")],
)
def test_optional_dates(model: type[Garage | DisabledParking], fixture: str) -> None:
    """Keep records with missing or malformed dates and preserve valid UTC dates."""
    record = json.loads(load_fixtures(fixture))["records"][0]
    fields = record["fields"]
    fields.pop("created", None)
    fields["last_modified"] = "2024-07-01"
    result = model.from_dict(record)
    assert result.created_at is None
    assert result.updated_at == datetime(2024, 7, 1, tzinfo=UTC)

    fields.update(created=None, last_modified="2024-02-31")
    result = model.from_dict(record)
    assert result.created_at is None
    assert result.updated_at is None
