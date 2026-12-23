"""Settings from config.yaml."""

import os
from pathlib import Path
from typing import Annotated, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from app.models import Action, describe_errors


class ConfigError(Exception):
    """The message says what is wrong in the config file."""


def data_dir() -> Path:
    return Path(os.environ.get("DATA_DIR") or "data")


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    policies_file: Annotated[str, Field(min_length=1)] = "policies.json"
    audit_file: Annotated[str, Field(min_length=1)] = "auditing.json"
    # Used from v2.
    ai_calls_per_second: Annotated[int, Field(ge=1)] = 100
    ai_timeout_ms: Annotated[int, Field(ge=1)] = 100
    score_reuse_seconds: Annotated[int, Field(ge=0)] = 60
    alert_threshold: Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)] = 0.8
    unscored_action: Action = "block"

    # Joining with an absolute path gives that absolute path.
    @property
    def policies_path(self) -> Path:
        return data_dir() / self.policies_file

    @property
    def audit_path(self) -> Path:
        return data_dir() / self.audit_file

    @model_validator(mode="after")
    def _files_differ(self) -> Self:
        paths = (self.policies_path, self.audit_path)
        if len({os.path.normcase(os.path.abspath(path)) for path in paths}) == 1:
            raise ValueError("policies_file and audit_file must be two different files")
        return self


def load_settings(path: Path) -> Settings:
    try:
        content = yaml.safe_load(path.read_bytes())
        return Settings.model_validate({} if content is None else content)
    except FileNotFoundError:
        return Settings()
    except ValidationError as error:
        raise ConfigError(f"{path}: {describe_errors(error)}") from None
    except (OSError, yaml.YAMLError, ValueError, RecursionError) as error:
        raise ConfigError(f"{path}: cannot be read as YAML: {error}") from error
