"""Portable, local profile snapshots. Run database access only on the host collection queue."""
from __future__ import annotations

from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import shutil
import sqlite3
import stat
import tempfile
import unicodedata
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED

DB = "collection.anki2"
MEDIA = "collection.media"
DATA = "sequoia_data"
INDEX = "snapshot.json"
SETTINGS = "learning_settings.json"
RECORDS = {"stats.json", "study_history.json", "proficiency.json", "quiz_history.json",
           "gloss_cache.json", "resume_daily.json", "resume_extra.json"}
PREFS = set(("mode smart_enabled show_meaning_hint require_correction auto_flip_on_pass "
             "sound_effects auto_tag_mistakes mistake_tag auto_clear_mastered_mistake "
             "show_syllables_on_back early_review_weight lenient_accents fold_back_details "
             "plan_target_lang plan_scenario plan_subfocus plan_daily_mins plan_target_level "
             "core_deck_id vocab_deck_id phrase_deck_id adv_deck_id deck_lang_overrides "
             "deck_sort_mode deck_custom_order study_lang cet4_exam_date").split())
CHUNK = 1024 * 1024
INDEX_LIMIT = 48 * CHUNK
MAX_FILES = 150000


class SnapshotError(Exception):
    """Stable UI translation key, without profile or path information."""


def _check(ok, key="snap_invalid"):
    if not ok:
        raise SnapshotError(key)


def _valid_name(name):
    parts = name.split("/")
    _check(name in (DB, SETTINGS, INDEX)
           or (len(parts) == 2 and (parts[0] == MEDIA or (parts[0] == DATA and parts[1] in RECORDS))))
    for part in parts:
        _check(part and part == part.rstrip(" .") and not PureWindowsPath(part).is_reserved()
               and not any(ord(c) < 32 or c in '<>:"\\|?*' for c in part))


def _stamp(path):
    info = path.lstat()
    _check(not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
           and not stat.S_ISLNK(info.st_mode))
    return info.st_size, info.st_mtime_ns, info.st_ino


def _source_stamp(path):
    stamp = _stamp(path)
    if path.parent.name == DATA and path.name in RECORDS:
        # Record writers can restore in-place while preserving size and LastWriteTime.
        # Reuse the history cache's change-time check only for the few profile JSONs.
        if __package__:
            from . import data_store
        else:
            import data_store
        revision = data_store._file_stamp(path)
        _check(revision is not None, "snap_changed")
        return (*stamp, revision)
    return stamp


def _inventory(profile, tick):
    root = profile / DB
    _check(root.is_file(), "snap_missing")
    result = {DB: _stamp(root)}
    for folder in (MEDIA, DATA):
        base = profile / folder
        if not base.exists():
            continue
        _stamp(base)
        for path in base.iterdir():
            tick()
            if folder == DATA and path.name not in RECORDS:
                continue
            key = folder + "/" + path.name
            _valid_name(key)
            result[key] = _source_stamp(path)
            _check(path.is_file(), "snap_structure")
            _check(len(result) + 2 <= MAX_FILES, "snap_large")
    return result


def _space(directory, size):
    _check(shutil.disk_usage(directory).free >= size + 16 * CHUNK, "snap_space")


def _stream(src, dst, limit, tick):
    digest = hashlib.sha256()
    total = 0
    head = b""
    while True:
        tick()
        buf = src.read(CHUNK)
        if not buf:
            break
        if not total:
            head = buf[:16]
        total += len(buf)
        _check(total <= limit)
        digest.update(buf)
        if dst is not None:
            dst.write(buf)
    _check(total == limit)
    return digest.hexdigest(), head


def _read_index(z):
    items = z.infolist()
    _check(2 < len(items) <= MAX_FILES)
    names = set()
    for item in items:
        name = item.filename
        _valid_name(name)
        key = unicodedata.normalize("NFC", name).casefold()
        _check(key not in names and not item.is_dir() and item.orig_filename == name
               and item.compress_type in (ZIP_STORED, ZIP_DEFLATED)
               and not item.flag_bits & 1 and not stat.S_ISLNK(item.external_attr >> 16))
        names.add(key)
    _check(z.getinfo(INDEX).file_size <= INDEX_LIMIT)
    def unique_fields(pairs):
        fields = dict(pairs)
        _check(len(fields) == len(pairs))
        return fields

    meta = json.loads(z.read(INDEX), object_pairs_hook=unique_fields)
    _check(isinstance(meta, dict) and meta.get("format") == "AntiemptyDesk/1")
    files = meta.get("files")
    _check(isinstance(files, dict) and set(files) == set(z.namelist()) - {INDEX}
           and DB in files and SETTINGS in files)
    for name, rec in files.items():
        _check(isinstance(rec, dict) and type(rec.get("size")) is int
               and rec["size"] == z.getinfo(name).file_size)
    return meta


