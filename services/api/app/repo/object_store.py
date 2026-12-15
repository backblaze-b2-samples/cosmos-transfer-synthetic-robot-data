"""Object storage seam for the pipeline.

`ObjectStore` is the narrow surface the services use (put, get, head, list,
copy, delete, presign). `B2ObjectStore` implements it over the one boto3 client
in `b2_client.py`, so every pipeline call carries the sample's user agent and
the S3 endpoint derived from B2_REGION. Unit tests swap in an in-memory fake.
"""

import hashlib
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Protocol

from botocore.exceptions import BotoCoreError, ClientError

from app.config import settings
from app.repo.b2_client import get_presigned_url, get_s3_client
from app.repo.list_cache import invalidate as invalidate_listing

_CHUNK = 1024 * 1024


class StoreError(RuntimeError):
    """Any storage failure, with the key it concerned."""


class StoreAccessDenied(StoreError):
    """B2 refused the call: the application key lacks the capability or key prefix.

    Its message is safe to show as is (no credentials, no raw boto text) and
    names the operation, the refused key prefix and the setup guide, so a
    wrongly scoped key is diagnosable from the UI or a failed run's `error`.
    """


SCOPED_KEY_DOC = "docs/setup-b2.md"
_ACCESS_DENIED_CODES = frozenset({"AccessDenied", "403", "Forbidden", "AllAccessDisabled"})


def key_prefix(key: str, *, is_prefix: bool = False) -> str:
    """The prefix a key lives under ("a/b/c.mp4" -> "a/b/"), as a scoped key sees it."""
    if is_prefix:
        return key or "(bucket root)"
    return key.rsplit("/", 1)[0] + "/" if "/" in key else "(bucket root)"


def access_denied_message(operation: str, prefix: str) -> str:
    return (f"B2 refused {operation} under '{prefix}': the application key is not allowed "
            f"this operation on that prefix. Use a Read and Write key for this bucket whose "
            f"file name prefix is empty or covers '{prefix}'; see {SCOPED_KEY_DOC} "
            f"(Scope the key).")


def _code(e: ClientError) -> str:
    return e.response.get("Error", {}).get("Code", "")


def _is_access_denied(e: Exception) -> bool:
    if not isinstance(e, ClientError):
        return False
    status = e.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
    return _code(e) in _ACCESS_DENIED_CODES or status == 403


def _store_error(operation: str, key: str, e: Exception, *, is_prefix: bool = False) -> StoreError:
    if _is_access_denied(e):
        return StoreAccessDenied(access_denied_message(operation, key_prefix(key, is_prefix=is_prefix)))
    return StoreError(f"B2 {operation} failed for '{key}': {e}")


@dataclass(frozen=True)
class ObjectHead:
    key: str
    size_bytes: int
    metadata: dict[str, str] = field(default_factory=dict)
    content_type: str = "application/octet-stream"


@dataclass(frozen=True)
class ListedObject:
    key: str
    size_bytes: int
    last_modified: datetime


class ObjectStore(Protocol):
    def put_bytes(self, key: str, data: bytes, content_type: str,
                  metadata: dict[str, str] | None = None) -> None: ...
    def put_file(self, key: str, path: Path, content_type: str,
                 metadata: dict[str, str] | None = None) -> None: ...
    def get_bytes(self, key: str) -> bytes: ...
    def download(self, key: str, dest: Path) -> None: ...
    def sha256_of(self, key: str) -> str: ...
    def head(self, key: str) -> ObjectHead | None: ...
    def list_objects(self, prefix: str) -> list[ListedObject]: ...
    def list_prefixes(self, prefix: str) -> list[str]: ...
    def copy(self, src: str, dst: str) -> None: ...
    def delete(self, key: str) -> None: ...
    def presign_get(self, key: str) -> str: ...


