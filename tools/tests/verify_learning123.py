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


from sequoia_spelling import proficiency as p, web_assets as web, enricher as enr
from types import SimpleNamespace
from aqt.qt import QTimer, QFont, QFontDatabase
for ff in ('msyh.ttc','msyhbd.ttc','segoeui.ttf','segoeuib.ttf'):
    QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+ff)
app.setFont(QFont("Microsoft YaHei UI",10))
for night in (False,True):
    with patch.object(theme,"is_night_mode",return_value=night):
        wiz=sq._build_onboarding_wizard(reopen_mode=True)
        ui=wiz._sq_onboarding
        wiz.show()
        for code in i18n.ALL_LANG_CODES:
            ui['retranslate'](code)
            ui['go_step'](3)
            for _ in range(4):app.processEvents()
            assert ui["mode_combo"].findData("context")>=0
            assert ui["mode_combo"].currentData()=="smart",ui["mode_combo"].currentData()
            for idx in range(1,5):
                for suffix in ("t","d"):
                    text=i18n.tr(f'onb_feat{idx}_{suffix}',lang=code)
                    lbl=next(x for x in wiz.findChildren(QLabel) if x.isVisible() and x.text()==text)
                    assert lbl.height()+2>=lbl.heightForWidth(lbl.width()),(code,idx,text,lbl.height(),lbl.heightForWidth(lbl.width()))
            assert ui["finish_btn"].isVisible()
            if code=="zh_CN" and not night:wiz.grab().save(str(root/"overview123.png"))
        wiz.close()
        wiz.deleteLater()
        app.processEvents()
