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

from sequoia_spelling import proficiency as prof
with tempfile.TemporaryDirectory() as td:
    assert e._safe_media_stem("a+b") != e._safe_media_stem("a b")
    assert e._safe_media_stem("عَلَم","ar") != e._safe_media_stem("عِلْم","ar")
    assert e._safe_media_stem("mañana","es")=="es_mañana"
    payload=__import__("base64").b64decode(
        b"/+MoxAAcUIq0f08AAArbbtuABe973ve96UpSlKUpe8N+r1ezrgWwBbBViHlzUb+OD4wEAQdg+/KBiU8P8HHZQH9Y"
        b"OHMgD/AhzQD/AjoIAgD4Pg+D4OAgCAIAgD4Pg+D4OAgCAIBgHwfB8HwICAIYPh/R7//B8PlAQBAMXg+H1TADiBRG"
        b"BQKBQMBwH2cpcz6//+MoxBEhayr6+ZpRA////+w1HleReLKqxkQHP9Q8xS4gIGBBOM/xVfAsg6t8EjA17OdCSAyB"
        b"RFYRQXX/4EoAEACC8BSAWECDb//4LIrBfA3DERIiSIRQiv//8hHo9Ih8PjR6PUOO////IR6PTh8TKaahzqb////7"
        b"IcfNTNSRGmkIUpAABJRBE4A/v////f///+MoxA4aiKI6Xd8AAP/OOT70L3SEBoAiYA8ABGASgDZgDQF4YHWDnmHB"
        b"Cz5thZ2CY6EKOmEtATZgBIEAYGaBcGAvgBQgAFTAKAB0aAAV9F2pFjslK7f+lFn/s00f+r6pn0//s/0/fq/0VYlw"
        b"AHh4Pza4AB/v/l87kfMJYNo7IkLEmpbaDenXR+v3q6f6/X///+MoxCYM0H5XHgh8JLf7v//R/3f//zv7/urVBuAH"
        b"8jFi7G3/d9/4fjEssV4ba2zth7E1iLEfFNMwCwDVTCACYwnhCDC4AlN0chUwwgODArBJMC8A8DAFpSAYAAuI/KXi"
        b"dEUr5Qw1h3LLsQ5ez1KH8hzEABGWxAABEkCGWxhAhJBD6xhAhJBD/wQQ5kf+CCHi/+MoxHUxW6JgFV4wAD/wZHiP"
        b"/ER4j/xEeI/8RHjP/ER4j/xEeM/8RHjP/BBDIj9oMjIz9oiMjP2iIxs/aCCGNn7QQQxv+0EIz/9oMDGIAQdUCAYx"
        b"ACDqgQDGIAQDKkIIEIJFRKEoVpdSm5HZT//5EBDA4YSCFtx4ZTNf/+be0IAgdGHilO+03BX//gFyBJg0/+MoxDIp"
        b"wzKYUZqQAIC+odMJgTSZYMlnPwupDphVB6oj4YgnUXEks4ktSv+N4XCLiIQXCOIhBmRxEspVWrV/5ESeLROk8Wid"
        b"J4tE6Txa1atWr/8iJPFonSeLROk8VCdJ4qE6VtWrVq//8qE6VioTpWKhVKxUKpWKhVKxUKpWYqxVikxBTUUzLjEw"
        b"MC4xqqqq/+MoxA4AAANIAcAAAKqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqq"
        b"qqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqq"
        b"qqqqqqqqqqqqqqqqqqqqqqqq"
    )
    response=SimpleNamespace(headers={},read=lambda limit:payload)
    from contextlib import nullcontext
    with patch.object(t,"_is_host_cooling_down",return_value=True), patch.object(
            t.urllib.request,"urlopen",return_value=nullcontext(response)) as get:
        tag,tier=e.download_best_audio("hola",td,"es")
        assert tier=="tts" and get.call_count==1
        assert e.download_best_audio("hola",td,"es")== (tag,"existing")
        assert get.call_count==1
    plan=dict(word="cat",lang="en",existing_ex_en="My own cat.")
    with patch.object(e,"lookup_rich_entry",return_value=dict(example_cn="unrelated",meaning_cn="猫")), patch.object(
            quick_add,"_fetch_gtx_gloss",return_value="我的猫。") as tr:
        for gaps in ({"example_cn","audio"},{"example_cn","meaning"},{"example_cn"}):
            result=e._lookup_plan_text(plan,gaps,"zh_CN")
            assert result["example_cn"]=="我的猫。" and tr.call_args.args[0]=="My own cat."
    path=Path(td)/"profile.json"
    path.write_text('{"cal":{"r_to_l":"bad","s_to_l":1.1},"last_advice":{"key":"safe","ts":1}}')
    with patch.object(prof,"_active_proficiency_path",return_value=str(path)):
        profile=prof.load_proficiency()
        assert profile["cal"]["s_to_l"]==1.1 and profile["last_advice"]["key"]=="safe"
    print("PASS audio keys, retry, original examples and profile recovery")
    with patch.object(prof,"_active_proficiency_path",return_value=str(Path(td)/"quiz.json")):
        host=SimpleNamespace(get_card=lambda cid: SimpleNamespace(did=999,odid=cid))
        def quiz(cid,answer):
            data=prof.record_quiz_batch([dict(item=dict(word="Gift",lang="de",cid=cid),qtype="dictation",outcome=answer)],col=host)
            return data["words"][prof._word_key("Gift","de")]
        record=quiz(11,"wrong")
        assert not prof._local_record(record,22)
        record=quiz(22,"correct")
        assert record["obs_s"]==2 and record["decks"]["11"]["err_s"]==1
        assert record["decks"]["22"]["obs_s"]==1 and "999" not in record["decks"]
        prof._cache_data=None
        assert prof.load_proficiency()["words"][prof._word_key("Gift","de")]==record
        print("PASS quiz source deck, homographs and reload")
        card=SimpleNamespace(did=11)
        prof.record_study_event("Gift","blind","fail",card=card,lang="de",error_kind="drop")
        for context,expected in [(True,"context"),(False,"shadow")]:
            assert prof.practice_mode("Gift",card,"de",False,cfg={"_context_available":context})==expected
    (Path(td)/"us_cat.mp3").write_bytes(payload)
    with patch.object(e,"lookup_rich_entry") as fetch:
        assert not e._lookup_plan_text(plan,{"audio"},"zh_CN",td)
        fetch.assert_not_called()
    from concurrent.futures import ThreadPoolExecutor
    path=Path(td)/"shared.mp3"
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda i:t._store_audio(str(path),payload+bytes([i])),range(16)))
    assert path.read_bytes()[:-1]==payload and not list(Path(td).glob("*.tmp"))
    print("PASS no-audio fallback, cached pronunciation and concurrent writes")
