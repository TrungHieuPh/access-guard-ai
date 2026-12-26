"""Policy versions in one JSON file, so approved rules survive a restart.

One file, replaced atomically: activating a version also closes the previous one, and both must land together.
Meant for a single API process; several processes need the database implementation.
"""

import os
from pathlib import Path

from pydantic import BaseModel, ValidationError

from app.core.enums import PolicyVersionStatus
from app.core.exceptions import PolicyStoreError
from app.schemas.policy import AccessPolicy
from app.schemas.policy_version import PolicyVersionSchema
from app.services.repositories.not_found import policy_version_not_found

POLICY_STORE_FILE = "policy-versions.json"
SEED_VERSION_NUMBER = 1


class _PolicyStoreContent(BaseModel):
    versions: list[PolicyVersionSchema]


def _read_store(path: Path) -> list[PolicyVersionSchema]:
    """A damaged file stops the API: falling back to the seed would silently undo approved rules."""
    try:
        versions = _PolicyStoreContent.model_validate_json(path.read_text(encoding="utf-8")).versions
    except (OSError, UnicodeDecodeError, ValidationError) as error:
        raise PolicyStoreError(f"Không đọc được kho phiên bản luật {path}: {error}") from error
    numbers = [version.number for version in versions]
    active_count = sum(version.status is PolicyVersionStatus.ACTIVE for version in versions)
    if active_count != 1 or len(set(numbers)) != len(numbers):
        raise PolicyStoreError(f"Kho phiên bản luật {path} phải có đúng một phiên bản đang hiệu lực, số không trùng.")
    return versions


class FilePolicyVersionRepository:
    def __init__(self, store_dir: Path, seed_policy: AccessPolicy) -> None:
        self._path = store_dir / POLICY_STORE_FILE
        seed = PolicyVersionSchema(
            number=SEED_VERSION_NUMBER, revision=1, status=PolicyVersionStatus.ACTIVE, policy=seed_policy
        )
        versions = _read_store(self._path) if self._path.exists() else [seed]
        self._versions = {version.number: version for version in versions}

    def get_active_policy(self) -> AccessPolicy:
        return self._find_active().policy

    async def get_active(self) -> PolicyVersionSchema:
        return self._find_active()

    async def get(self, number: int) -> PolicyVersionSchema:
        version = self._versions.get(number)
        if version is None:
            raise policy_version_not_found(number)
        return version

    async def list_newest_first(self) -> list[PolicyVersionSchema]:
        return sorted(self._versions.values(), key=lambda version: version.number, reverse=True)

    async def save(self, *changed_versions: PolicyVersionSchema) -> None:
        versions = self._versions | {version.number: version for version in changed_versions}
        self._write(versions)
        # Only after the file is safely written: memory must never be ahead of the disk.
        self._versions = versions

    def _find_active(self) -> PolicyVersionSchema:
        return next(v for v in self._versions.values() if v.status is PolicyVersionStatus.ACTIVE)

    def _write(self, versions: dict[int, PolicyVersionSchema]) -> None:
        content = _PolicyStoreContent(versions=[versions[number] for number in sorted(versions)])
        temporary_path = self._path.with_suffix(".tmp")
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            temporary_path.write_text(content.model_dump_json(indent=2), encoding="utf-8")
            os.replace(temporary_path, self._path)
        except OSError as error:
            raise PolicyStoreError(f"Không ghi được kho phiên bản luật {self._path}: {error}") from error
