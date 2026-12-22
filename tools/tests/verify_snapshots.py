"""Run from an isolated project copy, never against a live profile."""
import io, zipfile, time, statistics
from unittest.mock import patch
from pathlib import Path
import os, sys, tempfile
import shutil
os.environ["QT_QPA_PLATFORM"]="offscreen"
package=Path(__file__).resolve().parents[2]
runtime=package/'runtime'/'app_packages'
src=package/'data'/'addons21'/'sequoia_spelling'
if not src.is_dir(): src=package/'src'/'sequoia_spelling'
sandbox=tempfile.TemporaryDirectory()
root=Path(sandbox.name)
dst=root/'data'/'addons21'/'sequoia_spelling'
dst.mkdir(parents=True)
for f in src.iterdir():
    if f.suffix in {'.py','.png','.ico','.dic'} or f.name in {'config.json','custom_copy.json','manifest.json'}:
        shutil.copy2(f,dst/f.name)

sys.path[:0]=list(map(str,[root/'data'/'addons21',root/'tools',runtime,runtime/'win32',runtime/'win32'/'lib',runtime/'pywin32_system32']))
from aqt.qt import QApplication,QMainWindow,QDialog,QEvent,Qt,QLabel,QPushButton,QScrollArea
app=QApplication([])
import sequoia_spelling as sq
from sequoia_spelling import app_theme as theme,i18n,free_practice as fp,quick_add,updater
from anki.collection import Collection


from sequoia_spelling import snapshots as st
import json, sqlite3
from zipfile import ZipFile
def fail(fn):
    try:
        fn()
    except (st.SnapshotError,KeyError,ValueError,zipfile.BadZipFile,OSError):
        return
    raise AssertionError("should reject")
with tempfile.TemporaryDirectory() as td:
    base=Path(td)
    profile=base/'示例'
    profile.mkdir()
    media=profile/st.MEDIA
    media.mkdir()
    records=profile/st.DATA
    records.mkdir()
    (media/'片段.mp3').write_bytes(b'x'*2240000)
    (records/'quiz_history.json').write_text('[]')
    (records/'unrelated.txt').write_text("not a learning record")
    archive=base/'copy.aedbackup'
    col=Collection(str(profile/st.DB))
    try:
        deck=col.decks.id('Lesson')
        n=col.new_note(col.models.by_name("Basic"))
        n["Front"]="resilient"
        n["Back"]="有韧性的"
        col.add_note(n,deck)
        cid=n.cards()[0].id
        due=col.get_card(cid).due
        cfg=dict(mode="blind",smart_enabled=True,sync_server_url="private",user_display_name="private")
        info=st.create(col,profile,archive,cfg)
        assert info['media']==1 and info['records']==1
        assert st.inspect_archive(archive)==info
        assert col.get_card(cid).due==due
        print("PASS live SQLite snapshot",info)
        fail(lambda:st.create(col,profile,archive,cfg))
        fail(lambda:st.create(col,profile,media/'test',cfg))
        with patch.object(st.shutil,"disk_usage",return_value=type("D",(),{"free":1})()):
            fail(lambda:st.create(col,profile,base/'no-space',cfg))
        def cancel():
            raise st.SnapshotError('cancel')
        fail(lambda:st.create(col,profile,base/'cancel',cfg,cancel))
        assert not (base/'cancel').exists()
        changed=base/'changed.aedbackup'
        def mutate():
            if list(base.glob('.aed-*/staged.aedbackup')) and not (media/'late.mp3').exists():
                (media/'late.mp3').write_bytes(b'late')
        fail(lambda:st.create(col,profile,changed,cfg,mutate))
        assert not changed.exists() and (media/'late.mp3').is_file()
        (media/'late.mp3').unlink()
        with ZipFile(archive) as z:
            assert "private" not in z.read(st.SETTINGS).decode()
            assert not any("unrelated" in k for k in z.namelist())
            original={k:z.read(k) for k in z.namelist()}
        dest=base/'new'
        for i,bad in enumerate(['../x','collection.media/../x','collection.media/C:ads','collection.media/CON.txt','collection.media/test.','collection.media/片段.MP3','/outside','collection.media/a\\b']):
            broken=base/f'bad{i}.zip'
            with ZipFile(broken,"w") as z:
                for k,v in original.items(): z.writestr(k,v)
                z.writestr(bad,b"")
            fail(lambda:st.restore_copy(broken,dest,profile))
            assert not dest.exists()
        broken=base/'broken.zip'
        with ZipFile(broken,"w") as z:
            for k,v in original.items():z.writestr(k,v if k!=st.DB else v[:-1]+bytes([v[-1]^1]))
        fail(lambda:st.restore_copy(broken,dest,profile))
        assert not dest.exists()
        import hashlib, json
        # JSON decoders normally accept the last duplicate, hiding ambiguity.
        for payload in (b'{"format":"other",'+original[st.INDEX][1:],
                        original[st.INDEX].replace(b'"size":',b'"size":false,"size":',1)):
            with ZipFile(broken,"w") as z:
                for k,v in original.items():
                    z.writestr(k,payload if k==st.INDEX else v)
            fail(lambda:st.inspect_archive(broken))
            fail(lambda:st.restore_copy(broken,dest,profile))
            assert not dest.exists() and not list(base.glob('.aed-*'))
        damaged=original[st.DB][:16]+bytes(4096)
        meta=json.loads(original[st.INDEX])
        meta['files'][st.DB]={'sha256':hashlib.sha256(damaged).hexdigest(),'size':len(damaged)}
        with ZipFile(broken,"w") as z:
            for k,v in {**original,st.DB:damaged,st.INDEX:json.dumps(meta)}.items():
                z.writestr(k,v)
        fail(lambda:st.inspect_archive(broken))
        fail(lambda:st.restore_copy(broken,dest,profile))
        assert not dest.exists()
        print('PASS changes during backup and corrupt database with matching hash')
        broken.write_bytes(archive.read_bytes()[:-90])
        fail(lambda:st.inspect_archive(broken))
        fail(lambda:st.restore_copy(archive,profile/'folder',profile))
        fail(lambda:st.restore_copy(archive,dest,profile,cancel))
        assert not dest.exists()
        assert st.restore_copy(archive,dest,profile)==info
        fail(lambda:st.restore_copy(archive,dest,profile))
        assert (dest/st.MEDIA/'片段.mp3').read_bytes()==(media/'片段.mp3').read_bytes()
        assert not list(base.glob('.aed-*'))
        print('PASS tamper, traversal, conflict, cancellation, truncation and free space')
    finally:
        col.close()
    restored=Collection(str(dest/st.DB))
    try:
        assert restored.get_card(cid).due==due
        assert restored.get_card(cid).note()["Front"]=="resilient"
        assert restored.get_card(cid).note()["Back"]=="有韧性的"
        print("PASS reopen restored copy, notes and schedule")
    finally:
        restored.close()
