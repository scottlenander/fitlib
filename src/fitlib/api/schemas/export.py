"""Exporting rides as CSV."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field

from fitlib.models import Units
from fitlib.services.export import MAX_SELECTED

# How the CSV responses are described in the API's schema.
CSV_RESPONSE: dict[int | str, dict[str, Any]] = {
    200: {
        "description": "The rides as CSV: UTF-8 with a byte-order mark, a header row, then one "
        "row per ride.",
        "content": {"text/csv": {"schema": {"type": "string"}}},
    }
}


class ExportSelection(BaseModel):
    """Rides picked in the library, to export.

    Attributes:
        ids: The rides, by id or unique prefix, in the order to export them.
        units: The units for distances, speeds and heights; the config's if left out.
    """

    model_config = ConfigDict(extra="forbid")

    ids: Annotated[list[str], Field(min_length=1, max_length=MAX_SELECTED)]
    units: Units | None = None