# Round 3. All downloads here are synthetic.
with tempfile.TemporaryDirectory() as td:
    root3 = Path(td)
    with patch.object(prof, "_active_proficiency_path", return_value=str(root3/"sample.json")):
        card3 = SimpleNamespace(did=2)
        for mode3,ts in [("blind",100000),("shadow",186380),("blind",186400)]:
            prof.invalidate_profile_cache()
            with patch.object(prof.time,"time",return_value=ts):
                store3=prof.record_study_event("accept",mode3,"pass",card=card3)
        assert not any(store3.get("delayed",{}).values())
        for outcome3,reason3,expected3 in [("corrected","","hint"),("corrected","confuse","corrected"),("pass","","pass")]:
            store3=prof.record_study_event("accept","blind",outcome3,card=card3,error_kind=reason3)
            assert store3["words"]["accept"]["decks"]["2"]["last_attempt"]==expected3
            if reason3:
                assert prof.practice_mode("accept",card3,"en",True,cfg={"_context_available":True})=="context"
    def fake_audio3(*args,**kw):
        time.sleep(.05)
        return b"ID3"+b"0"*1024,".mp3"
    with patch.object(e,"_http_get_audio",side_effect=fake_audio3) as calls3, ThreadPoolExecutor(8) as pool:
        results3=list(pool.map(lambda _:e.download_best_audio("accept",td,"en",["https://example.org/a.mp3"]),range(8)))
        assert calls3.call_count==1 and all(x[0] for x in results3)
    model3=dict(flds=[dict(name=n,ord=None) for n in ("Word","TranslationAudio","SentenceAudio","WordAudio","Meaning")])
    assert dr.classify_model(model3)["fields"]["audio"]=="WordAudio"
    assert sq.syllabifier.syllabify("cafe\u0301","es")==sq.syllabifier.syllabify("café","es")
    print("PASS delayed exposure reset, hints, confusion, concurrent audio, reversed fields, NFC")
    assert dr.classify_model(model3)["translation_media"]==("TranslationAudio",)
    for mode3 in ("blind","syllable","context"):
        series3={}
        for _ in range(20):
            prof._apply_study_to_record(series3,"accept",mode3,"corrected")
        assert series3["words"]["accept"]["s"]==65
        prof._apply_study_to_record(series3,"accept",mode3,"pass")
        high3=series3["words"]["accept"]["s"]
        prof._apply_study_to_record(series3,"accept",mode3,"corrected")
        assert high3>65 and series3["words"]["accept"]["s"]>=high3-.1
    with patch.object(prof,"_active_proficiency_path",return_value=str(root3/"retries.json")):
        for when3,result3,want3 in [(100000,"fail",False),(100010,"pass",False),(100910,"pass",True)]:
            with patch.object(prof.time,"time",return_value=when3):
                series3=prof.record_study_event("accept","blind",result3)
                assert series3["attempts"]["en"]["medium"]["accept"] is want3
    blocked3=PermissionError("sharing")
    blocked3.winerror=5
    original3=os.replace
    def recover3(*args):
        if replace3.call_count<=2:
            raise blocked3
        original3(*args)
    with patch.object(os,"replace",side_effect=recover3) as replace3:
        sq.data_store.write_record_json(str(root3/"retry.json"),{"ok":1})
        assert replace3.call_count==3 and (root3/"retry.json").read_text()=='{"ok":1}'
    print("PASS assisted ceiling, first retrieval, transient Windows write failures")
