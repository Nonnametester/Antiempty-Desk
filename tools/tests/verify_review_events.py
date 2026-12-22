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
from unittest.mock import Mock
from sequoia_spelling import proficiency as p
import json
with tempfile.TemporaryDirectory() as td:
    col=Collection(td+"/test.anki2")
    try:
        deck=col.decks.id("English")
        cards=[]
        for word in ("podcast","example"):
            n=col.new_note(col.models.by_name("Basic"))
            n["Front"]=word;n["Back"]="释义";col.add_note(n,deck)
            cards.append(n.cards()[0])
        r=SimpleNamespace(card=cards[0],state="question",_showAnswer=Mock())
        sq.mw=SimpleNamespace(col=col,state="review",reviewer=r)
        def show(card,kind="reviewQuestion"):
            html=sq.on_card_will_show("demo",card,kind)
            token=sq._live_question[0] if kind=="reviewQuestion" else 0
            prefix=f"sequoia:question:{token}:"
            assert prefix+"ans" in html and "{event}" not in html
            return prefix
        def fire(cmd):
            assert sq.on_js_message((False,None),cmd,r)==(True,None)
        with patch.object(p,"record_study_event") as event,patch.object(sq,"_record_local_history_for_card") as hist,patch.object(sq,"_save_stats"):
            fp.set_smart_deck(deck,regular=True)
            assert 'id="sq-recall"' in sq.on_card_will_show("demo",cards[0],"reviewQuestion")
            assert 'id="sq-recall"' not in sq.on_card_will_show("demo",cards[0],"previewQuestion")
            fp.end_regular_session()
            with patch.object(sq,"get_cfg",return_value=dict(sq.get_cfg(),mode="shadow")):
                assert 'id="sq-recall"' not in sq.on_card_will_show("demo",cards[0],"reviewQuestion")
            assert not event.called and not hist.called
            old=show(cards[0])
            current=show(cards[0])
            preview=show(cards[1],"previewQuestion")
            for token in old,preview:
                for cmd in ("mark_mistake","result:pass","ans"):
                    fire(token+cmd)
            assert not r._showAnswer.called and not event.called and not hist.called
            r.card=cards[1]
            fire(current+"result:pass")
            assert not event.called
            r.card=cards[0]
            before=sq._session_stats["mistakes"]
            for _ in range(2):
                fire(current+"mark_mistake")
                fire(current+"result:corrected")
            assert event.call_count==hist.call_count==1 and sq._session_stats["mistakes"]==before+1
            submitted_mode=sq._review_modes[cards[0].id]
            with patch.object(sq,"get_cfg",return_value=dict(sq.get_cfg(),mode="listen")):
                current=show(cards[0])
            assert sq._review_modes[cards[0].id]==submitted_mode
            fire(current+"mark_mistake")
            fire(current+"result:pass")
            assert event.call_count==hist.call_count==1 and sq._session_stats["mistakes"]==before+1
            assert sq._last_card_result[cards[0].id]=="corrected"
            fire(current+"ans")
            r._showAnswer.assert_called_once()
            sq.on_card_will_show("demo",cards[0],"reviewAnswer")
            fire(current+"ans")
            r._showAnswer.assert_called_once()
            sq.on_reviewer_did_answer_card(r,cards[0],3)
            assert event.call_count==hist.call_count==1
            again=show(cards[0])
            fire(again+"result:pass")
            assert event.call_count==hist.call_count==2
            print("PASS guided recall scope, submitted mode, redraw and legitimate reappearance")
            print("PASS late message, preview, duplicate, redraw, changed card, flip")
            from aqt.reviewer import Reviewer
            import aqt
            sq._install_spelling_default()
            sq._install_spelling_default()
            r.web=Mock()
            r._getTypedAnswer=lambda:Reviewer._getTypedAnswer(r)
            r._defaultEase=lambda: Reviewer._defaultEase(r)
            r._onAnswerButton=lambda value: Reviewer._onAnswerButton(r,value)
            r._answerCard=Mock()
            r.bottom=SimpleNamespace(web=SimpleNamespace(evalWithCallback=lambda js,cb:cb(None)))
            sq.mw.pm=SimpleNamespace(spacebar_rates_card=lambda:True,get_answer_key=lambda n:str(n))
            r.mw=sq.mw
            r._v3=SimpleNamespace(states=None)
            r._answerButtonList=lambda:list(enumerate(["Again","Hard","Good","Easy"],1))
            r._buttonTime=lambda *a,**kw:""
            
            sq.on_reviewer_did_answer_card(r,cards[0],3)
            with patch.object(aqt,'mw',sq.mw):
                for mode,signals,status,expected in [
                    ("blind",[],None,1), ("syllable",[],None,1), ("shadow",[],None,1), ("context",[],None,1),
                    ("blind",[], "pass",3), ("context",[1],"corrected",2),
                    ("blind",[1,1],"corrected",1), ("syllable",[2],"corrected",1),
                    ("blind",[1],None,1),("shadow",[1],"corrected",3),
                    ("listen",[],None,3),("off",[],None,3)]:
                    r.state="question"
                    with patch.object(sq,"get_cfg",return_value=dict(sq.get_cfg(),mode=mode)):
                        sq.on_card_will_show("demo",cards[0],"reviewQuestion")
                        token=f"sequoia:question:{sq._live_question[0]}:"
                        sq._review_modes[cards[0].id]=mode
                        fire(old+"effort:2")
                        if mode in sq._TYPING_MODES and status is None:
                            r.web.reset_mock()
                            r._showAnswer.reset_mock()
                            Reviewer.onEnterKey(r)
                            r._getTypedAnswer()
                            fire(token+"ans")
                            fire(old+"reveal")
                            assert r.web.eval.call_count==3 and not r._showAnswer.called
                            fire(token+"reveal")
                            r._showAnswer.assert_called_once()
                        elif mode in ("listen","off"):
                            r._onTypedAnswer=Mock()
                            r.web.reset_mock()
                            Reviewer.onEnterKey(r)
                            r.web.evalWithCallback.assert_called_once()
                        
                        for cost in signals:fire(token+"effort:"+str(cost))
                        if status:fire(token+"result:"+status)
                        sq.on_card_will_show("demo",cards[0],"reviewAnswer")
                        r.state="answer"
                        assert r._defaultEase()==expected,(mode,r._defaultEase(),expected)
                        with patch.object(col.sched,"describe_next_states",return_value=[]), patch("aqt.reviewer.tr",Mock(actions_shortcut_key=Mock(return_value="Key"))):
                            buttons=Reviewer._answerButtons(r)
                            assert 'data-ease="'+str(expected)+'"' in buttons.split('id="defease"')[1].split('>')[0],buttons
                        r._answerCard.reset_mock()
                        Reviewer.onEnterKey(r)
                        r._answerCard.assert_called_once_with(expected)
                        r._onAnswerButton('4')
                        r._answerCard.assert_called_with(4)
                        with patch.object(sq,"get_cfg",return_value={"spelling_grade":False}):
                            assert r._defaultEase()==3
                        with patch.object(sq.mw.pm,"spacebar_rates_card",return_value=False):
                            r._answerCard.reset_mock()
                            Reviewer.onEnterKey(r)
                            r._answerCard.assert_not_called()
                        sq.on_reviewer_did_answer_card(r,cards[0],expected)
                        assert not sq._spelling_help
            print("PASS actual Reviewer Enter, effort, stale, overrides, opt-out, shortcut disabled")
        sq.mw=None
        data=p._empty_store()
        for i in range(6500):
            rec=p._ensure_word_rec(data,"word_"+str(i))
            rec.update(s=40.0,r=50.0,l=20.0,obs_s=1)
        path=Path(td)/'skills.json'
        def measure(fn):
            ms=[]
            for _ in range(4):
                start=time.perf_counter()
                fn()
                ms.append(1000*(time.perf_counter()-start))
            return round(statistics.median(ms),2)
        def previous():
            with path.open("w",encoding="utf8") as f:
                json.dump(data,f,ensure_ascii=False,indent=2)
        with patch.object(p,"_active_proficiency_path",return_value=str(path)):
            a=measure(previous)
            b=measure(lambda:p.save_proficiency(data))
            assert json.loads(path.read_text("utf8"))==data
            print(f"PASS mastery serialization, 6500 words {a} -> {b} ms (median)")
    finally:
        sq.mw=None
        col.close()


