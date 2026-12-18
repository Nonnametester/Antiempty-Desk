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


from sequoia_spelling import deck_registry as dr, languages as lang, enricher as e, tts_player as t
from types import SimpleNamespace
i18n.set_lang("zh_CN");i18n.set_study_lang("zh_CN")

from aqt.qt import QTimer, QFont, QFontDatabase, QComboBox
from aqt.taskman import TaskManager
import weakref
for ff in ("msyh.ttc","msyhbd.ttc","segoeui.ttf","arial.ttf"):
    QFontDatabase.addApplicationFont("C:/Windows/Fonts/"+ff)
app.setFont(QFont("Microsoft YaHei UI",10))
with tempfile.TemporaryDirectory() as td:
    col=Collection(td+"/test.anki2")
    try:
        host=QMainWindow()
        host.col=col
        host.weakref=weakref.ref(host)
        host.taskman=TaskManager(host)
        media=Path(col.media.dir())
        data=b"ID3"+b"0"*1024
        (media/"词音.mp3").write_bytes(data)
        (media/"例句.mp3").write_bytes(data)
        (media/"坏.mp3").write_bytes(b"<html>"+b"0"*512)
        (media/"空.mp3").write_bytes(b"")
        did=col.decks.id("Español")
        model=col.models.new("Vocabulario")
        for key in ("Palabra","Traducción","IPA","Audio Ejemplo","Audio_ES"):
            col.models.add_field(model,col.models.new_field(key))
        template=col.models.new_template("Word")
        template.update(qfmt="{{Palabra}}{{Audio Ejemplo}}",afmt="{{Traducción}}")
        col.models.add_template(model,template)
        col.models.add(model)
        notes=[]
        for word, audio in zip(("mañana","casa","sol","luna"),("","[sound:坏.mp3]","词音.mp3","[sound:空.mp3][sound:词音.mp3]")):
            n=col.new_note(model)
            n["Palabra"]=word
            n["Traducción"]="原文"
            n["IPA"]="/test/"
            n["Audio Ejemplo"]="[sound:例句.mp3]"
            n["Audio_ES"]=audio
            col.add_note(n,did)
            notes.append(n)
        def scan():
            snap=e._build_scan_snapshot(col,[n.id for n in notes],str(media))
            report={}
            plans,stats=e._evaluate_scan_snapshot(snap,report=report)
            return report,plans
        report,plans=scan()
        print(report,flush=True)
        assert {k:len(v) for k,v in report.items()}==dict(missing=1,invalid=1,template=2)
        card=notes[0].cards()[0]
        assert sq._resolve_card_playable_audio(card,col,dr.extract_note_fields(notes[0]))==(False,"")
        tags=list(card.question_av_tags())
        assert tags
        sq._context_audio_guard(card,tags)
        assert not tags
        snap=e._build_scan_snapshot(col,[n.id for n in notes],str(media))
        snap["note_rows"]*=100
        assert not e._evaluate_scan_snapshot(snap,cancelled=lambda:True)[0]
        progress=[]
        e._evaluate_scan_snapshot(snap,progress=lambda idx,total:progress.append(idx))
        assert progress==[0,250]
        for audio in (True,False):
            assert sq.proficiency.practice_mode("mañana",card,"es",audio,cfg={"_introduce":True})=="shadow"
        r=sq.PracticeRound()
        r.rate(did,"shadow",3,True,"pass",card.id)
        assert not r.spelled and r.rated==1
        other=col.decks.id("Deutsch")
        note=col.new_note(col.models.by_name("Basic"))
        note["Front"]="Haus"
        note["Back"]="房子"
        col.add_note(note,other)
        col.decks.select(did)
        host.state="overview"
        with patch.object(sq,"mw",host), patch.object(sq,"_start_deck_review") as start:
            sq.on_js_message((False,None),f"sequoia:continue_daily:{did}:{other}",None)
            start.assert_called_once_with(other)
            fp.end_regular_session()
        assert fp.next_regular(col,did,{})==(other,"Deutsch",1)
        assert fp.next_regular(col,col.decks.id("Deutsch::Español"),{}) is None
        assert e.detect_note_language(col,notes[1],other,"Deutsch::Español",pre_deck_lang="de")=="es"
        assert lang.detect_hint_language("Wort")=="de"
        bilingual=dict(type=0,flds=[dict(name=k,ord=i) for i,k in enumerate(("Palabra","Audio_EN","Audio_ES"))])
        assert dr.classify_model(bilingual)["fields"]["audio"]=="Audio_ES"
        assert e.deck_health.conflict("Deutsch",{"target_field":"Palabra"},"de")
        assert e.deck_health.conflict("Español",{"target_field":"Wort"},"es")
        assert "le=es" in t.build_tts_urls("casa","es")[0] and "baidu.com" in t.build_tts_urls("casa","es")[1]
        assert e._safe_media_stem("sol","es") != e._safe_media_stem("sol","fr")
        note["Front"]="مرحبا"
        assert e.detect_note_language(None,note,pre_deck_lang="en")=="ar"
        from aqt.qt import QLineEdit
        def filter_rows():
            win=app.activeModalWidget()
            search=win.findChild(QLineEdit)
            search.setText("MAÑANA")
            win.accept()
        QTimer.singleShot(40,filter_rows)
        assert e.deck_health.details(None, {"missing":[(i,"sol","es") for i in range(201)]+[(300,"mañana","es")]})=={300}
        print("PASS filtered repair scope")
        before=col.db.all("select id,did,queue,due,reps,ivl from cards order by id")
        for night in (False, True):
            for code in i18n.ALL_LANG_CODES:
                i18n.set_lang(code)
                with patch.object(theme,"is_night_mode",return_value=night):
                    settings,_,checks=sq._build_settings_dialog()
                    settings.show()
                    ui=settings._sq_settings
                    checks["smart_single_group"].setChecked(True)
                    assert not checks["smart_explore"].isEnabled()
                    checks["smart_single_group"].setChecked(False)
                    assert checks["smart_explore"].isEnabled()
                    ui["tabs"].setCurrentIndex(3)
                    app.processEvents()
                    seen=[]
                    def inspect():
                        win=app.activeModalWidget()
                        seen.extend(lbl.text() for lbl in win.findChildren(QLabel))
                        if code=="zh_CN" and os.getenv("AED_TEST_SHOTS"):
                            win.grab().save(os.path.join(os.environ["AED_TEST_SHOTS"],f"thanks{night}.png"))
                        win.accept()
                    assert ui["contributors"].isVisible()
                    QTimer.singleShot(50,inspect)
                    ui["contributors"].click()
                    assert "TeCyad" in seen and any("120" in text for text in seen)
                    assert "show_home_heatmap" in checks
                    if code=="zh_CN" and not night and os.getenv("AED_TEST_SHOTS"):
                        for idx in (3,0,2):
                            ui["tabs"].setCurrentIndex(idx)
                            app.processEvents()
                            settings.grab().save(os.path.join(os.environ["AED_TEST_SHOTS"],f"settings{idx}.png"))
                    if code=="zh_CN":
                        with patch.object(sq,"_CONTRIBUTORS",sq._CONTRIBUTORS+tuple(
                                (f"Test {i}",None,"health_title",False) for i in range(18))):
                            many=sq._contributors_dialog(settings)
                            many.show()
                            app.processEvents()
                            area=many.findChild(QScrollArea)
                            assert area and area.verticalScrollBar().maximum()>0
                            area.verticalScrollBar().setValue(area.verticalScrollBar().maximum())
                            app.processEvents()
                            assert any(x.text()=="Test 17" and x.visibleRegion().isEmpty()==False for x in many.findChildren(QLabel))
                            many.close()
                    settings.reject()
                    settings.deleteLater()
                    dlg=e.build_manual_enrich_dialog(None,host,did)
                    dlg.show()
                    app.processEvents()
                    assert dlg._sq_refs["health"].isVisible(),code
                    def capture():
                        win=app.activeModalWidget()
                        if code in ("zh_CN","ar_SA"):
                            win.grab().save(str(Path(td)/f"health-{code}.png") if not os.getenv("AED_TEST_SHOTS") else os.path.join(os.environ["AED_TEST_SHOTS"],f"health-{code}.png"))
                        win.reject()
                    QTimer.singleShot(60,capture)
                    dlg._sq_refs["health"].click()
                    dlg.close()
        i18n.set_lang("zh_CN")
        dlg=e.build_manual_enrich_dialog(None,host,did)
        dlg.show()
        app.processEvents()
        dlg.grab().save(os.path.join(os.environ.get("AED_TEST_SHOTS",td),"summary.png"))
        dlg._sq_refs["cb_audio"].setChecked(False)
        def repair():
            win=app.activeModalWidget()
            combo=win.findChild(QComboBox)
            combo.setCurrentIndex(combo.findData("missing"))
            win.accept()
        with patch.object(e,"_http_get_audio",return_value=(b"","")),patch.object(e,"_preview_manual") as declined:
            QTimer.singleShot(40,repair)
            dlg._sq_refs["health"].click()
            for _ in range(250):
                app.processEvents()
                if dlg._sq_refs["start_btn"].isVisible():break
                time.sleep(.01)
            assert not declined.called and not col.get_note(notes[0].id)["Audio_ES"]
            assert i18n.tr("audio_incomplete",n=1) in dlg._sq_refs["prog_lbl"].text()
        with patch.object(e,"_http_get_audio",return_value=(data,".mp3")),patch.object(e,"_preview_manual",return_value=True) as preview:
            QTimer.singleShot(40,repair)
            dlg._sq_refs["health"].click()
            for _ in range(250):
                app.processEvents()
                if preview.called:break
                time.sleep(.01)
            assert preview.called,dlg._sq_refs["prog_lbl"].text()
            app.processEvents()
            assert dlg._sq_refs["start_btn"].text()==i18n.tr("fill_done")
            if os.getenv("AED_TEST_SHOTS"):
                dlg.grab().save(os.path.join(os.environ["AED_TEST_SHOTS"],"result.png"))
        dlg.close()
        reread=col.get_note(notes[0].id)
        assert reread["IPA"]=="/test/" and reread["Traducción"]=="原文" and reread["Audio_ES"].startswith("[sound:")
        assert "missing" not in scan()[0]
        assert before==col.db.all("select id,did,queue,due,reps,ivl from cards order by id")
        col.undo()
        assert not col.get_note(notes[0].id)["Audio_ES"]
        batch=dict(mw_ref=host, collection=col, media_dir=str(media), is_import=True, items=plans[:1])
        with patch.object(e,"download_best_audio",return_value=("[sound:词音.mp3]","existing")), \
             patch.object(theme,"show_toast"), patch.object(host.taskman,"run_on_main",side_effect=lambda fn:fn()):
            e._process_batch(dict(batch,collection=object()))
            assert not col.get_note(notes[0].id)["Audio_ES"]
            e._process_batch(batch)
            assert col.get_note(notes[0].id)["Audio_ES"]=="[sound:词音.mp3]"
            col.undo()
        assert not col.db.scalar("select count(*) from revlog")
        from aqt.qt import QTableWidget
        n=col.new_note(model)
        n["Palabra"]="gracias"
        col.add_note(n,did)
        plan=dict(nid=n.id,word="gracias",lang="es",fmap={"meaning":"Traducción","phonetic":"IPA"},
                  gaps={"meaning","phonetic"},_source=(n.mid,"\x1f".join(n.fields)))
        ns,rows,originals=e._stage_manual(col,[plan],[(plan,dict(meaning_cn="谢谢",phonetic_us="ɡɾasjas"),"")],{})
        def select_one():
            win=app.activeModalWidget()
            table=win.findChild(QTableWidget)
            table.item(1,0).setCheckState(Qt.CheckState.Unchecked)
            win.accept()
        QTimer.singleShot(50,select_one)
        assert e._preview_manual(None,rows)
        ns,saved=e._selected_changes(ns,rows,originals,{})
        e._commit_manual(col,ns,originals)
        assert saved=={n.id} and col.get_note(n.id)["Traducción"]=="谢谢" and not col.get_note(n.id)["IPA"]
        col.undo()
        assert not col.get_note(n.id)["Traducción"]
        print("PASS selective review and undo")
        print("PASS health x 20, category repair, rescan, undo, queue isolation, first exposure and continuation")
    finally:
        col.close()