# Round 4. Assisted retries, multiple recordings and a cancelled worker generation.
import threading
with tempfile.TemporaryDirectory() as td, patch.object(prof,"_active_proficiency_path",return_value=str(Path(td)/"profile.json")):
    for when,mode,outcome in [(100000,"blind","fail"),(100010,"shadow","pass"),(100015,"blind","pass")]:
        prof.invalidate_profile_cache()
        with patch.object(prof.time,"time",return_value=when):
            store=prof.record_study_event("except",mode,outcome,error_kind="confuse" if outcome=="fail" else "")
    assert not store["attempts"]["en"]["medium"]["except"]
    assert store["words"]["except"]["last_error"]=="confuse"
    with patch.object(prof.time,"time",return_value=100915):
        store=prof.record_study_event("except","blind","pass")
        assert store["attempts"]["en"]["medium"]["except"] and "last_error" not in store["words"]["except"]
    model=dict(flds=[dict(name=n) for n in ("Word","Meaning","AudioUS","AudioUK","SentenceAudio","TranslationAudio")])
    cls=dr.classify_model(model)
    note=dict(Word="accept",Meaning="接受",AudioUS="[sound:missing.mp3]",AudioUK="ok.mp3",
              SentenceAudio="[sound:sentence.mp3]",TranslationAudio="[sound:meaning.mp3]")
    fields=dr.extract_note_fields(note,pre_model=model,pre_cls=cls)
    assert fields["audio_files"]==["missing.mp3","ok.mp3"]
    (Path(td)/"ok.mp3").write_bytes(b"ID3"+b"0"*1024)
    assert sq._resolve_card_playable_audio(None,SimpleNamespace(media=SimpleNamespace(dir=lambda:td)),fields)==(False,"ok.mp3")
    print("PASS interleaved retry and secondary regional audio")
started4,release4,done4=threading.Event(),threading.Event(),threading.Event()
def worker4(batch,stop):
    if batch=="old":
        started4.set()
        release4.wait(3)
    else:
        done4.set()
with patch.object(e,"_process_batch",worker4):
    e._enqueue((1,1,"old"))
    assert started4.wait(2)
    old_thread,old_stop=e._worker_thread,e._stop_event
    e.stop_background_workers()
    e._enqueue((1,2,"new"))
    assert done4.wait(2) and old_stop.is_set() and not e._stop_event.is_set()
    release4.set()
    new_thread=e._worker_thread
    e.stop_background_workers()
    old_thread.join(2)
    new_thread.join(2)
    assert not old_thread.is_alive() and not new_thread.is_alive()
    print("PASS profile handoff while prior worker is blocked")