# Storage, cached audio callbacks and vocabulary integration in a disposable profile.
from sequoia_spelling import data_store as ds, tts_player as t
import queue
with tempfile.TemporaryDirectory() as td:
    root=Path(td)
    profile=root/"profile.json"
    history=root/"history.json"
    with patch.object(ds,"_STUDY_HISTORY_PATH",str(history)), patch.object(
            p,"_active_proficiency_path",return_value=str(profile)),patch.object(sq,"_toast") as toast:
        for cid,lang in [(1,"en"),(2,"de"),(3,"de"),(3,"de")]:
            ds.record_study_history("Gift",cid=cid,lang=lang)
        assert [r["cid"] for r in ds.load_study_history()]==[3,2,1]
        tail=ds.load_study_history(1)
        tail[0]["word"]="edited"
        assert ds.load_study_history(1)[0]["word"]=="Gift"
        p.record_study_event("house","blind","pass")
        before=profile.read_bytes(),history.read_bytes()
        with patch.object(os,"replace",side_effect=OSError("disk full")):
            assert not ds.clear_study_history()
            assert ds.record_study_history("failed") is None
            p.record_study_event("failed","blind","pass")
        assert toast.called and "failed" not in p.load_proficiency()["words"]
        assert before==(profile.read_bytes(),history.read_bytes()) and not list(root.glob("*.tmp"))
        for file in (profile,history):
            file.write_bytes(b'{"broken":')
        assert ds.record_study_history("lost") is None
        p.record_study_event("lost","blind","pass")
        assert profile.read_bytes()==history.read_bytes()==b'{"broken":'
        profile.write_bytes(before[0])
        history.write_bytes(before[1])
        with patch.object(ds,"orjson",None):
            p.record_study_event("mañana","blind","pass",lang="es")
            assert ds.record_study_history("مَرْحَبًا",lang="ar")
        p.invalidate_profile_cache()
        assert p._word_key("mañana","es") in p.load_proficiency()["words"]
        assert ds.load_study_history(1)[0]["lang"]=="ar"
    for name in ("one","two","one"):
        mw=SimpleNamespace(pm=SimpleNamespace(profileFolder=lambda:str(root/name)))
        ds.record_study_history(name,mw_ref=mw)
        assert [r["word"] for r in ds.load_study_history(mw_ref=mw)]==[name]
    with patch.object(ds,"_gloss_cache_path",return_value=str(root/"gloss.json")):
        ds.set_cached_gloss_batch("de",{42:dict(meaning="alt",example_tr="old",src_hash="a")})
        ds.set_cached_gloss_batch("de",{42:dict(meaning="neu",src_hash="b")})
        assert not ds.get_cached_gloss(42,"de","b")["example_tr"]
        with patch.object(ds,"_save_gloss_store_locked",return_value=False):
            ds.clear_gloss_cache("de")
        assert ds.get_cached_gloss(42,"de","b")["meaning"]=="neu"
    print("PASS record rollback, corrupt reads, JSON fallback, profile isolation, gloss invalidation")

    callbacks=queue.Queue()
    mw=SimpleNamespace(col=object(),state="review",reviewer=SimpleNamespace(card=object()),
                       taskman=SimpleNamespace(run_on_main=callbacks.put))
    with patch.object(ds,"resolve_cache_dir",return_value=td),patch.object(t,"_is_valid_cached_mp3",return_value=False),patch.object(
            t,"fetch_sentence_mp3",side_effect=lambda text,**kw:text),patch.object(t,"play_file_safe") as play:
        t.speak_sentence_async(mw,"first")
        first=callbacks.get(timeout=3)
        t.speak_sentence_async(mw,"second")
        second=callbacks.get(timeout=3)
        second()
        first()
        play.assert_called_once_with("second")
        t.speak_sentence_async(mw,"third")
        mw.reviewer.card=object()
        callbacks.get(timeout=3)()
        assert play.call_count==1
    print("PASS newest speech wins and stale card stays silent")
    col=Collection(td+"/ui.anki2")
    try:
        did=col.decks.id("English")
        n=col.new_note(col.models.by_name("Basic"))
        n["Front"]="example /test/"
        n["Back"]="<b>示例</b>"
        n.tags=["marked"]
        col.add_note(n,did)
        cid=n.cards()[0].id
        item=sq._extract_quick_word_entry(col,cid,"en",{},"oops")
        assert item["gloss"]=="示例" and "test" in item["phon"],item
        assert p.evaluate_card_or_note(col,cid)["word"]=="example"
        assert p.evaluate_card_or_note(col,n.id,True)["word"]=="example"
        with patch.object(ds,"_STUDY_HISTORY_PATH",str(history)):
            ds._write_study_history_raw([dict(word="item"+str(i)) for i in range(700)])
            dlg=sq._build_overview_stats_dialog(col_override=col,initial_tab=2)
            ui=dlg._sq_overview
            assert ui["hist_list"].count()==500
            ui["hist_search"].setText("item0")
            assert "item0" in ui["hist_list"].item(0).text()
            with patch.object(ds,"clear_study_history",return_value=False),patch.object(theme,"show_toast") as warn:
                ui["hist_clear_btn"].click()
                assert warn.called and "item0" in ui["hist_list"].item(0).text()
            dlg.reject()
            dlg.deleteLater()
        print("PASS actual note fields, mastery, search beyond 500, failed clear feedback")
    finally:
        col.close()