def _check_database(path, tick):
    """Check a detached snapshot only. No application tables or settings are modified."""
    uri = path.resolve().as_uri() + "?mode=ro&immutable=1"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.execute("pragma trusted_schema=off")
        db.execute("pragma query_only=on")
        # quick_check needs the schema's collation to exist but does not compare index sort order.
        db.create_collation("unicase", lambda a, b: (a.casefold()>b.casefold()) - (a.casefold()<b.casefold()))
        def progress():
            try:
                tick()
                return 0
            except SnapshotError:
                return 1
        db.set_progress_handler(progress, 10000)
        try:
            tables = {row[0] for row in db.execute("select name from sqlite_master where type='table'")}
            _check({"cards","notes","col","revlog"} <= tables)
            _check(db.execute("pragma quick_check(1)").fetchone() == ("ok",))
            return db.execute("select count(*) from notes").fetchone()[0]
        except sqlite3.DatabaseError as err:
            tick()
            raise SnapshotError("snap_invalid") from err


def _inspect(z, tick, directory=None, db_copy=None, *, meta=None):
    if meta is None:
        meta = _read_index(z)
    records = meta["files"]
    size = sum(z.getinfo(k).file_size for k in records)
    if directory:
        _space(directory, size + len(records)*4096)
    for name, rec in records.items():
        tick()
        with z.open(name) as inp:
            if directory or (name == DB and db_copy):
                target = directory / name if directory else db_copy
                target.parent.mkdir(exist_ok=True)
                with target.open("xb") as out:
                    digest, head = _stream(inp, out, rec["size"], tick)
            else:
                digest, head = _stream(inp, None, rec["size"], tick)
        _check(digest == rec.get("sha256"))
        if name == DB:
            _check(head == b"SQLite format 3\x00")
    note_count = _check_database(directory / DB if directory else db_copy, tick)
    return {"notes": note_count, "media": sum(k.startswith(MEDIA+"/") for k in records),
            "records": sum(k.startswith(DATA+"/") for k in records), "size": size}


def inspect_archive(path, tick=lambda: None):
    with ZipFile(path) as z, tempfile.TemporaryDirectory(prefix="aed-inspect-") as tmp:
        meta = _read_index(z)
        check = Path(tmp)/DB
        _space(check.parent, z.getinfo(DB).file_size)
        return _inspect(z, tick, db_copy=check, meta=meta)


def _outside(profile, target):
    root = profile.resolve(strict=True)
    _check(root not in target.resolve().parents and root != target.resolve(), "snap_location")


def create(col, profile, path, cfg, tick=lambda: None):
    """Use the exclusive host connection to copy the live WAL database without touching the source."""
    profile, path = Path(profile), Path(path)
    _check(Path(col.path).resolve() == (profile / DB).resolve(), "snap_missing")
    _outside(profile, path)
    _check(not path.exists(), "snap_exists")
    files = _inventory(profile, tick)
    _space(path.parent, sum(v[0] for v in files.values()) + files[DB][0] + len(files)*512)
    with tempfile.TemporaryDirectory(dir=path.parent, prefix=".aed-") as tmp:
        temp = Path(tmp)
        staged = temp / "staged.aedbackup"
        database = temp / DB
        settings = temp / SETTINGS
        settings.write_text(json.dumps({k:cfg[k] for k in PREFS if k in cfg}, ensure_ascii=False), "utf8")
        tick()
        def revision():
            return col.db.scalar("select total_changes()"), col.db.scalar("pragma data_version")
        initial = revision()
        col.db.execute("VACUUM INTO ?", str(database))
        index = {"format":"AntiemptyDesk/1","created":datetime.now(timezone.utc).isoformat(),"files":{}}
        with ZipFile(staged, "x", compression=ZIP_DEFLATED, compresslevel=3) as z:
            for key in [*files, SETTINGS]:
                source = temp / key if key in (DB, SETTINGS) else profile / key
                stamp = _source_stamp(source)
                if key not in (DB, SETTINGS):
                    _check(stamp == files[key], "snap_changed")
                with source.open("rb") as inp, z.open(key, "w", force_zip64=True) as out:
                    sha, _ = _stream(inp, out, stamp[0], tick)
                index["files"][key] = {"size":stamp[0], "sha256":sha}
            manifest = json.dumps(index, ensure_ascii=False).encode("utf8")
            _check(len(manifest) <= INDEX_LIMIT, "snap_large")
            z.writestr(INDEX, manifest)
        _check(files == _inventory(profile, tick) and initial == revision(), "snap_changed")
        # Release the working copy before re-reading the packaged database.
        database.unlink()
        with ZipFile(staged) as z:
            result = _inspect(z, tick, db_copy=database)
        tick()
        _publish(staged, path)
    return result


def _publish(source, final):
    _check(not final.exists(), "snap_exists")
    # Windows rename never replaces an existing file. Both paths are on the same volume.
    if os.name == "nt" or source.is_dir():
        source.rename(final)
    else:
        os.link(source, final)


def restore_copy(path, destination, profile, tick=lambda: None):
    """Publish a separate checked copy. No imports, live profile writes or setting changes."""
    destination = Path(destination)
    _outside(Path(profile), destination)
    _check(not destination.exists(), "snap_exists")
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix=".aed-") as tmp:
        target = Path(tmp) / "copy"
        target.mkdir()
        with ZipFile(path) as z:
            result = _inspect(z, tick, target)
        tick()
        _publish(target, destination)
    return result