with tempfile.TemporaryDirectory() as td:
    col=Collection(td+"/round4.anki2")
    try:
        host=QMainWindow()
        host.col=col
        host.pm=SimpleNamespace(profileFolder=lambda:td)
        host.weakref=weakref.ref(host)
        host.taskman=TaskManager(host)
        did=col.decks.id("English")
        nt=col.new_note(col.models.by_name("Basic"))
        nt["Front"]="accept"
        nt["Back"]="接受"
        col.add_note(nt,did)
        media=col.media.dir()
        snap=e._build_scan_snapshot(col,[nt.id],media)
        plans,_=e._evaluate_scan_snapshot(snap)
        assert plans and "audio" in plans[0]["gaps"]
        path=e._retry_path(host,col)
        assert path and not e._retry_path(SimpleNamespace(),col)
        dlg=e.build_manual_enrich_dialog(None,host,did)
        refs=dlg._sq_refs
        scope=[str(getattr(col,"crt","")),int(refs["scope_combo"].currentData() or 0),i18n.get_study_lang()]+[refs[k].isChecked() for k in ("cb_audio","cb_text","cb_localize")]
        dlg.reject()
        e._save_retry(path,scope,[dict(plans[0],gaps={"audio"})])
        e._save_retry(path,scope,[],lambda:False)
        assert "accept" not in Path(path).read_text("utf8")
        assert not e._load_retry(path,scope+[0],plans)
        assert not e._load_retry(path,scope,[dict(plans[0],_source=(nt.mid,"changed"))])
        assert e._load_retry(path,scope,plans)=={nt.id:{"audio"}}
        i18n.set_lang("zh_CN")
        with patch.object(e,"download_best_audio") as download,patch.object(e,"_preview_manual",return_value=False) as preview:
            dlg=e.build_manual_enrich_dialog(None,host,did)
            dlg.show()
            app.processEvents()
            assert dlg._sq_refs["resume_btn"].isVisible(),scope
            if os.getenv("AED_TEST_SHOTS"):
                dlg.grab().save(str(Path(os.environ["AED_TEST_SHOTS"])/"resume.png"))
            dlg._sq_refs["resume_btn"].click()
            assert preview.called and not download.called and not Path(path).exists()
            assert col.get_note(nt.id)["Front"]=="accept"
            dlg.reject()
        print("PASS profile checkpoint, scope, source, explicit preview and cancel")
        e._save_retry(path,scope,[dict(plans[0],gaps={"audio"})])
        (Path(media)/"us_accept.mp3").write_bytes(b"ID3"+b"0"*1024)
        with patch.object(e,"_http_get_audio",side_effect=AssertionError("network")),patch.object(e,"_preview_manual",return_value=True) as preview:
            dlg=e.build_manual_enrich_dialog(None,host,did)
            dlg.show()
            app.processEvents()
            dlg._sq_refs["resume_btn"].click()
            for _ in range(400):
                app.processEvents()
                if preview.call_count==2:break
                time.sleep(.005)
            assert preview.call_count==2 and not Path(path).exists()
            assert "[sound:us_accept.mp3]" in col.get_note(nt.id)["Front"]
            col.undo()
            assert col.get_note(nt.id)["Front"]=="accept"
            dlg.reject()
        print("PASS resume, cached audio, explicit commit and undo")

    finally:
        col.close()
with tempfile.TemporaryDirectory() as td:
    path=Path(td)/"history.json"
    path.write_text('{"entries":[{"word":"ok"},123]}')
    profile=Path(td)/"profile.json"
    profile.write_text('{"words":{"ok":{"s":80},"bad":123}}')
    before4=(path.read_bytes(),profile.read_bytes())
    with patch.object(sq.data_store,"_STUDY_HISTORY_PATH",str(path)),patch.object(prof,"_active_proficiency_path",return_value=str(profile)):
        assert sq.data_store.load_study_history()==[{"word":"ok"}]
        assert sq.data_store.record_study_history("next") is None
        assert "ok" in prof.load_proficiency()["words"]
        prof.record_study_event("accept","blind","pass")
        assert (path.read_bytes(),profile.read_bytes())==before4
    original=Path(td)/"us_accept.mp3"
    original.write_bytes(b"bad")
    with patch.object(e,"fetch_studio_human_audio_urls",return_value=[]),patch.object(e,"_http_get_audio",return_value=(b"ID3"+b"0"*1024,".mp3")) as net:
        tag,_=e.download_best_audio("accept",td,"en",["https://example.org/file.mp3"])
        assert "_repair_" in tag and original.read_bytes()==b"bad"
        assert e.download_best_audio("accept",td,"en")== (tag,"existing") and net.call_count==1
        with patch.object(t,"_store_audio",side_effect=PermissionError("blocked")):
            assert e.download_best_audio("except",td,"en",["https://example.org/file.mp3"])==("","")
            assert net.call_count==2
    print("PASS damaged history/profile preserved, non-clobber repair, cache and disk errors")