print("PASS 10 languages x light/dark onboarding layout and smart selection")
i18n.set_lang("zh_CN")
assert not web.context_prompt("He studied English.", "study")
assert not web.context_prompt("He walks slowly.", "walk")
assert not web.context_prompt("xxx", "xxx")
assert "strategy" not in web.context_prompt("Our Strategy is a strategy.","strategy")
with tempfile.TemporaryDirectory() as td:
    col=Collection(td+"/test.anki2")
    try:
        deck=col.decks.id("English")
        col.decks.select(deck)
        n=col.new_note(col.models.by_name("Basic"))
        n["Front"]="strategy"
        col.add_note(n,deck)
        card=n.cards()[0]
        nid=n.id
        pl=dict(nid=nid,word="strategy",fmap={"meaning":"Back"},gaps=["meaning"],_source=(n.mid,"\x1f".join(n.fields)))
        items=[(pl,{"meaning_cn":"策略"},"")]
        from aqt.taskman import TaskManager
        import weakref
        host=QMainWindow()
        host.col=col
        host.weakref=weakref.ref(host)
        host.taskman=TaskManager(host)
        pl["lang"]="en"
        with patch.object(enr,"lookup_rich_entry",return_value={"meaning_cn":"策略"}),patch.object(enr,"_preview_manual",return_value=True) as accept,patch.object(enr,"_evaluate_scan_snapshot",return_value=([pl],dict(total_notes=1,need_enrich=1,missing_audio=0,missing_meaning=1,missing_example=0,need_localize=0))):
            manual=enr.build_manual_enrich_dialog(None,host,deck)
            manual.show()
            app.processEvents()
            btn=manual._sq_refs["start_btn"]
            assert btn.isEnabled()
            import threading
            stalled=threading.Event()
            with patch.object(enr,"_MANUAL_STALL_SECONDS",.05), patch.object(enr,"lookup_rich_entry",side_effect=lambda *a,**k:stalled.wait(2) or {}):
                btn.click()
                for _ in range(120):
                    app.processEvents()
                    if btn.isVisible():break
                    time.sleep(.01)
                assert btn.isEnabled() and btn.text()==i18n.tr("fill_retry")
                assert manual._sq_refs["prog_lbl"].text()==i18n.tr("enr_timeout")
                stalled.set()
            assert not col.get_note(nid)["Back"]
            btn.click()
            for _ in range(200):
                app.processEvents()
                if btn.isVisible():break
                time.sleep(.01)
            assert accept.called and col.get_note(nid)["Back"]=="策略",manual._sq_refs["prog_lbl"].text()
            assert "1" in manual._sq_refs["prog_lbl"].text()
            assert btn.text()!=i18n.tr("enr_btn_start")
            manual.close()
            col.undo()
            assert not col.get_note(nid)["Back"]
        print("PASS background lookup, preview, batch save and undo")
        notes,lines,orig=enr._stage_manual(col,[pl],items,{})
        assert lines and not col.get_note(nid)["Back"]
        QTimer.singleShot(30,lambda:app.activeModalWidget().reject())
        assert not enr._preview_manual(None,lines)
        assert not col.get_note(nid)["Back"]
        enr._commit_manual(col,notes,orig)
        assert col.get_note(nid)["Back"]=="策略"
        col.undo()
        assert not col.get_note(nid)["Back"]
        changed=col.get_note(nid)
        changed["Back"]="手写释义"
        col.update_note(changed)
        for fn in (lambda:enr._commit_manual(col,notes,orig),lambda:enr._stage_manual(col,[pl],items,{})):
            try:fn()
            except ValueError:pass
            else:raise AssertionError("stale scan accepted")
        assert col.get_note(nid)["Back"]=="手写释义"
        print("PASS preview, cancel, commit, undo and stale source protection")
        cfg=dict(sq.get_cfg(),mode="context",smart_enabled=False,auto_tag_mistakes=False)
        reviewer=SimpleNamespace(card=card,state="question")
        sq.mw=SimpleNamespace(col=col,reviewer=reviewer,state="review")
        sq._round.reset()
        with patch.object(sq,"get_cfg",return_value=cfg),patch.object(p,"_active_proficiency_path",return_value=td+"/p.json"),patch.object(sq,"_save_stats"),patch.object(sq,"_record_local_history_for_card"):
            sq.on_card_will_show("demo",card,"reviewQuestion")
            assert sq._review_modes[card.id]=="syllable"
            fields=sq.deck_registry.extract_note_fields(card.note())
            fields["example_en"]="Our strategy is simple."
            with patch.object(sq.deck_registry,"extract_note_fields",return_value=fields):
                sounds=["sample.mp3"]
                sq._context_audio_guard(card,sounds)
                assert sounds==[]
                markup=sq.on_card_will_show("demo",card,"reviewQuestion")
                assert sounds==["sample.mp3"]
                assert sq._review_modes[card.id]=="context" and 'class="sq-blank"' in markup
                token=sq._live_question[0]
                def fire(action):
                    sq.on_js_message((False,None),f"sequoia:question:{token}:"+action,None)
                fire("mark_mistake:drop:strtegy")
                fire("result:corrected")
                sq.on_card_will_show("demo",card,"reviewAnswer")
                sq.on_reviewer_did_answer_card(reviewer,card,3)
                assert sq._round.errors=={"drop":1},sq._round.errors
                assert "漏拼" in sq._round.summary(deck,i18n.tr),sq._round.summary(deck,i18n.tr)
                assert not sq._round.summary(deck+1,i18n.tr)
                assert p.practice_mode("strategy",card,"en",True,cfg=cfg)=="syllable"
                p.record_study_event("strategy","context",card=card,outcome="pass")
                decisions={p.practice_mode("strategy",card,"en",True,cfg=dict(cfg,mode=m,_context_available=True)) for m in sq._ALL_MODES}
                assert len(decisions)==1,decisions
                p.record_study_event("strategy","context",card=card,outcome="corrected",error_kind="confuse")
                assert p.practice_mode("strategy",card,"en",True,cfg=dict(cfg,_context_available=True))=="context"
        sq.mw.state="overview"
        before=(card.due,card.ivl)
        assert list(sq._round.difficult)==[card.id]
        with patch.object(sq,"_start_configured_extra") as start:
            sq.on_js_message((False,None),"sequoia:retry_round",None)
            assert start.called and fp.pending_count(col)==1
            assert set(col.find_cards("deck:filtered"))=={card.id}
            with patch.object(sq,"_toast") as toast:
                sq.on_js_message((False,None),"sequoia:retry_round",None)
                assert toast.called and start.call_count==1
        assert fp.cleanup_free_decks(col)==1
        card=col.get_card(card.id)
        assert (card.due,card.ivl)==before
        for _ in range(6):
            sq._round.rate(deck,"listen",1,False,None,card.id)
        assert sq._round.lighter() and len(sq._round.difficult)==1
        sq._round.rate(deck,"context",3,True,"pass",card.id)
        assert card.id in sq._round.recovered and not sq._round.difficult
        sq._round.reset()
        assert not sq._round.summary(deck,i18n.tr) and not sq._round.lighter()
        print("PASS round retry, queue protection, schedule, lighter workload, dedup and recovery")
        print("PASS context fallback, actual decision, tracking and summary")
    finally:
        sq.mw=None
        col.close()
