"""Page-image storage: Azure Blob (private container) when configured, else local disk."""
from __future__ import annotations

import os
from pathlib import Path

CONN = os.environ.get("AZURE_STORAGE_CONNECTION_STRING", "")
CONTAINER = os.environ.get("PAGES_CONTAINER", "pages")


class Store:
    def __init__(self, local_dir: Path) -> None:
        self.local = local_dir
        self.blob = None
        if CONN:
            from azure.storage.blob import BlobServiceClient
            svc = BlobServiceClient.from_connection_string(CONN)
            self.svc = svc
            self.blob = svc.get_container_client(CONTAINER)
            if not self.blob.exists():
                self.blob.create_container()  # private: no public access
        else:
            self.local.mkdir(parents=True, exist_ok=True)

    def put(self, key: str, data: bytes) -> None:
        if self.blob:
            self.blob.upload_blob(key, data, overwrite=True)
        else:
            path = self.local / key
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

    def get(self, key: str) -> bytes | None:
        if self.blob:
            from azure.core.exceptions import ResourceNotFoundError
            try:
                return self.blob.download_blob(key).readall()
            except ResourceNotFoundError:
                return None
        path = self.local / key
        return path.read_bytes() if path.exists() else None

    def delete_prefix(self, prefix: str) -> None:
        if self.blob:
            for b in self.blob.list_blobs(name_starts_with=prefix):
                self.blob.delete_blob(b.name)
        else:
            for f in (self.local / prefix).glob("*"):
                f.unlink()

    def backup(self, name: str, data: bytes) -> None:
        """Database backups go to a separate private container."""
        if not self.blob:
            return
        c = self.svc.get_container_client("backups")
        if not c.exists():
            c.create_container()
        c.upload_blob(name, data, overwrite=True)
