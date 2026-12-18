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
