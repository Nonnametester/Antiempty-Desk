"""Build clean OTA packages (update_vX.Y.Z.zip + version.json) and portable green releases."""

from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import re
import shutil
import struct
import sys
import zipfile
from ctypes import wintypes
from typing import Any

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNTIME_SRC = os.path.join(ROOT_DIR, "runtime")
ADDON_SRC = os.path.join(ROOT_DIR, "data", "addons21", "sequoia_spelling")
HELPER_SRC = os.path.join(ROOT_DIR, "data", "addons21", "759844606")

_ADDON_ALLOWED_SUFFIXES = (".py", ".dic", ".png", ".ico")
_ADDON_EXACT_FILES = ("CHANGELOG.txt", "custom_copy.json")
_README_VER_RE = re.compile(r"(当前版本\s*`)v\d+(?:\.\d+)+(`)")


def _sync_readme_version(text: str, version: str) -> str:
    """Keep Readme.txt / README.md version tag synchronized with manifest.json."""
    clean_v = str(version or "").strip().lstrip("vV")
    if not clean_v or not text:
        return text
    return _README_VER_RE.sub(rf"\g<1>v{clean_v}\g<2>", text)


def _sync_root_readme_file(version: str) -> None:
    readme_src = os.path.join(ROOT_DIR, "Readme.txt")
    if not os.path.isfile(readme_src):
        return
    try:
        with open(readme_src, "r", encoding="utf-8") as fh:
            orig = fh.read()
        updated = _sync_readme_version(orig, version)
        if updated != orig:
            with open(readme_src, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(updated)
    except Exception:
        pass


def _read_local_changelog() -> str:
    cl_path = os.path.join(ADDON_SRC, "CHANGELOG.txt")
    if os.path.isfile(cl_path):
        try:
            with open(cl_path, "r", encoding="utf-8") as fh:
                txt = fh.read().strip()
            if txt:
                return txt
        except Exception:
            pass
    manifest = _load_json(os.path.join(ADDON_SRC, "manifest.json"))
    return str(manifest.get("changelog") or "").strip()


def _load_json(path: str) -> dict[str, Any]:
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    return data if isinstance(data, dict) else {}


def build_clean_config(update_url: str = "", fresh_install: bool = False) -> dict[str, Any]:
    cfg = _load_json(os.path.join(ADDON_SRC, "config.json"))
    cfg["goal_name"] = ""
    cfg["cet4_exam_date"] = ""
    cfg["core_deck_id"] = 0
    cfg["vocab_deck_id"] = 0
    cfg["phrase_deck_id"] = 0
    cfg["adv_deck_id"] = 0
    cfg["block_official_updates"] = True
    cfg["auto_check_updates"] = True
    cfg["show_cloud_sync"] = True
    cfg["auto_sync_on_startup"] = False
    cfg["sync_server_url"] = ""
    cfg["ui_theme"] = "follow"
    cfg["holiday_theme"] = True
    cfg["ui_lang"] = "zh_CN"
    cfg["study_lang"] = ""
    cfg["plan_target_lang"] = "en"
    cfg["plan_scenario"] = "exam"
    cfg["plan_subfocus"] = "cet"
    cfg["plan_daily_mins"] = 20
    cfg["plan_target_level"] = "fluent"
    cfg["onboarding_done"] = not fresh_install
    cfg["browser_mix_word_phrase_sentence"] = False
    cfg["deck_lang_overrides"] = {}
    cfg["deck_sort_mode"] = "lang"
    cfg["deck_custom_order"] = []
    cfg["auto_enrich_cards"] = True
    cfg["user_display_name"] = ""
    cfg["close_action"] = "exit"
    if update_url:
        cfg["update_manifest_url"] = update_url.strip()
    elif "update_manifest_url" not in cfg:
        cfg["update_manifest_url"] = ""
    return cfg


def build_ota_package(
    out_dir: str,
    version: str,
    update_url: str = "",
    download_base_url: str = "",
    changelog: str = "",
) -> tuple[str, str]:
    """Build update_v{version}.zip (clean plugin code only) + version.json."""
    os.makedirs(out_dir, exist_ok=True)
    zip_name = f"update_v{version}.zip"
    zip_path = os.path.join(out_dir, zip_name)

    clean_cfg_bytes = json.dumps(build_clean_config(update_url), ensure_ascii=False, indent=4).encode("utf-8")
    manifest_bytes = open(os.path.join(ADDON_SRC, "manifest.json"), "rb").read()

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for fname in sorted(os.listdir(ADDON_SRC)):
            src = os.path.join(ADDON_SRC, fname)
            if not os.path.isfile(src):
                continue
            if fname.endswith(_ADDON_ALLOWED_SUFFIXES) or fname in _ADDON_EXACT_FILES:
                zf.write(src, f"sequoia_spelling/{fname}")
        zf.writestr("sequoia_spelling/manifest.json", manifest_bytes)
        zf.writestr("sequoia_spelling/config.json", clean_cfg_bytes)

    with open(zip_path, "rb") as fh:
        sha256_hex = hashlib.sha256(fh.read()).hexdigest()

    base = download_base_url.rstrip("/")
    dl_url = f"{base}/{zip_name}" if base else zip_name
    eff_changelog = (changelog or "").strip() or _read_local_changelog() or f"Antiempty Desk v{version} 更新包（仅升级插件代码，保留用户本地数据）"
    manifest_out = {
        "version": version,
        "download_url": dl_url,
        "sha256": sha256_hex,
        "changelog": eff_changelog,
    }
    ver_path = os.path.join(out_dir, "version.json")
    with open(ver_path, "w", encoding="utf-8") as fh:
        json.dump(manifest_out, fh, ensure_ascii=False, indent=2)

    return zip_path, ver_path


def _copy_clean_addon(dst_addon_dir: str, update_url: str = "", fresh_install: bool = False) -> None:
    os.makedirs(dst_addon_dir, exist_ok=True)
    for fname in sorted(os.listdir(ADDON_SRC)):
        src = os.path.join(ADDON_SRC, fname)
        if not os.path.isfile(src):
            continue
        if fname.endswith(_ADDON_ALLOWED_SUFFIXES) or fname in _ADDON_EXACT_FILES or fname == "manifest.json":
            shutil.copy2(src, os.path.join(dst_addon_dir, fname))
    with open(os.path.join(dst_addon_dir, "config.json"), "w", encoding="utf-8") as fh:
        json.dump(build_clean_config(update_url, fresh_install=fresh_install), fh, ensure_ascii=False, indent=4)


def _copy_clean_helper(dst_helper_dir: str) -> None:
    if not os.path.isdir(HELPER_SRC):
        return

    def _ignore(_cur: str, names: list[str]) -> list[str]:
        return [n for n in names if n in ("__pycache__", "meta.json")]

    shutil.copytree(HELPER_SRC, dst_helper_dir, ignore=_ignore)
    # Carry only public identification fields, never per-user helper settings.
    meta_src = os.path.join(HELPER_SRC, "meta.json")
    raw_meta = _load_json(meta_src) if os.path.isfile(meta_src) else {}
    meta = {k: raw_meta[k] for k in ("name", "mod", "conflicts", "max_point_version",
            "min_point_version", "branch_index") if k in raw_meta}
    meta.setdefault("name", "FSRS Helper")
    meta["disabled"] = False
    meta["update_enabled"] = False
    with open(os.path.join(dst_helper_dir, "meta.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, ensure_ascii=False)


def _create_clean_prefs_db(data_dir: str) -> None:
    """Pre-seed zero-user-data prefs21.db so first run opens straight into Antiempty Desk without raw Anki popups."""
    os.makedirs(data_dir, exist_ok=True)
    for p in (
        os.path.join(RUNTIME_SRC, "app_packages"),
        os.path.join(RUNTIME_SRC, "app_packages", "win32"),
        os.path.join(RUNTIME_SRC, "app_packages", "win32", "lib"),
        os.path.join(RUNTIME_SRC, "app_packages", "pywin32_system32"),
    ):
        if os.path.isdir(p) and p not in sys.path:
            sys.path.insert(0, p)
    if hasattr(os, "add_dll_directory") and os.path.isdir(RUNTIME_SRC):
        try:
            os.add_dll_directory(RUNTIME_SRC)
        except Exception:
            pass

    import anki.lang
    from aqt.profiles import ProfileManager

    try:
        anki.lang.set_lang("zh_CN")
    except Exception:
        pass

    pm = ProfileManager(data_dir)
    pm.setupMeta()
    pm.meta["firstRun"] = False
    pm.meta["defaultLang"] = "zh_CN"
    pm.meta["updates"] = False
    pm.meta["check_for_updates"] = 0
    pm.meta["check_for_addon_updates"] = 0
    pm.meta["theme"] = 0
    existing = list(pm.profiles())
    if "默认学习档" not in existing:
        if existing:
            pm.openProfile(existing[0])
            pm.rename("默认学习档")
        else:
            pm.create("默认学习档")
            pm.openProfile("默认学习档")
    else:
        pm.openProfile("默认学习档")
    for extra_p in list(pm.profiles()):
        if extra_p != "默认学习档":
            pm.db.execute("delete from profiles where name = ?", extra_p)
            extra_dir = os.path.join(data_dir, extra_p)
            if os.path.isdir(extra_dir):
                shutil.rmtree(extra_dir, ignore_errors=True)
    pm.db.commit()
    pm.profile["autoSync"] = False
    pm.profile["autoSyncMediaMinutes"] = 0
    pm.set_last_loaded_profile_name("默认学习档")
    pm.save()
    pm.db.close()

    # Remove Anki's generic data/README.txt or any accidental sync keys/collections
    readme_extra = os.path.join(data_dir, "README.txt")
    if os.path.isfile(readme_extra):
        try:
            os.remove(readme_extra)
        except Exception:
            pass
    prof_dir = os.path.join(data_dir, "默认学习档")
    if os.path.isdir(prof_dir):
        for fn in os.listdir(prof_dir):
            if fn.startswith("collection"):
                try:
                    os.remove(os.path.join(prof_dir, fn))
                except Exception:
                    pass


def _pad4(b: bytes) -> bytes:
    rem = len(b) % 4
    return b + (b"\x00" * (4 - rem) if rem else b"")


def _ver_block(key: str, value: bytes, wtype: int, children: bytes = b"") -> bytes:
    key_b = (key + "\x00").encode("utf-16-le")
    header = struct.pack("<HHH", 0, (len(value) // 2 if wtype == 1 else len(value)), wtype) + key_b
    body = _pad4(header)
    if value:
        body += value
    if children:
        body = _pad4(body) + children
    return struct.pack("<H", len(body)) + body[2:]


def _build_vs_version_info(strings: dict[str, str], ver_tuple: tuple[int, int, int, int] = (1, 0, 0, 0)) -> bytes:
    st_children = b""
    for k, v in strings.items():
        val_b = (v + "\x00").encode("utf-16-le")
        st_children = _pad4(st_children) + _ver_block(k, val_b, 1)
    lang_tbl = _ver_block("040904b0", b"", 1, st_children)
    sfi = _ver_block("StringFileInfo", b"", 1, lang_tbl)
    trans = _ver_block("Translation", struct.pack("<HH", 0x0409, 0x04B0), 0)
    vfi = _ver_block("VarFileInfo", b"", 1, trans)
    ms = (ver_tuple[0] << 16) | ver_tuple[1]
    ls = (ver_tuple[2] << 16) | ver_tuple[3]
    fixed = struct.pack("<13I", 0xFEEF04BD, 0x00010000, ms, ls, ms, ls, 0x3F, 0, 0x00040004, 1, 0, 0, 0)
    return _ver_block("VS_VERSION_INFO", fixed, 0, _pad4(sfi) + vfi)


def rebrand_runtime_exe(exe_path: str, ico_path: str, version_str: str = "1.0.0") -> None:
    """Replace embedded Anki icon & VS_VERSION_INFO (and strip stale signature) on a Windows PE binary."""
    if os.name != "nt" or not os.path.isfile(exe_path) or not os.path.isfile(ico_path):
        return

    parts = [int(x) for x in version_str.split(".") if x.isdigit()][:4]
    while len(parts) < 4:
        parts.append(0)
    ver_tuple = (parts[0], parts[1], parts[2], parts[3])
    ver_dot = ".".join(str(x) for x in ver_tuple)

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    imagehlp = ctypes.WinDLL("imagehlp", use_last_error=True)

    kernel32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    kernel32.CreateFileW.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
    imagehlp.ImageEnumerateCertificates.argtypes = [wintypes.HANDLE, wintypes.WORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p, wintypes.DWORD]
    imagehlp.ImageEnumerateCertificates.restype = wintypes.BOOL
    imagehlp.ImageRemoveCertificate.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    imagehlp.ImageRemoveCertificate.restype = wintypes.BOOL
    kernel32.LoadLibraryExW.argtypes = [wintypes.LPCWSTR, wintypes.HANDLE, wintypes.DWORD]
    kernel32.LoadLibraryExW.restype = wintypes.HMODULE
    kernel32.FreeLibrary.argtypes = [wintypes.HMODULE]
    kernel32.FreeLibrary.restype = wintypes.BOOL
    enum_cb_t = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMODULE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)
    enum_lang_cb_t = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMODULE, ctypes.c_void_p, ctypes.c_void_p, wintypes.WORD, ctypes.c_void_p)
    kernel32.EnumResourceNamesW.argtypes = [wintypes.HMODULE, ctypes.c_void_p, enum_cb_t, ctypes.c_void_p]
    kernel32.EnumResourceNamesW.restype = wintypes.BOOL
    kernel32.EnumResourceLanguagesW.argtypes = [wintypes.HMODULE, ctypes.c_void_p, ctypes.c_void_p, enum_lang_cb_t, ctypes.c_void_p]
    kernel32.EnumResourceLanguagesW.restype = wintypes.BOOL
    kernel32.BeginUpdateResourceW.argtypes = [wintypes.LPCWSTR, wintypes.BOOL]
    kernel32.BeginUpdateResourceW.restype = wintypes.HANDLE
    kernel32.UpdateResourceW.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p, wintypes.WORD, ctypes.c_void_p, wintypes.DWORD]
    kernel32.UpdateResourceW.restype = wintypes.BOOL
    kernel32.EndUpdateResourceW.argtypes = [wintypes.HANDLE, wintypes.BOOL]
    kernel32.EndUpdateResourceW.restype = wintypes.BOOL

    # Strip original Authenticode certificate so modified binary shows NotSigned cleanly instead of HashMismatch
    hfile = kernel32.CreateFileW(exe_path, 0xC0000000, 0, None, 3, 0, None)
    if hfile == wintypes.HANDLE(-1).value:
        raise OSError(f"Cannot open {exe_path} for PE rebranding (err={ctypes.get_last_error()})")
    try:
        cert_cnt = wintypes.DWORD(0)
        imagehlp.ImageEnumerateCertificates(hfile, 255, ctypes.byref(cert_cnt), None, 0)
        while cert_cnt.value > 0:
            if not imagehlp.ImageRemoveCertificate(hfile, 0):
                raise OSError(f"ImageRemoveCertificate failed (err={ctypes.get_last_error()})")
            cert_cnt.value -= 1
    finally:
        kernel32.CloseHandle(hfile)

    with open(ico_path, "rb") as ifh:
        ico_bytes = ifh.read()
    _res, _itype, img_count = struct.unpack_from("<HHH", ico_bytes, 0)
    grp = bytearray(struct.pack("<HHH", 0, 1, img_count))
    icons: list[tuple[int, bytes]] = []
    for i in range(img_count):
        w, h, cc, res, planes, bpp, size, off = struct.unpack_from("<BBBBHHII", ico_bytes, 6 + i * 16)
        icon_id = i + 1
        grp += struct.pack("<BBBBHHIH", w, h, cc, res, planes or 1, bpp or 32, size, icon_id)
        icons.append((icon_id, ico_bytes[off:off + size]))

    existing_entries: list[tuple[int, int | str, int]] = []
    hmod = kernel32.LoadLibraryExW(exe_path, None, 0x00000002)
    if not hmod:
        raise OSError(f"LoadLibraryExW failed for {exe_path} (err={ctypes.get_last_error()})")
    try:
        for rtype in (3, 14, 16):
            names: list[int | str] = []

            def _cb(_hm: Any, _rt: Any, name: Any, _lp: Any) -> bool:
                names.append(int(name) if name < 0x10000 else ctypes.wstring_at(name))
                return True

            cb_inst = enum_cb_t(_cb)
            kernel32.EnumResourceNamesW(hmod, ctypes.c_void_p(rtype), cb_inst, 0)
            for nm in names:
                nm_arg = ctypes.c_void_p(nm) if isinstance(nm, int) else ctypes.cast(ctypes.c_wchar_p(nm), ctypes.c_void_p)
                langs: list[int] = []

                def _lcb(_hm: Any, _rt: Any, _rn: Any, lang: int, _lp: Any) -> bool:
                    langs.append(int(lang))
                    return True

                lcb_inst = enum_lang_cb_t(_lcb)
                kernel32.EnumResourceLanguagesW(hmod, ctypes.c_void_p(rtype), nm_arg, lcb_inst, 0)
                for lg in langs:
                    existing_entries.append((rtype, nm, lg))
    finally:
        kernel32.FreeLibrary(hmod)

    def _upd(hupd: Any, rtype: int, rname: int | str, lang: int, data_bytes: bytes | None) -> None:
        nm_arg = ctypes.c_void_p(rname) if isinstance(rname, int) else ctypes.cast(ctypes.c_wchar_p(rname), ctypes.c_void_p)
        if data_bytes is None:
            ok = kernel32.UpdateResourceW(hupd, ctypes.c_void_p(rtype), nm_arg, lang, None, 0)
        else:
            buf = ctypes.create_string_buffer(data_bytes, len(data_bytes))
            ok = kernel32.UpdateResourceW(hupd, ctypes.c_void_p(rtype), nm_arg, lang, ctypes.byref(buf), len(data_bytes))
        if not ok:
            raise OSError(f"UpdateResourceW failed {(rtype, rname, lang)} err={ctypes.get_last_error()}")

    # Pass 1: Clear old Anki icons & VS_VERSION_INFO
    hupd1 = kernel32.BeginUpdateResourceW(exe_path, False)
    if not hupd1:
        raise OSError(f"BeginUpdateResourceW(1) failed err={ctypes.get_last_error()}")
    for rtype, nm, lg in existing_entries:
        _upd(hupd1, rtype, nm, lg, None)
    if not kernel32.EndUpdateResourceW(hupd1, False):
        raise OSError(f"EndUpdateResourceW(1) failed err={ctypes.get_last_error()}")

    # Pass 2: Inject Antiempty Desk icons & VS_VERSION_INFO
    hupd2 = kernel32.BeginUpdateResourceW(exe_path, False)
    if not hupd2:
        raise OSError(f"BeginUpdateResourceW(2) failed err={ctypes.get_last_error()}")
    for icon_id, blob in icons:
        _upd(hupd2, 3, icon_id, 1033, blob)
    grp_id = next((nm for rt, nm, _ in existing_entries if rt == 14), 1)
    _upd(hupd2, 14, grp_id, 1033, bytes(grp))
    ver_blob = _build_vs_version_info(
        {
            "CompanyName": "Antiempty Desk",
            "FileDescription": "Antiempty Desk",
            "FileVersion": ver_dot,
            # Keep InternalName="anki" because Briefcase's C++ stub reads it to locate runtime/app/anki
            "InternalName": "anki",
            "LegalCopyright": "Antiempty Desk (AGPL-3.0)",
            "OriginalFilename": "AntiemptyDesk.exe",
            "ProductName": "Antiempty Desk",
            "ProductVersion": ver_dot,
        },
        ver_tuple=ver_tuple,
    )
    _upd(hupd2, 16, 1, 1033, ver_blob)
    if not kernel32.EndUpdateResourceW(hupd2, False):
        raise OSError(f"EndUpdateResourceW(2) failed err={ctypes.get_last_error()}")


def build_full_release(out_dir: str, version: str, update_url: str = "") -> tuple[str, str]:
    """Create a zero-user-data portable folder + zip archive ready to share."""
    os.makedirs(out_dir, exist_ok=True)
    pkg_name = f"AntiemptyDesk_v{version}"
    stage_dir = os.path.join(out_dir, pkg_name)
    if os.path.exists(stage_dir):
        shutil.rmtree(stage_dir)
    os.makedirs(stage_dir, exist_ok=True)

    # Copy root native launcher & preserve runtime\AntiemptyDesk.exe (never rename to engine.exe, which triggers Windows Game Auto-HDR)
    root_exe = os.path.join(ROOT_DIR, "AntiemptyDesk.exe")
    if os.path.isfile(root_exe):
        shutil.copy2(root_exe, os.path.join(stage_dir, "AntiemptyDesk.exe"))

    # Copy clean runtime\ subfolder (preserving bytecode-only .pyc files needed by Anki 26)
    runtime_dst = os.path.join(stage_dir, "runtime")
    shutil.copytree(
        RUNTIME_SRC,
        runtime_dst,
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    stale_engine_exe = os.path.join(runtime_dst, "engine.exe")
    if os.path.isfile(stale_engine_exe):
        try:
            os.remove(stale_engine_exe)
        except Exception:
            pass
    ico_src = os.path.join(ADDON_SRC, "app_icon.ico")
    ico_dst = os.path.join(runtime_dst, "antiempty_desk.ico")
    if os.path.isfile(ico_src):
        shutil.copy2(ico_src, ico_dst)
    rt_exe = os.path.join(runtime_dst, "AntiemptyDesk.exe")
    if os.path.isfile(rt_exe) and os.path.isfile(ico_src):
        rebrand_runtime_exe(rt_exe, ico_src, version_str=version)

    # Copy LICENSE.txt, NOTICE.txt, version-synced Readme.txt & verbatim GitHub README.md cleanly at root
    for doc_name in ("LICENSE.txt", "NOTICE.txt", "Readme.txt", "README.md"):
        doc_src = os.path.join(ROOT_DIR, doc_name)
        if os.path.isfile(doc_src):
            doc_dst = os.path.join(stage_dir, doc_name)
            if doc_name == "Readme.txt":
                with open(doc_src, "r", encoding="utf-8") as fh:
                    readme_txt = _sync_readme_version(fh.read(), version)
                with open(doc_dst, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(readme_txt)
            else:
                shutil.copy2(doc_src, doc_dst)
    docs_assets_src = os.path.join(ROOT_DIR, "assets", "docs")
    if os.path.isdir(docs_assets_src):
        docs_assets_dst = os.path.join(stage_dir, "assets", "docs")
        os.makedirs(docs_assets_dst, exist_ok=True)
        for filename in ("sponsor_wechat.png", "sponsor_alipay.jpg"):
            img_src = os.path.join(docs_assets_src, filename)
            if os.path.isfile(img_src):
                shutil.copy2(img_src, os.path.join(docs_assets_dst, filename))

    # Ensure desktop shortcut creator at clean root pointing to AntiemptyDesk.exe
    vbs_content = (
        'Set WshShell = CreateObject("WScript.Shell")\r\n'
        'Set FSO = CreateObject("Scripting.FileSystemObject")\r\n'
        'curDir = FSO.GetParentFolderName(WScript.ScriptFullName)\r\n'
        'desktop = WshShell.SpecialFolders("Desktop")\r\n'
        'Set lnk = WshShell.CreateShortcut(desktop & "\\Antiempty Desk.lnk")\r\n'
        'lnk.TargetPath = curDir & "\\AntiemptyDesk.exe"\r\n'
        'lnk.Arguments = ""\r\n'
        'lnk.WorkingDirectory = curDir\r\n'
        'lnk.IconLocation = curDir & "\\AntiemptyDesk.exe,0"\r\n'
        'lnk.Save\r\n'
        'MsgBox "已在桌面创建「Antiempty Desk」快捷方式！", 64, "完成"\r\n'
    )
    with open(os.path.join(stage_dir, "创建桌面快捷方式.vbs"), "w", encoding="utf-16") as fh:
        fh.write(vbs_content)

    data_dst = os.path.join(stage_dir, "data")
    _create_clean_prefs_db(data_dst)
    addons_dst = os.path.join(data_dst, "addons21")
    _copy_clean_addon(os.path.join(addons_dst, "sequoia_spelling"), update_url=update_url, fresh_install=True)
    _copy_clean_helper(os.path.join(addons_dst, "759844606"))

    full_zip = os.path.join(out_dir, f"{pkg_name}.zip")
    if os.path.exists(full_zip):
        os.remove(full_zip)
    with zipfile.ZipFile(full_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for base, _dirs, files in os.walk(stage_dir):
            for fname in files:
                fpath = os.path.join(base, fname)
                arc = os.path.relpath(fpath, out_dir).replace("\\", "/")
                zf.write(fpath, arc)

    return stage_dir, full_zip


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def build_github_source_bundle(out_dir: str, version: str, update_url: str = "") -> tuple[str, str]:
    """Create a clean GitHub-ready source repo folder and source release zip (AGPL-3.0 compliant)."""
    os.makedirs(out_dir, exist_ok=True)
    repo_dir = os.path.join(out_dir, "github_repo")
    if os.path.exists(repo_dir):
        shutil.rmtree(repo_dir)
    os.makedirs(repo_dir, exist_ok=True)

    # 1. Verbatim GNU AGPL-3.0 LICENSE at repo root (for GitHub SPDX license detection)
    lic_src = os.path.join(ROOT_DIR, "LICENSE.txt")
    if os.path.isfile(lic_src):
        shutil.copy2(lic_src, os.path.join(repo_dir, "LICENSE"))

    # 2. Upstream attribution & AGPL-3.0 Section 5(a) notice
    notice_src = os.path.join(ROOT_DIR, "NOTICE.txt")
    if os.path.isfile(notice_src):
        shutil.copy2(notice_src, os.path.join(repo_dir, "NOTICE.txt"))

    # 3. README.md (from Readme.txt + Build from Source & Release Assets guide)
    readme_src = os.path.join(ROOT_DIR, "Readme.txt")
    readme_body = ""
    if os.path.isfile(readme_src):
        with open(readme_src, "r", encoding="utf-8") as fh:
            readme_body = _sync_readme_version(fh.read(), version).rstrip() + "\n"
    build_guide = f"""
---

## 仓库目录结构

```text
Antiempty-Desk/
├── LICENSE                      # GNU AGPL-3.0 完整协议原文
├── NOTICE.txt                   # 上游 Anki / FSRS Helper 声明与修改说明
├── README.md                    # 项目说明与构建指南
├── .gitignore                   # Git 忽略规则
├── src/
│   └── sequoia_spelling/        # Antiempty Desk 核心插件源码与界面资源
└── tools/
    ├── launcher.cs              # Windows 原生启动器源码（编译生成 AntiemptyDesk.exe）
    ├── build_release.py         # 绿色发行版 / OTA 热更新包 / GitHub 源码包构建脚本
    ├── run_release.ps1          # 一键构建脚本
    └── 打包分发.bat              # Windows 双击构建入口
```

---

## 从源码构建（Windows）

1. **准备 Anki 运行时**：获取开源 Anki 26.11 Windows 运行时目录，将其放置在项目根目录的 `runtime/` 文件夹下（同时保留 `runtime/AntiemptyDesk.exe` 或 `runtime/anki.exe`）。
2. **部署插件源码**：将本仓库中的 `src/sequoia_spelling/` 复制到 `data/addons21/sequoia_spelling/`。
3. **编译原生启动器 `AntiemptyDesk.exe`**（使用 Windows 自带 .NET Framework `csc.exe`）：
   ```powershell
   C:\\Windows\\Microsoft.NET\\Framework64\\v4.0.30319\\csc.exe /nologo /target:winexe /optimize+ /win32icon:src\\sequoia_spelling\\app_icon.ico /out:AntiemptyDesk.exe tools\\launcher.cs
   ```
4. **打包发行版与热更新包**：
   ```powershell
   powershell -ExecutionPolicy Bypass -File tools\\run_release.ps1
   ```
   构建完成后，`release/` 目录将生成：
   - `AntiemptyDesk_v{version}.zip`：面向普通用户的 Windows 绿色免安装发行版
   - `AntiemptyDesk_v{version}_source.zip`：纯净源码压缩包（可直接附于 GitHub Releases）
   - `update_v{version}.zip` 与 `version.json`：插件 OTA 增量热更新包与清单
   - `SHA256SUMS.txt`：发行文件 SHA-256 校验值
"""
    sponsor = """## 支持作者 请作者喝杯咖啡 / Support the Author

Antiempty Desk 遵循 GNU AGPL-3.0 协议完全开源免费，所有功能均免费提供无任何限制。如果本软件对你的生活与学习有所帮助，欢迎支持作者持续维护与迭代：

- **爱发电（国内网页赞助）：** https://afdian.com/a/TeCyad
- **Ko-fi (International / Buy Me a Coffee):** https://ko-fi.com/TeCyad

<table>
  <tr>
    <td align="center">
      <img src="assets/docs/sponsor_wechat.png" alt="微信赞赏码" width="210" /><br />
      <sub>微信赞赏</sub>
    </td>
    <td align="center">
      <img src="assets/docs/sponsor_alipay.jpg" alt="支付宝收款码" width="210" /><br />
      <sub>支付宝赞赏</sub>
    </td>
  </tr>
</table>"""
    docs = os.path.join(repo_dir,"assets","docs")
    os.makedirs(docs,exist_ok=True)
    for filename in ("sponsor_wechat.png","sponsor_alipay.jpg"):
        shutil.copy2(os.path.join(ROOT_DIR,"assets","docs",filename),docs)
    github_readme_src = os.path.join(ROOT_DIR, "README.md")
    if os.path.isfile(github_readme_src):
        shutil.copy2(github_readme_src, os.path.join(repo_dir, "README.md"))
    else:
        with open(os.path.join(repo_dir, "README.md"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(readme_body + "\n" + build_guide.strip() + "\n\n" + sponsor + "\n")

    # 4. .gitignore preventing runtime binaries, personal Anki data, and build outputs from leaking
    gitignore_text = (
        "# Runtime binaries & third-party bundled runtime\n"
        "runtime/\n"
        "*.exe\n"
        "*.dll\n"
        "*.pyd\n\n"
        "# Personal user profiles & Anki collection data\n"
        "data/\n"
        "*.anki2\n"
        "*.anki2-wal\n"
        "*.anki2-shm\n"
        "*.apkg\n"
        "meta.json\n"
        "stats.json\n"
        "proficiency.json\n"
        "quiz_history.json\n"
        "study_history.json\n"
        "gloss_cache.json\n"
        "ui_i18n_cache.json\n"
        "_tts_cache/\n\n"
        "# Release outputs & archives\n"
        "release/\n"
        "*.zip\n\n"
        "# Python & IDE artifacts\n"
        "__pycache__/\n"
        "*.py[cod]\n"
        ".vscode/\n"
        ".idea/\n"
        "Thumbs.db\n"
        ".DS_Store\n"
    )
    with open(os.path.join(repo_dir, ".gitignore"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(gitignore_text)

    # 5. Clean addon source code under src/sequoia_spelling/
    addon_dst = os.path.join(repo_dir, "src", "sequoia_spelling")
    _copy_clean_addon(addon_dst, update_url=update_url, fresh_install=True)

    # 6. Clean build & launcher tools under tools/
    tools_src = os.path.join(ROOT_DIR, "tools")
    tools_dst = os.path.join(repo_dir, "tools")
    os.makedirs(tools_dst, exist_ok=True)
    for tool_name in ("launcher.cs", "build_release.py", "run_release.ps1", "打包分发.bat"):
        src_path = os.path.join(tools_src, tool_name)
        if os.path.isfile(src_path):
            shutil.copy2(src_path, os.path.join(tools_dst, tool_name))

    # Only isolated regression tests belong in the source archive.
    for name in ("verify_v120.py","verify_smart_review.py","verify_adaptive.py","verify_backup_dialog.py",
                 "verify_duplicates.py","verify_groups_next.py","verify_group_web.py","verify_review_events.py",
                 "verify_v124.py","verify_health.py","verify_snapshots.py","verify_learning123.py","verify_post123.py","verify_spelling_diff.cjs"):
        test_src = os.path.join(tools_src, "tests", name)
        if os.path.isfile(test_src):
            os.makedirs(os.path.join(tools_dst, "tests"), exist_ok=True)
            shutil.copy2(test_src, os.path.join(tools_dst, "tests", name))

    # 7. Package AntiemptyDesk_v{version}_source.zip for GitHub Releases attachment
    src_pkg_name = f"AntiemptyDesk_v{version}_source"
    src_zip = os.path.join(out_dir, f"{src_pkg_name}.zip")
    if os.path.exists(src_zip):
        os.remove(src_zip)
    with zipfile.ZipFile(src_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for base, _dirs, files in os.walk(repo_dir):
            for fname in sorted(files):
                fpath = os.path.join(base, fname)
                rel = os.path.relpath(fpath, repo_dir).replace("\\", "/")
                zf.write(fpath, f"{src_pkg_name}/{rel}")

    return repo_dir, src_zip


def write_sha256sums(out_dir: str, file_paths: list[str]) -> str:
    """Write standard SHA256SUMS.txt for GitHub Releases verification."""
    lines: list[str] = []
    for path in file_paths:
        if path and os.path.isfile(path):
            lines.append(f"{_sha256_file(path)}  {os.path.basename(path)}")
    out_path = os.path.join(out_dir, "SHA256SUMS.txt")
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + ("\n" if lines else ""))
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Build OTA update and clean portable Anki release.")
    parser.add_argument("--out", default=os.path.join(ROOT_DIR, "release"), help="Output directory")
    parser.add_argument("--ota-only", action="store_true", help="Only build OTA update zip and version.json")
    parser.add_argument("--update-url", default="", help="Optional version.json URL baked into release config")
    parser.add_argument("--download-base-url", default="", help="Optional base URL prefix for download_url in version.json")
    parser.add_argument("--changelog", default="", help="Release changelog text for version.json")
    args = parser.parse_args()
    # Embedded Python on Windows may still enforce MAX_PATH for deep Qt resource names.
    args.out = os.path.abspath(args.out)
    if os.name == "nt" and re.match(r"^[A-Za-z]:", args.out) and len(args.out) > 80:
        args.out = "\\\\?\\" + args.out

    manifest = _load_json(os.path.join(ADDON_SRC, "manifest.json"))
    version = str(manifest.get("version") or "1.0.0").strip()
    _sync_root_readme_file(version)

    ota_zip, ver_json = build_ota_package(
        args.out,
        version,
        update_url=args.update_url,
        download_base_url=args.download_base_url,
        changelog=args.changelog,
    )
    print(f"[OTA] Zip: {ota_zip}")
    print(f"[OTA] Manifest: {ver_json}")

    if not args.ota_only:
        stage_dir, full_zip = build_full_release(args.out, version, update_url=args.update_url)
        print(f"[FULL] Folder: {stage_dir}")
        print(f"[FULL] Archive: {full_zip}")

        repo_dir, src_zip = build_github_source_bundle(args.out, version, update_url=args.update_url)
        print(f"[GITHUB] Repo Dir: {repo_dir}")
        print(f"[GITHUB] Source Zip: {src_zip}")

        sums_path = write_sha256sums(args.out, [full_zip, src_zip, ota_zip])
        print(f"[RELEASE] Checksums: {sums_path}")


if __name__ == "__main__":
    main()