import wave
with tempfile.TemporaryDirectory() as td:
    stream=io.BytesIO()
    with wave.open(stream,"wb") as sound:
        sound.setparams((1,2,8000,0,"NONE",""))
        sound.writeframes(bytes(8000))
    silent=stream.getvalue()
    assert not t.valid_download(silent,".wav") and not t.valid_download(silent[:-4],".wav")
    assert not t.valid_download(payload,".mp3",str(len(payload)+1))
    assert not t.valid_download(b"ID3"+bytes(2000),".mp3")
    t._decoded.clear()
    with patch.object(t,"_probe_pcm",side_effect=PermissionError("locked")), patch.object(
        t.urllib.request,"urlopen",return_value=nullcontext(response)) as blocked, patch.object(
        t,"_mark_host_failed") as penalized, patch.object(e,"fetch_studio_human_audio_urls",return_value=[]):
        assert e.download_best_audio("hello",td,"en")==("","")
        assert blocked.call_count==1 and not penalized.called
    with patch.object(t,"_probe_pcm",wraps=t._probe_pcm) as probe:
        assert t.valid_download(payload,".mp3")
        start=time.perf_counter()
        assert all(t.valid_download(payload,".mp3") for _ in range(10000))
        assert probe.call_count==1
        print("PASS decode, silent, truncated, spoof, 10k cache hits ms",1000*(time.perf_counter()-start))
    with patch.object(t,"build_tts_urls",return_value=["https://example.org/a","https://example.org/b"]),patch.object(
        t.urllib.request,"urlopen",side_effect=[nullcontext(SimpleNamespace(headers={},read=lambda limit:b"ID3"+bytes(2000))),nullcontext(response)]) as net:
        file=t.fetch_sentence_mp3("except",cache_dir=td)
        assert Path(file).read_bytes()==payload and net.call_count==2
        assert t.fetch_sentence_mp3("except",cache_dir=td)==file and net.call_count==2
    model=dict(flds=[dict(name=n) for n in ("Front","Back","SentenceAudio")])
    note=dict(Front="accept",Back="接受 [sound:line.mp3]",SentenceAudio="[sound:line.mp3]")
    fields=dr.extract_note_fields(note,pre_model=model,pre_cls=dr.classify_model(model))
    assert not fields["audio_files"] and fields["example_files"]==["line.mp3"]
    assert "meaning_cn" not in dr.classify_model(dict(flds=[dict(name=n) for n in ("Word","Line","Tip")]))["fields"]
    path=str(Path(td)/"retry.json")
    first,second=object(),object()
    e._retry_owners[path]=second
    e._save_retry(path,[],[])
    stamp=e._retry_stamp(path)
    e._drop_checkpoint(path,first,stamp)
    assert Path(path).exists()
    e._drop_checkpoint(path,None,(0,0,0))
    assert Path(path).exists()
    e._drop_checkpoint(path,second,stamp)
    assert not Path(path).exists()
    col=Collection(td+"/move.anki2")
    try:
        n=col.new_note(col.models.by_name("Basic"))
        n.fields=["accept","接受"]
        col.add_note(n,col.decks.id("English"))
        def scan():
            return e._evaluate_scan_snapshot(e._build_scan_snapshot(col,[n.id],col.media.dir()))[0]
        before=scan()
        e._save_retry(path,[],before)
        plans=[(before[0],{},"[sound:test.mp3]")]
        notes,lines,originals=e._stage_manual(col,before,plans,{})
        assert notes and lines
        col.set_deck(n.card_ids(),col.decks.id("English::Moved"))
        assert not e._load_retry(path,[],scan())
        try:
            e._commit_manual(col,notes,originals)
        except ValueError:
            pass
        else:
            raise AssertionError("moved note updated")
        assert col.get_note(n.id).fields==["accept","接受"]
    finally:
        col.close()
    print("PASS fallback, duplicate sentence track, recovery owner and moved note")
