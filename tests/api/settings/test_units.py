"""The display units the config sets, as the browser app reads them."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from fitlib.api import create_app
from fitlib.config import Config
from fitlib.models import Units
from tests.clients import LOCAL


@pytest.mark.parametrize("units", [Units.IMPERIAL, Units.METRIC])
def test_settings_report_the_configured_units(tmp_path: Path, units: Units):
    """The browser app learns the default units and library folder from the config.

    Given: a config with imperial or metric units, and a new library.
    Expect: those units, the library folder, and no default time zone.
    """
    config = Config(library=tmp_path / "library", units=units)

    with TestClient(create_app(config, workers=1), base_url=LOCAL) as client:
        response = client.get("/api/settings")

    assert response.json() == {
        "units": units.value,
        "library": str(tmp_path / "library"),
        "timezone": None,
    }
