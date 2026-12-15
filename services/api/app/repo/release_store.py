"""Release prefixes `releases/<dataset>/v<N>/` and their `_SUCCESS.json`."""

from app.repo import keys
from app.repo.object_store import ObjectStore
from app.types import ReleaseSuccess


def datasets(store: ObjectStore) -> list[str]:
    root = keys.releases_root()
    names = [p[len(root):].rstrip("/") for p in store.list_prefixes(root)]
    return sorted(n for n in names if keys.is_slug(n))


def versions(store: ObjectStore, dataset: str) -> list[int]:
    found = (keys.version_of(p, dataset) for p in store.list_prefixes(keys.dataset_prefix(dataset)))
    return sorted(v for v in found if v is not None)


def next_version(store: ObjectStore, dataset: str) -> int:
    """One above the highest existing `v<N>`, by listing."""
    existing = versions(store, dataset)
    return (existing[-1] + 1) if existing else 1


def prefix_has_objects(store: ObjectStore, prefix: str) -> bool:
    return bool(store.list_objects(prefix))


def read_success(store: ObjectStore, dataset: str, version: int) -> ReleaseSuccess | None:
    key = keys.release_success_key(dataset, version)
    if store.head(key) is None:
        return None
    return ReleaseSuccess.model_validate_json(store.get_bytes(key))


def write_success(store: ObjectStore, success: ReleaseSuccess) -> None:
    store.put_bytes(keys.release_success_key(success.dataset, success.version),
                    success.model_dump_json(indent=2).encode(), "application/json")
