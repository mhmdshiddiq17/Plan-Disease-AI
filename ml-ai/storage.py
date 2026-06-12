from __future__ import annotations

import mimetypes
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class StoredObject:
    body: bytes
    content_type: str


def normalize_object_key(key: str) -> str:
    cleaned = key.strip().lstrip("/")
    if cleaned.startswith("uploads/"):
        cleaned = cleaned.split("uploads/", 1)[1]
    if not cleaned or ".." in Path(cleaned).parts:
        raise ValueError("Object key tidak valid.")
    return cleaned


def upload_path_for_key(key: str) -> str:
    return f"/uploads/{normalize_object_key(key)}"


def key_from_upload_path(path_like: str | None) -> str | None:
    if not path_like:
        return None
    cleaned = path_like.strip()
    if not cleaned:
        return None
    if cleaned.startswith("/uploads/"):
        return normalize_object_key(cleaned.split("/uploads/", 1)[1])
    if cleaned.startswith("uploads/"):
        return normalize_object_key(cleaned.split("uploads/", 1)[1])
    return normalize_object_key(Path(cleaned).name)


class LocalStorage:
    def __init__(self, root: str | Path | None = None):
        self.root = Path(root or os.getenv("LOCAL_UPLOADS_DIR", "uploads"))
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        normalized = normalize_object_key(key)
        return self.root / normalized

    def save_bytes(self, key: str, data: bytes, content_type: str | None = None) -> str:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return upload_path_for_key(key)

    def read_bytes(self, key: str) -> StoredObject:
        path = self._path(key)
        if not path.exists() or not path.is_file():
            raise FileNotFoundError(key)
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        return StoredObject(path.read_bytes(), content_type)

    def delete(self, key: str) -> None:
        path = self._path(key)
        if path.exists() and path.is_file():
            path.unlink()

    def exists(self, key: str) -> bool:
        return self._path(key).exists()


class S3Storage:
    def __init__(self):
        self.endpoint_url = os.getenv("S3_ENDPOINT_URL")
        self.bucket = os.getenv("S3_BUCKET", "plant-disease-uploads")
        self.region = os.getenv("S3_REGION", "us-east-1")
        self.create_bucket = os.getenv("S3_CREATE_BUCKET", "1").strip().lower() in {
            "1",
            "true",
            "yes",
        }
        self._client = None
        self._bucket_checked = False

    @property
    def client(self):
        if self._client is None:
            import boto3

            self._client = boto3.client(
                "s3",
                endpoint_url=self.endpoint_url,
                region_name=self.region,
                aws_access_key_id=os.getenv("S3_ACCESS_KEY_ID"),
                aws_secret_access_key=os.getenv("S3_SECRET_ACCESS_KEY"),
            )
        return self._client

    def _ensure_bucket(self) -> None:
        if self._bucket_checked:
            return
        try:
            self.client.head_bucket(Bucket=self.bucket)
        except Exception:
            if not self.create_bucket:
                raise
            kwargs = {"Bucket": self.bucket}
            if self.region and self.region != "us-east-1":
                kwargs["CreateBucketConfiguration"] = {
                    "LocationConstraint": self.region,
                }
            self.client.create_bucket(**kwargs)
        self._bucket_checked = True

    def save_bytes(self, key: str, data: bytes, content_type: str | None = None) -> str:
        normalized = normalize_object_key(key)
        self._ensure_bucket()
        put_kwargs = {
            "Bucket": self.bucket,
            "Key": normalized,
            "Body": data,
        }
        if content_type:
            put_kwargs["ContentType"] = content_type
        self.client.put_object(**put_kwargs)
        return upload_path_for_key(normalized)

    def read_bytes(self, key: str) -> StoredObject:
        normalized = normalize_object_key(key)
        self._ensure_bucket()
        try:
            obj = self.client.get_object(Bucket=self.bucket, Key=normalized)
        except self.client.exceptions.NoSuchKey as err:
            raise FileNotFoundError(key) from err
        content_type = obj.get("ContentType") or mimetypes.guess_type(normalized)[0]
        return StoredObject(obj["Body"].read(), content_type or "application/octet-stream")

    def delete(self, key: str) -> None:
        normalized = normalize_object_key(key)
        self._ensure_bucket()
        self.client.delete_object(Bucket=self.bucket, Key=normalized)

    def exists(self, key: str) -> bool:
        normalized = normalize_object_key(key)
        self._ensure_bucket()
        try:
            self.client.head_object(Bucket=self.bucket, Key=normalized)
            return True
        except Exception:
            return False


def get_storage():
    backend = os.getenv("STORAGE_BACKEND", "local").strip().lower()
    if backend in {"s3", "minio"}:
        return S3Storage()
    if backend == "local":
        return LocalStorage()
    raise ValueError(f"STORAGE_BACKEND tidak dikenali: {backend}")