from sequoia_spelling import study_round as sr
round_test=sr.PracticeRound()
with patch.object(sr.time,"monotonic",return_value=100.):
    for i in range(6):
        round_test.rate(1,"listen",1,False,None,i)
    assert round_test.lighter()
with patch.object(sr.time,"monotonic",return_value=1001.):
    assert not round_test.lighter()
    round_test.rate(1,"blind",3,True,"pass",7)
    assert not round_test.lighter() and round_test.rated==7 and len(round_test.difficult)==6
    round_test.problem="drop"
    round_test.rate(2,"blind",2,True,"corrected",8)
    assert round_test.errors=={"drop":1} and round_test.difficult=={8:"drop"}
print("PASS idle break, preserved mistakes, deck transition")

with tempfile.TemporaryDirectory() as td:
    root=Path(td)
    legacy=root/"legacy.json"
    legacy.write_text("{}")
    mw=SimpleNamespace(pm=SimpleNamespace(profileFolder=lambda:td))
    with patch.object(os,"makedirs",side_effect=PermissionError("read only")):
        assert Path(ds.resolve_data_file("history.json",str(legacy),str(legacy),mw))==root/"sequoia_data"/"history.json"
print("PASS no shared fallback on profile directory failure")
with tempfile.TemporaryDirectory() as td:
    with patch.object(t,"_store_audio",side_effect=PermissionError("blocked")),patch.object(t,"_mark_host_failed") as mark,patch.object(
            t.urllib.request,"urlopen") as get:
        resp=get.return_value.__enter__.return_value
        resp.headers={}
        resp.read.return_value=__import__("base64").b64decode(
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
        try:
            t.fetch_sentence_mp3("sample test",cache_dir=td)
        except PermissionError:
            pass
        else:
            raise AssertionError("disk error reported as offline")
        assert get.call_count==1 and not mark.called
    with patch.object(ds,"resolve_cache_dir",side_effect=PermissionError("blocked")),patch.object(theme,"show_toast") as warn:
        t.speak_sentence_async(mw,"test")
        assert warn.call_args.args[0]==i18n.tr("audio_cache_error")
print("PASS disk errors never penalize audio hosts")
# Round 4. The incorrect alternative is visible only on this answer, never in a preview.
with tempfile.TemporaryDirectory() as td:
    col=Collection(td+"/pair.anki2")
    try:
        deck=col.decks.id("English")
        n=col.new_note(col.models.by_name("Basic"))
        n["Front"]="accept"
        n["Back"]="接受"
        col.add_note(n,deck)
        card=n.cards()[0]
        reviewer=SimpleNamespace(card=card,state="question")
        cfg=dict(sq.get_cfg(),mode="blind",auto_tag_mistakes=False)
        host=SimpleNamespace(col=col,state="review",reviewer=reviewer)
        with patch.object(sq,"mw",host),patch.object(sq,"_save_stats"),patch.object(sq,"get_cfg",return_value=cfg),patch.object(p,"_active_proficiency_path",return_value=str(Path(td)/"pair.json")):
            p.record_study_event("except","blind","pass",card=SimpleNamespace(did=deck+1))
            for same in (False,True):
                if same:
                    p.record_study_event("except","blind","pass",card=card)
                sq.on_card_will_show("demo",card,"reviewQuestion")
                token=sq._live_question[0]
                sq.on_js_message((False,None),f"sequoia:question:{token}:mark_mistake:sub:except",reviewer)
                assert ("sq-contrast" in sq.on_card_will_show("demo",card,"previewAnswer")) is False
                answer=sq.on_card_will_show("demo",card,"reviewAnswer")
                assert ("sq-contrast" in answer)==same
                if same:
                    assert "<bdi>except</bdi>" in answer and "<bdi>accept</bdi>" in answer
            sq.on_card_will_show("demo",card,"reviewQuestion")
            assert sq._round.contrast is None
            print("PASS accept/except same-deck answer only, cross-deck rejected and reset")
    finally:
        col.close()

# Round 5. Observe the actual bridge against two distinct collection entries.
from sequoia_spelling import self_test as quiz
def check_quiz_comparison():
    practice = dict(id="p", mode="mistakes", ts=1, score=100, style="mixed", is_exam=False)
    exam = dict(practice, id="e", ts=2, score=0, style="cn_to_en", is_exam=True)
    history = [practice, exam]
    compare = quiz.compare_with_history
    assert compare(exam, history)["score_delta"] is None
    assert compare(dict(exam, id="e2", style="mixed"), [practice])["prev_score"] is None
    assert compare(dict(practice, id="p2", style="cn_to_en"), history)["prev_score"] is None
    later = dict(exam, id="l", score=80)
    history.append(later)
    assert compare(dict(exam), history)["same_mode_count"] == 0
    result = compare(later, history)
    assert result["score_delta"] == 80 and result["is_new_best"] and result["best_score"] == 80
    old = dict(mode="studied", ts=1, score=20)
    assert compare(dict(old, ts=2, score=30), [old])["score_delta"] == 10
    vocab = dict(mode="vocab", ts=1, score=70, estimated_vocab=200)
    assert compare(dict(vocab, ts=2, estimated_vocab=250, style="en_to_cn"), [vocab])["vocab_delta"] == 50
    print("quiz comparison OK")

check_quiz_comparison()
with tempfile.TemporaryDirectory() as td:
    col=Collection(td+"/directed.anki2")
    try:
        did=col.decks.id("English")
        def make_card(word, meaning):
            note=col.new_note(col.models.by_name("Basic"))
            note.fields=[word,meaning]
            col.add_note(note,did)
            return note.cards()[0]
        source=make_card("accept","接受")
        peer=make_card("except","除外")
        reviewer=SimpleNamespace(card=source,state="question")
        host=SimpleNamespace(col=col,reviewer=reviewer,state="review")
        cfg=dict(sq.get_cfg(),mode="blind",smart_enabled=False,auto_tag_mistakes=False)
        with patch.object(sq,"mw",host), patch.object(sq,"_save_stats"), patch.object(sq,"get_cfg",return_value=cfg), patch.object(p,"_active_proficiency_path",return_value=td+"/new.json"):
            p.record_study_event("except","blind","pass",card=peer)
            sq.on_card_will_show("demo",source,"reviewQuestion")
            token=sq._live_question[0]
            sq.on_js_message((False,None),f"sequoia:question:{token}:mark_mistake:sub:except",reviewer)
            assert sq._current_peer(source)==peer.id
            assert "除外" in sq.on_card_will_show("demo",source,"reviewAnswer")
            # The peer can change between submission and the answer render.
            sq.on_card_will_show("demo",source,"reviewQuestion")
            token=sq._live_question[0]
            sq.on_js_message((False,None),f"sequoia:question:{token}:mark_mistake:sub:except",reviewer)
            changed=peer.note()
            changed["Front"]="different"
            col.update_note(changed)
            answer=sq.on_card_will_show("demo",source,"reviewAnswer")
            assert "除外" not in answer and sq._current_peer(source)==0
            assert "<bdi>except</bdi>" in answer
            changed["Front"]="except"
            col.update_note(changed)
            assert sq._contrast_details(col,{"owner":str(peer.id),"cards":{"99":{}}},source,"except","en")== (0,"")
            assert sq._contrast_details(col,{"owner":str(peer.id)},source,"except","fr")== (0,"")
            for i in range(22):
                with patch.object(p.time,"time",return_value=100000+i):
                    data=p.record_study_event("accept","blind","corrected" if i<2 else "pass",
                        card=source,error_kind="confuse" if i<2 else "",peer_id=peer.id)
            p.invalidate_profile_cache()
            data=p.load_proficiency()
            local=p._study_record(data,"accept","en",source)
            assert local["s"]==65 and local["l"]<=65 and local["short_retry"]
            assert local["confusions"]=={str(peer.id):dict(hits=2,clean=0,at=100001)}
            assert "confusions" not in p._study_record(data,"except","en",peer)
            sibling=make_card("accept","同意")
            assert not p._study_record(data,"accept","en",sibling)
            p.record_study_event("accept","shadow","pass",card=sibling)
            assert p._study_record(data,"accept","en",sibling)["obs_s"]==1
            assert not p._study_record(data,"accept","fr",source)
            for stamp,clean in [(99000,0),(99900,1),(99901,1),(100801,None)]:
                with patch.object(p.time,"time",return_value=stamp):
                    data=p.record_study_event("accept","blind","pass",card=source)
                    rec=p._study_record(data,"accept","en",source)
                    assert rec["confusions"].get(str(peer.id),{}).get("clean")==clean
                    if clean==1:
                        assert p.practice_mode("accept",source,"en",True,cfg={"_context_available":True})=="context"
            assert not col.db.scalar("select count(*) from revlog")
            print("PASS directed evidence, real bridge gloss, card isolation, rollback, 65 cap, spaced resolution")
    finally:
        col.close()
    path=Path(td)/"quiz.json"
    with patch.object(quiz,"_active_history_path",return_value=str(path)),patch.object(theme,"show_toast") as warn:
        good=dict(ts=1,score=80,mode="exam")
        for bad in ['[',json.dumps([good,None]),json.dumps([good,dict(score="bad")])]:
            path.write_text(bad,encoding="utf8")
            raw=path.read_bytes()
            assert quiz.save_quiz_record(dict(score=99))==([] if bad=="[" else [good])
            assert path.read_bytes()==raw
        assert warn.call_count==3
        path.write_text("[]")
        assert quiz.save_quiz_record(good)==[good] and quiz.load_quiz_history()==[good]
    with patch.object(ds,"_STUDY_HISTORY_PATH",td+"/newhistory.json"):
        for _ in range(2):
            row=ds.record_study_history("accept",mode="blind",outcome="pass")
            row["word"]="changed"
            assert ds.load_study_history()[0]["word"]=="accept"
        assert len(ds.load_study_history())==1
    rows=[dict(ts=10000000-days*86400,mode="context",outcome="corrected") for days in (-1,0,6,7,29,30)]
    rows.extend([dict(ts=10000000,mode="shadow",outcome="corrected"),dict(ts=10000000,mode="blind",outcome="pass")])
    assert ds.correction_counts(rows,10000000)==[[2,3],[4,5]]
    print("PASS quiz damage, immutable history, 7/30 day windows")

# Real host toolbar.js updates both ids even with the cloud entry disabled.
def qa_link(*args, **kwargs):
    return '<a id="'+kwargs["id"]+'">'+args[1]+'</a>'

for visible in (False,True):
    links=['<a id="sync">old</a>', '<a id="browse">browse</a>']
    with patch.object(sq,"get_cfg",return_value={"show_cloud_sync":visible}):
        sq.on_top_toolbar_init_links(links,SimpleNamespace(create_link=qa_link))
    markup="".join(links)
    assert markup.count('id="sync"')==1 and markup.count('id="sync-spinner"')==1
    assert ('<a id="sync"' in markup)==visible
    assert ('<span id="sync" hidden aria-hidden="true">' in markup)==(not visible)
    assert 'id="browse"' in markup
print("PASS hidden sync indicators, no hidden action, visible sync intact")
def qa_result(mode, result):
    return sq.web_assets.inject_back_ui(card_html="demo",word="accept",syllables=[],
        last_result=result,cfg={"mode":mode},example_en="",lang="en")
assert i18n.tr("card_res_pass") not in qa_result("shadow","pass")
assert i18n.tr("card_res_copy") in qa_result("shadow","pass")
assert i18n.tr("card_res_pass") in qa_result("syllable","pass")
assert i18n.tr("card_res_corr") in qa_result("shadow","corrected")
print("PASS copy feedback distinct from first-pass spelling")

from aqt.qt import QMenu
qa_decks = SimpleNamespace(is_filtered=lambda did:False)
with patch.object(sq,"mw",SimpleNamespace(col=SimpleNamespace(decks=qa_decks))), patch.object(sq,"_open_manual_enrich_dialog") as enrich:
    for did in (128, 1797845332000):
        menu=QMenu()
        sq.on_deck_options_menu(menu,did)
        action=next(a for a in menu.actions() if a.text()==theme.qt_text(i18n.tr("dmenu_enrich")))
        action.trigger()
        enrich.assert_called_once_with(initial_did=did)
        enrich.reset_mock()
        menu.deleteLater()
print("PASS deck menu enrichment preserves selected id across QAction.triggered(bool)")

# Manual enrichment uses a direct collection write. Refresh host command state on success.
host=SimpleNamespace(col=object(),update_undo_actions=Mock())
with patch.object(sq,"mw",host),patch.object(sq.enricher,"build_manual_enrich_dialog") as build,patch.object(sq,"_refresh_active_view") as refresh:
    sq._open_manual_enrich_dialog(initial_did=128)
    callback=build.call_args.kwargs["on_done_cb"]
    host.update_undo_actions.assert_not_called()
    callback()
    host.update_undo_actions.assert_called_once_with()
    refresh.assert_called_once_with()
    host.col=object()
    callback()
    host.update_undo_actions.assert_called_once_with()
    refresh.assert_called_once_with()
print("PASS manual completion refreshes undo visibility only on matching collection")

# Paused free practice keeps regular today-remaining transparent and avoids false "done" status.
i18n.set_lang("zh_CN")
hero_with_due = theme.render_hero_home_panel(cfg={}, total_due=6, active_temp=(99, "自由练习", 10))
assert "今日还剩 6 词" in hero_with_due
assert "另有 10 词在暂停的临时练习中" in hero_with_due
hero_paused_only = theme.render_hero_home_panel(cfg={}, total_due=0, active_temp=(99, "自由练习", 10))
assert i18n.tr("hero_done_title") not in hero_paused_only
assert "常规队列暂无待学，另有 10 词在暂停的临时练习中" in hero_paused_only
i18n.set_lang("en")
hero_en_paused = theme.render_hero_home_panel(cfg={}, total_due=6, active_temp=(99, "自由练习", 10))
assert "(10 more in paused practice)" in hero_en_paused
print("PASS paused free practice clarifies home remaining count")

# Live interface language switch retranslates host menus and formats rating intervals in active language.
import anki.lang as _al
from aqt.reviewer import Reviewer as _HostReviewer
_title_state = {"val": "Anki"}
_retranslated = []
_fake_form = SimpleNamespace(retranslateUi=lambda w: (_retranslated.append(True), _title_state.__setitem__("val", "Anki")))
_fake_host = SimpleNamespace(
    form=_fake_form,
    pm=None,
    col=None,
    windowTitle=lambda: _title_state["val"],
    setWindowTitle=lambda t: _title_state.__setitem__("val", t),
    update_undo_actions=Mock(),
)
with patch.object(sq, "mw", _fake_host), patch.object(sq.i18n, "sync_missing_translations_async"), patch.object(sq, "_apply_app_icon"):
    sq._apply_interface_lang("en", notify_if_changed=False)
assert _retranslated == [True]
assert _title_state["val"] == "Antiempty Desk"
_fake_host.update_undo_actions.assert_called_once_with()
sq._install_spelling_default()
_al.set_lang("en")
_fake_rev = SimpleNamespace(
    mw=SimpleNamespace(col=SimpleNamespace(conf={"estTimes": True}, sched=SimpleNamespace(nextIvl=lambda _c, idx: {1: 60, 3: 345600}[idx]))),
    card=object(),
)
_btn1 = _HostReviewer._buttonTime(_fake_rev, 1, ["<\u20681\u2069 分", "<\u20686\u2069 分", "\u20684\u2069 天", "\u20687\u2069 天"])
_btn3 = _HostReviewer._buttonTime(_fake_rev, 3, ["<\u20681\u2069 分", "<\u20686\u2069 分", "\u20684\u2069 天", "\u20687\u2069 天"])
assert "m" in _btn1 and "<" in _btn1 and "分" not in _btn1, _btn1
assert "d" in _btn3 and "天" not in _btn3, _btn3
i18n.set_lang("zh_CN")
_al.set_lang("zh_CN")
print("PASS live language switch retranslates host menus and rating intervals")
