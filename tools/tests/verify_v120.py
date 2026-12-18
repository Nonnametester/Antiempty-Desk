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

def flush():
    app.processEvents()
    app.sendPostedEvents(None,QEvent.Type.DeferredDelete)
    app.processEvents()

win=QMainWindow()
sq.mw=win
win.show()
for i in range(1,11):
    sq._open_settings_dialog()
    flush()
    d=sq._settings_dlg
    if i%3==0:
        d.reject()
    elif i%3==1:
        d.hide()
        d.accept()
    else:
        d.close()
    flush()
    assert sq._settings_dlg is None
    assert not [w for w in win.findChildren(QDialog) if hasattr(w,'_sq_settings')]
    if i in (1,5,10):
        times=[]
        for k in range(6):
            t=time.perf_counter()
            app.setStyleSheet("QWidget {color: "+('#eceef1' if k%2 else '#0f172a')+";}")
            times.append(1000*(time.perf_counter()-t))
            flush()
        print(i,len(app.allWidgets()),'widgets, QSS median ms',round(statistics.median(times[2:]),2))
app.setStyleSheet("")
sq.mw=None
with tempfile.TemporaryDirectory() as td:
    col=Collection(td+'/test.anki2')
    try:
        home=int(col.decks.id("Core"))
        child=int(col.decks.id("Core::Unit"))
        def add(did,word):
            n=col.new_note(col.models.by_name("Basic"))
            n["Front"]=word
            n["Back"]="test"
            col.add_note(n,did)
            return int(n.card_ids()[0])
        ids=[add(child,'word'+str(i)) for i in range(23)]
        assert [x['total'] for x in fp.get_deck_groups(col,home)]==[20,3]
        tmp,num=fp.start_group_practice(col,ids[:3]+ids[:1])
        assert num==3 and fp.get_deck_progress(col,home)==(0,23,23)
        assert fp.get_all_decks_progress(col)[home]==(0,23,0)
        assert not fp.cleanup_empty_temp_decks(col)
        assert fp.start_random_practice(col,'Core',scope='studied')==(0,0)
        assert col.decks.card_count(tmp,include_subdecks=False)==3
        assert fp.cleanup_free_decks(col)==1
        tmp,num=fp.start_random_practice(col,'Core',count=4)
        assert num==4
        assert fp.cleanup_free_decks(col)==1
        regular=int(col.decks.id(fp.FREE_DECK_NAME))
        keep=add(regular,"do not lose")
        assert fp.start_group_practice(col,ids[:2])==(0,0)
        assert not fp.cleanup_free_decks(col)
        assert not fp.cleanup_empty_temp_decks(col)
        assert col.get_card(keep).did==regular
        assert regular in fp.get_all_decks_progress(col)
        print("PASS filtered deck, empty query, subdecks, same-name user data")
    finally:
        col.close()
with tempfile.TemporaryDirectory() as td:
    a=Path(td)
    (a/'a.py').write_bytes(b'old')
    (a/'custom_copy.json').write_bytes(b'keep')
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w') as z:
        z.writestr('sq/a.py','new')
        z.writestr('sq/b.py','second')
        z.writestr('sq/custom_copy.json','{}')
        z.writestr('sq/manifest.json','{"version":"1.2.0"}')
    original=os.replace
    def fail(src,dst):
        if Path(dst).name=='b.py': raise OSError("locked")
        original(src,dst)
    with patch.object(os,'replace',fail):
        assert not updater.apply_update_zip(buf.getvalue(),addon_dir=td)[0]
    assert (a/'a.py').read_bytes()==b'old' and not (a/'manifest.json').exists()
    assert updater.apply_update_zip(buf.getvalue(),addon_dir=td)[0]
    assert (a/'custom_copy.json').read_bytes()==b'keep'
    assert not updater.apply_update_zip(buf.getvalue(),'bad',td)[0]
    print('PASS OTA staging, rollback and override protection')

with tempfile.TemporaryDirectory() as td:
    col=Collection(td+'/bulk.anki2')
    try:
        did=col.decks.id("我的生词本")
        model=col.models.by_name("Basic")
        from anki.collection import AddNoteRequest
        reqs=[]
        for i in range(605):
            n=col.new_note(model); n["Front"]="unique"+str(i); n["Back"]="释义"+str(i); n.tags=["marked"]
            reqs.append(AddNoteRequest(note=n,deck_id=did))
        col.add_notes(reqs)
        d=sq._build_overview_stats_dialog(parent=None,col_override=col,initial_tab=3)
        d.show()
        c=d._sq_overview
        end=time.monotonic()+8
        while time.monotonic()<end and c['vocab_list'].count()!=605:
            flush()
            time.sleep(.02)
        print('Bulk list:',c['vocab_list'].count())
        assert c['vocab_list'].count()==605
        c['vocab_search'].setText("unique0")
        assert c['vocab_list'].count()==1 and c["vocab_study_btn"].isEnabled()
        c['vocab_search'].setText('nomatch')
        assert not c["vocab_study_btn"].isEnabled()
        d.close();d.deleteLater();flush()
    finally: col.close()
from types import SimpleNamespace
from sequoia_spelling import enricher
import queue
q=queue.Queue()
qa=quick_add.build_quick_add_dialog()
fields=qa._sq_quick_add
with patch.object(quick_add,'mw',SimpleNamespace(taskman=SimpleNamespace(run_on_main=q.put))),patch.object(enricher,'lookup_rich_entry',return_value={'meaning_cn':'first'}):
    fields['word_edit'].setText("one")
    fields['word_edit'].returnPressed.emit()
    fields['word_edit'].setText("two")
    q.get(timeout=5)()
    assert fields['meaning_edit'].text()==''
    print('PASS stale lookup ignored')
qa.close()