class B2ObjectStore:
    """ObjectStore over Backblaze B2's S3-compatible API."""

    @property
    def _bucket(self) -> str:
        return settings.b2_bucket_name

    def put_bytes(self, key, data, content_type, metadata=None):
        try:
            get_s3_client().put_object(Bucket=self._bucket, Key=key, Body=data,
                                       ContentType=content_type, Metadata=metadata or {})
        except (ClientError, BotoCoreError) as e:
            raise _store_error("put", key, e) from e
        invalidate_listing()

    def put_file(self, key, path, content_type, metadata=None):
        try:
            with open(path, "rb") as fh:
                get_s3_client().put_object(Bucket=self._bucket, Key=key, Body=fh,
                                           ContentType=content_type, Metadata=metadata or {})
        except (ClientError, BotoCoreError) as e:
            raise _store_error("put", key, e) from e
        invalidate_listing()

    def get_bytes(self, key):
        try:
            resp = get_s3_client().get_object(Bucket=self._bucket, Key=key)
            return resp["Body"].read()
        except (ClientError, BotoCoreError) as e:
            raise _store_error("get", key, e) from e

    def download(self, key, dest):
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            resp = get_s3_client().get_object(Bucket=self._bucket, Key=key)
            with open(dest, "wb") as fh:
                for chunk in resp["Body"].iter_chunks(_CHUNK):
                    fh.write(chunk)
        except (ClientError, BotoCoreError) as e:
            raise _store_error("download", key, e) from e

    def sha256_of(self, key):
        digest = hashlib.sha256()
        try:
            resp = get_s3_client().get_object(Bucket=self._bucket, Key=key)
            for chunk in resp["Body"].iter_chunks(_CHUNK):
                digest.update(chunk)
        except (ClientError, BotoCoreError) as e:
            raise _store_error("read", key, e) from e
        return digest.hexdigest()

    def head(self, key):
        try:
            resp = get_s3_client().head_object(Bucket=self._bucket, Key=key)
        except ClientError as e:
            if _code(e) in ("404", "NoSuchKey", "NotFound"):
                return None
            raise _store_error("head", key, e) from e
        except BotoCoreError as e:
            raise _store_error("head", key, e) from e
        return ObjectHead(key=key, size_bytes=resp["ContentLength"],
                          metadata=dict(resp.get("Metadata") or {}),
                          content_type=resp.get("ContentType", "application/octet-stream"))

    def _paginate(self, **kwargs) -> list[dict]:
        pages: list[dict] = []
        kwargs = {"Bucket": self._bucket, "MaxKeys": 1000, **kwargs}
        try:
            while True:
                resp = get_s3_client().list_objects_v2(**kwargs)
                pages.append(resp)
                if not resp.get("IsTruncated"):
                    return pages
                kwargs["ContinuationToken"] = resp["NextContinuationToken"]
        except (ClientError, BotoCoreError) as e:
            raise _store_error("list", kwargs.get("Prefix") or "", e, is_prefix=True) from e

    def list_objects(self, prefix):
        return [ListedObject(key=o["Key"], size_bytes=o["Size"], last_modified=o["LastModified"])
                for page in self._paginate(Prefix=prefix) for o in page.get("Contents", [])]

    def list_prefixes(self, prefix):
        return [p["Prefix"] for page in self._paginate(Prefix=prefix, Delimiter="/")
                for p in page.get("CommonPrefixes", [])]

    def copy(self, src, dst):
        try:
            get_s3_client().copy_object(Bucket=self._bucket, Key=dst,
                                        CopySource={"Bucket": self._bucket, "Key": src},
                                        MetadataDirective="COPY")
        except (ClientError, BotoCoreError) as e:
            if _is_access_denied(e):
                raise StoreAccessDenied(access_denied_message("copy", key_prefix(dst))) from e
            raise StoreError(f"B2 copy failed '{src}' -> '{dst}': {e}") from e
        invalidate_listing()

    def delete(self, key):
        try:
            get_s3_client().delete_object(Bucket=self._bucket, Key=key)
        except (ClientError, BotoCoreError) as e:
            raise _store_error("delete", key, e) from e
        invalidate_listing()

    def presign_get(self, key):
        return get_presigned_url(key, disposition="inline")


_store: ObjectStore | None = None


def get_object_store() -> ObjectStore:
    """The process-wide store. Tests replace it with `set_object_store`."""
    global _store
    if _store is None:
        _store = B2ObjectStore()
    return _store


def set_object_store(store: ObjectStore | None) -> None:
    global _store
    _store = store
