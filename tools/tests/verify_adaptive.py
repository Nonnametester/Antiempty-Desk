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


from types import SimpleNamespace
p=sq.proficiency
def choose(r,s,l,audio=True):
    return p.choose_practice_mode(dict(reading=r, spelling=s, listening=l, obs_s=1),audio)
assert choose(25,60,60)=="off"
assert choose(80,60,20)=="listen"
assert choose(80,60,20,False)=="shadow"
assert choose(80,20,60)=="shadow"
assert choose(80,45,60)=="syllable"
assert choose(80,65,70)=="blind"
assert p.choose_practice_mode({},False)=="shadow"
assert p.choose_practice_mode({},True)=="syllable"
print("PASS adaptive choices")
with tempfile.TemporaryDirectory() as td:
    col=Collection(td+'/practice.anki2')
    try:
        home=int(col.decks.id("English"))
        child=int(col.decks.id("English::First"))
        other=int(col.decks.id("French"))
        def add(did,w):
            n=col.new_note(col.models.by_name("Basic"))
            n["Front"]=w
            n["Back"]="测试"
            col.add_note(n,did)
            return int(n.cards()[0].id)
        apple=add(child,'apple')
        add(home,'tree')
        add(home,'empty')
        add(home,'known')
        blocked=add(home,'blocked')
        col.sched.suspend_cards([blocked])
        add(other,'bonjour')
        due=col.get_card(apple).due
        record={"obs_s":1,"s":12}
        profile=dict(words=dict(apple=record,known={"obs_s":1,"s":88},blocked=record,bonjour=record))
        with patch.object(p,'load_proficiency',return_value=profile):
            assert p.weak_practice_cards(col,[apple],5)==[apple]
            selected=[]
            dlg=fp.build_free_practice_dialog(None,col,sq.get_cfg,lambda m: selected.append(m),selected.append,lambda:None,initial_deck_id=home,initial_tab=1)
            c=dlg._sq_fp_controls
            for k,v in [('mode_combo','smart'),('scope_combo','weak')]:
                box=c[k]
                box.setCurrentIndex(box.findData(v))
                assert box.currentData()==v
            assert not c['reschedule'].isEnabled() and not c['reschedule'].isChecked()
            c['start_random'].click()
            assert len(selected)==1, selected
            did=selected[0]
            assert not col.decks.get(did)['resched']
            assert col.decks.card_count(did,include_subdecks=False)==1
            card=col.get_card(apple)
            assert fp.is_smart_card(card)
            sq.mw=SimpleNamespace(col=col,reviewer=SimpleNamespace(card=card))
            html=sq.on_card_will_show('front',card,'reviewQuestion')
            assert sq._review_modes[apple]=='shadow',html[:100]
            assert sq.get_cfg()['mode']=='syllable'
            sq.on_card_will_show('back',card,'reviewAnswer')
            with patch.object(p,'record_study_event') as event, patch.object(sq,'_record_local_history_for_card') as hist, patch.object(sq,'_record_mode_progress'):
                for _ in range(2):
                    sq.on_js_message((False,None),'sequoia:result:corrected',sq.mw.reviewer)
                sq.on_reviewer_did_answer_card(sq.mw.reviewer,card,3)
                assert event.call_count==hist.call_count==1
                assert event.call_args.kwargs['mode']=='shadow'
            sq.mw=None
            assert fp.start_random_practice(col,'English','weak',20)==(0,0)
            assert col.get_card(apple).did==did
            fp.cleanup_free_decks(col)
            assert col.get_card(apple).due==due
            assert fp.start_random_practice(col,'English','weak',20,True)[1]==1
            assert not fp.is_smart_card(col.get_card(apple))
            assert not col.decks.get(col.get_card(apple).did)['resched']
            print('PASS weak scope, subdecks, suspension, smart session, history, due and rebuild')
    finally:
        col.close()

from aqt.qt import QComboBox
from aqt.forms import browser as browser_form
assert "searchEdit" in browser_form.Ui_Dialog.setupUi.__code__.co_names
box=QComboBox()
box.setEditable(True)
box.setEditText("deck:English")
fake=SimpleNamespace(form=SimpleNamespace(searchEdit=box))
sq.mw=SimpleNamespace(col=object())
with patch.object(sq.dialogs, "open", return_value=fake):
    sq._focus_vocabulary_search()
    app.processEvents()
    assert box.lineEdit().selectedText()=="deck:English"
    box.lineEdit().insert("apple")
    assert box.currentText()=="apple"
sq.mw=None
print("PASS vocabulary search selection and replacement")
