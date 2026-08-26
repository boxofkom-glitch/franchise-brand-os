"""Asset storage abstraction — swap local disk for Supabase Storage / S3 later
without touching any engine code."""

import os
from abc import ABC, abstractmethod

from app.config import get_settings


class AssetStorage(ABC):
    @abstractmethod
    def save(self, relative_path: str, data: bytes) -> str:
        """Persist bytes and return a URL or local path clients can resolve."""
        ...


class LocalAssetStorage(AssetStorage):
    def __init__(self, base_dir: str | None = None):
        settings = get_settings()
        self.base_dir = base_dir or settings.local_asset_dir
        os.makedirs(self.base_dir, exist_ok=True)

    def save(self, relative_path: str, data: bytes) -> str:
        full_path = os.path.join(self.base_dir, relative_path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        with open(full_path, "wb") as f:
            f.write(data)
        return full_path


def get_asset_storage() -> AssetStorage:
    settings = get_settings()
    if settings.asset_storage_backend == "local":
        return LocalAssetStorage()
    # Supabase/S3-compatible backend would be implemented here, behind the
    # same AssetStorage interface, selected purely by ASSET_STORAGE_BACKEND.
    raise NotImplementedError(f"Storage backend '{settings.asset_storage_backend}' not implemented yet")
