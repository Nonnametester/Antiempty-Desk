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
            assert 'aria-description=' in html and i18n.tr('mode_shadow_short') in html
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

# Same spelling, separate card observations. Keep one per deck, using the strongest evidence.
with tempfile.TemporaryDirectory() as td:
    col=Collection(td+'/siblings.anki2')
    try:
        did=col.decks.id("English")
        def add_sibling():
            n=col.new_note(col.models.by_name("Basic"))
            n["Front"]="river"
            n["Back"]="stream"
            col.add_note(n,did)
            return n.cards()[0].id
        first,second=sorted((add_sibling(),add_sibling()))
        local={"owner":str(first),"s":34,"obs_s":2,"err_s":1,
               "cards":{str(second):{"s":20,"obs_s":8,"err_s":5}}}
        with patch.object(p,"load_proficiency",return_value={"words":{"river":{"decks":{str(did):local}}}}):
            for ids in ([first,second],[second,first],[first]*500+[second],[second]*500+[first]):
                assert p.weak_practice_cards(col,ids,5)==[second], "weaker sibling lost"
            assert p.weak_practice_cards(col,[first],5)==[first]
            local["cards"][str(second)].update(s=34,err_s=1)
            assert p.weak_practice_cards(col,[second]*500+[first],5)==[first]
            local["cards"][str(second)].update(s=10,obs_s=0)
            assert p.weak_practice_cards(col,[first,second],5)==[first]
        print("PASS duplicate weakness rank, order, tie, batch, scope and missing evidence")
    finally:
        col.close()
from sequoia_spelling import app_theme as theme, i18n
smart_card=SimpleNamespace(id=72,did=1,type=2,reps=4)
with patch.object(p,"load_proficiency",return_value={"words":{}}) as reads:
    for problem,context,audio,expected in [
        ("listen",False,True,("listen","why_listen")),
        ("swap",False,False,("shadow","why_spell")),
        ("confuse",True,True,("context","why_confuse")),
        ("confuse",False,True,("syllable","why_confuse"))]:
        reads.return_value["words"]["river"]={"last_error":problem}
        reads.reset_mock()
        assert p.practice_decision("river",smart_card,"en",audio,cfg={"_context_available":context})==expected
        assert reads.call_count==1
    assert p.practice_decision("river",smart_card,"en",False,cfg={"_lighter":True})==("shadow","why_light")
    assert p.practice_decision("river",SimpleNamespace(type=0,reps=0),"en",False,cfg={"_introduce":True})==("shadow","why_sparse")
original_tr=i18n.tr
for code in i18n.ALL_LANG_CODES:
    with patch.object(i18n,"tr",wraps=lambda key,lang=code,**kw: original_tr(key,lang,**kw)):
        for reason in "why_delayed_help why_delayed_challenge why_sparse why_new why_light why_listen why_confuse why_spell why_recall why_context why_plan why_mixed why_support why_fallback".split():
            translated=i18n.tr(reason)
            assert translated and translated!=reason
            markup=theme.render_mode_controls("listen",review=True,smart=True,reason=reason)
            assert "aria-description=" in markup and "smart_here" in markup
            assert theme.html.escape(translated) in markup
        assert "aria-description=" not in theme.render_mode_controls("listen",review=True,smart=False)
print("PASS smart explanations, single read, manual controls and ten locales")


from sequoia_spelling import overview_dialog as overview
from aqt.qt import QLabel, QComboBox
def sample_window(n, correct):
    return {"token"+str(i):i<correct for i in range(n)}

def evidence_data(n, correct, delayed, passes):
    return {"words":{}, "attempts":{"en":{"short":sample_window(n,correct)}},
            "delayed":{"en":{"short":sample_window(delayed,passes)}}}

assert p._first_decision(evidence_data(11,11,8,8),"en","cat",True,{})==("shadow","why_sparse")
assert p._first_decision(evidence_data(20,19,7,0),"en","cat",True,{})==("blind","why_new")
assert p._first_decision(evidence_data(20,19,8,0),"en","cat",True,{})==("syllable","why_delayed_help")
assert p._first_decision(evidence_data(20,17,64,64),"en","cat",True,{})==("blind","why_delayed_challenge")
assert p._first_decision(evidence_data(20,17,64,64),"en","cat",True,{"smart_focus":True})==("syllable","why_new")
assert overview._recall_card(None,{}) is None
sample=evidence_data(20,19,8,0)
sample["delayed"]["de"]={"medium":sample_window(9,7)}
with patch.object(p,"load_proficiency",return_value=sample),patch.object(p,"_collect_studied_words_fsrs",return_value=({},0)):
    report=p.compute_learner_profile(None,cfg={"plan_target_lang":"en"})
assert "token" not in repr(report["recent_spelling"])
panel=overview._recall_card(None,report)
picker=panel.findChild(QComboBox)
def panel_values():
    return [label.text() for label in panel.findChildren(QLabel)]
assert picker.currentData()=="en" and "19 / 20" in panel_values() and "0 / 8" in panel_values()
picker.setCurrentIndex(picker.findData("de"))
assert "7 / 9" in panel_values() and "19 / 20" not in panel_values() and panel_values().count("—")==5
panel.deleteLater()
print("PASS recall report, scoped counts, missing vs zero and causal first-task reasons")


def check_vocab_maturity_refresh():
    with tempfile.TemporaryDirectory() as td:
        col = Collection(td + "/chart.anki2")
        try:
            dlg = sq._build_overview_stats_dialog(col_override=col, initial_tab=3)
            controls = dlg._sq_overview
            tabs = controls["tabs"]
            def add_card(on_saved_cb, cfg):
                note = col.new_note(col.models.current())
                note.fields = ["compass", "direction"]
                col.add_note(note, col.decks.id("English"))
                on_saved_cb()
            with patch.object(quick_add, "open_quick_add_dialog", add_card), patch.object(
                overview.heatmap, "card_maturity_counts", wraps=overview.heatmap.card_maturity_counts
            ) as counts:
                controls["vocab_add_btn"].click()
                assert counts.call_count == 0
                tabs.setCurrentIndex(1)
                assert counts.call_count == 1
                labels = [w.text() for w in tabs.widget(1).findChildren(QLabel)]
                assert "1 (100%)" in labels and i18n.tr("ov_stage_sub", tot=1) in labels
                tabs.setCurrentIndex(3)
                tabs.setCurrentIndex(1)
                assert counts.call_count == 1
            dlg.close()
            dlg.deleteLater()
        finally:
            col.close()
check_vocab_maturity_refresh()
print("PASS quick add updates maturity once on demand")
