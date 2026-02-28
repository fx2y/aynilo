"""Shared base models: forbid extras, frozen instances, schema version stamp."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

SCHEMA_V: Literal["0.1"] = "0.1"


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Versioned(Model):
    schema_version: Literal["0.1"] = SCHEMA_V
