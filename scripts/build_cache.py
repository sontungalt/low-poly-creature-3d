"""Local, disposable build cache. Use a private writable directory per project."""
import hashlib
import json
import os
from pathlib import Path
import shutil
from zipfile import BadZipFile
import tempfile

import numpy as np


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def key(*items):
    h = hashlib.sha256()
    for item in items:
        if isinstance(item, Path):
            item = digest(item)
        if isinstance(item, np.ndarray):
            h.update(str((item.dtype, item.shape)).encode())
            h.update(np.ascontiguousarray(item).data)
        else:
            h.update(json.dumps(item, sort_keys=True, allow_nan=False,
                                default=lambda x: x.tolist()).encode())
        h.update(b"\0")
    return h.hexdigest()


def restore(cache, stage, token, dest, names):
    """Verify the whole expected set before copying. Never use cache-provided paths."""
    folder = cache / stage / token
    try:
        manifest = json.loads((folder / "manifest.json").read_text())
        if set(manifest) != set(names) or any(
            (folder / n).is_symlink() or digest(folder / n) != manifest[n] for n in names
        ):
            return False
    except (OSError, ValueError, TypeError):
        return False
    for n in names:
        shutil.copyfile(folder / n, dest / n)
    return True


def publish(cache, stage, token, source, names):
    """Only complete entries are visible. Concurrent writers may populate the same key."""
    parent = cache / stage
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        folder = Path(tmp) / "entry"
        folder.mkdir()
        for n in names:
            shutil.copyfile(source / n, folder / n)
        manifest = {n: digest(folder / n) for n in names}
        (folder / "manifest.json").write_text(json.dumps(manifest))
        try:
            folder.rename(parent / token)
        except OSError:
            if not (parent / token).is_dir():
                raise  # Existing or corrupt entries can be evicted by clearing the cache.


def lighting(cache, token, compute, hits):
    """Group chart layout, rasterization and two ray passes, leaving paint live."""
    if cache is None:
        return compute()
    folder = cache / "lighting"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (token + ".npz")
    try:
        with np.load(path, allow_pickle=False) as entry:
            values = tuple(entry[k] for k in ("uv", "ids", "pts", "nrm", "rays"))
            meta = json.loads(str(entry["meta"]))
            if str(entry["digest"]) == key(token, meta, *values):
                if hits is not None:
                    hits.append("lighting")
                print("Reusing UVs and lighting", flush=True)
                return (*values, meta)
    except (OSError, ValueError, KeyError, EOFError, BadZipFile):
        pass
    *values, meta = compute()
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        staged = Path(tmp) / "entry.npz"
        np.savez(staged, uv=values[0], ids=values[1], pts=values[2], nrm=values[3],
                 rays=values[4], meta=json.dumps(meta), digest=key(token, meta, *values))
        os.replace(staged, path)
    return (*values, meta)
