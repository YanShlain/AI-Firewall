"""The ordered policies: an immutable tuple in memory plus policies.json."""

import json
import os
from contextlib import suppress
from pathlib import Path
from threading import Lock
from uuid import uuid4

from pydantic import TypeAdapter, ValidationError

from app import logs
from app.models import Policy, PolicyIn, describe_errors


class PolicyFileError(Exception):
    """policies.json exists but cannot be used; the message names the file."""


def _load(path: Path) -> tuple[Policy, ...]:
    try:
        content = json.loads(path.read_bytes().decode("utf-8-sig"))
        policies = TypeAdapter(tuple[Policy, ...]).validate_python(content)
    except FileNotFoundError:
        return ()
    except ValidationError as error:
        raise PolicyFileError(f"{path}: {describe_errors(error)}") from None
    except (OSError, ValueError, RecursionError) as error:
        raise PolicyFileError(f"{path}: cannot be read as JSON: {error}") from error
    if len({policy.policy_id for policy in policies}) != len(policies):
        raise PolicyFileError(f"{path}: the same policy_id is used twice")
    return policies


class DuplicateNameError(Exception):
    """Another policy already has this name."""


class PolicyStore:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = Lock()  # held for the whole change, so no parallel change is lost (FM-13)
        self._policies = _load(path)

    def all(self) -> tuple[Policy, ...]:
        """The current policies. The tuple never changes: one evaluation uses one fixed list."""
        return self._policies

    def get(self, policy_id: str) -> Policy | None:
        return next((p for p in self._policies if p.policy_id == policy_id), None)

    def create(self, new: PolicyIn) -> Policy:
        """Raises DuplicateNameError, or OSError when the save fails. Then nothing is changed."""
        policy = Policy(
            policy_id=str(uuid4()), name=new.name, conditions=new.conditions, action=new.action
        )
        with self._lock:
            if new.name is not None and any(p.name == new.name for p in self._policies):
                raise DuplicateNameError
            self._replace((*self._policies, policy))
        return policy

    def delete(self, policy_id: str) -> bool:
        """False when there is no such policy. Raises OSError like create."""
        with self._lock:
            remaining = tuple(p for p in self._policies if p.policy_id != policy_id)
            if len(remaining) == len(self._policies):
                return False
            self._replace(remaining)
        return True

    def _replace(self, policies: tuple[Policy, ...]) -> None:
        content = json.dumps([policy.model_dump(mode="json") for policy in policies], indent=2)
        temporary = self._path.with_name(self._path.name + ".tmp")
        try:
            # The full new file is on disk before it takes the name: never half-written.
            with open(temporary, "wb") as file:
                file.write(content.encode())
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary, self._path)
        except OSError as error:
            with suppress(OSError):
                temporary.unlink()
            logs.error("policies_save_failed", file=str(self._path), error=str(error))
            raise
        self._policies = policies  # only after the file is saved (FM-14)
