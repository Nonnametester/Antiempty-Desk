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
from anki.collection import AddNoteRequest
from inspect import signature

with tempfile.TemporaryDirectory() as td:
    col=Collection(td+'/bulk.anki2')
    try:
        did=col.decks.id("English")
        other=col.decks.id("German")
        child=col.decks.id("English::Words")
        model=col.models.by_name("Basic")
        reqs=[]
        for i in range(6007):
            n=col.new_note(model)
            n["Front"]="word-"+str(i)
            n["Back"]="释义和一条例句"*50
            reqs.append(AddNoteRequest(note=n,deck_id=child if i%2 else did))
        col.add_notes(reqs)
        n=col.new_note(model)
        n["Front"]="Sonne"
        col.add_note(n,other)
        def timing(call):
            times=[]
            for i in range(6):
                start=time.perf_counter()
                res=call()
                times.append(1000*(time.perf_counter()-start))
            return res,round(statistics.median(times[1:]),2)
        groups,full=timing(lambda:fp.get_deck_groups(col,did))
        first,partial=timing(lambda:fp.group_page(col,did,0))
        print(f"6007 cards, all previews {full} ms, first page {partial} ms")
        assert first[0]==groups[:fp.GROUP_PAGE_SIZE] and first[1:]==(1,34)
        for page in [2,8,14,31,34,100]:
            items,current,pages=fp.group_page(col,did,page)
            start=(min(page,34)-1)*fp.GROUP_PAGE_SIZE
            assert items==groups[start:start+fp.GROUP_PAGE_SIZE]
        assert items[-1]['total']==7
        web=Mock()
        sq.mw=SimpleNamespace(col=col,web=web,state="deckBrowser")
        sq.on_js_message((False,None),f"sequoia:group_page:{did}:34",None)
        assert "sequoia:start_group:"+str(did)+":301" in web.eval.call_args.args[0]
        sq.on_js_message((False,None),f"sequoia:group_page:{other}:0",None)
        assert "Sonne" in web.eval.call_args.args[0]
        with patch.object(sq,"_start_deck_review") as start:
            sq.on_js_message((False,None),"sequoia:free_random:20",None)
            assert start.called
            active=int(start.call_args.args[0])
        assert col.get_card(n.card_ids()[0]).did==active
        assert fp.pending_count(col)==1
        assert fp.get_active_temp_deck(col)==(active,fp.FREE_DECK_NAME,1)
        assert fp.smart_for_deck(active) and fp.mixed_session()
        with patch.object(sq,"_start_deck_review"),patch.object(sq,"get_cfg",return_value={"smart_enabled":False}):
            sq._start_configured_extra(active)
            assert not fp.smart_for_deck(active) and not fp.mixed_session()
        assert fp.start_group_by_index(col,did,301)==(0,0)
        assert col.get_card(n.card_ids()[0]).did==active
        with patch.object(sq,'_toast') as toast,patch.object(sq,'_set_mode') as mode:
            sq.on_js_message((False,None),"sequoia:guide:today_listen",None)
            assert toast.called and not mode.called
        with patch.object(theme,'show_confirm_dialog',return_value=False):
            sq._cleanup_temp_decks()
            assert fp.pending_count(col)==1
        assert fp.cleanup_free_decks(col)==1
        res,count=fp.start_group_by_index(col,did,301)
        assert count==7
        assert set(col.find_cards('deck:filtered'))==set(groups[-1]["cids"])
        assert fp.group_page(col,did,34)[0][-1]==dict(groups[-1], available=0)
        assert fp.cleanup_free_decks(col)==1
        print("PASS pagination, selection, random scope, unfinished queue, last group and cancellation")
    finally:
        sq.mw=None
        col.close()


with tempfile.TemporaryDirectory() as td:
    path=td+"/continuous.anki2"
    col=Collection(path)
    try:
        source=col.decks.id("English")
        child=col.decks.id("English::Unit")
        other=col.decks.id("Spanish")
        model=col.models.by_name("Basic")
        req=[]
        for i in range(81):
            n=col.new_note(model)
            n["Front"]="item "+str(i)
            req.append(AddNoteRequest(note=n,deck_id=other if i==80 else child if i%2 else source))
        col.add_notes(req)
        all_groups=fp.get_deck_groups(col,source)
        sizes=[2,5,20,13]
        eligible=[cid for g,k in zip(all_groups,sizes) for cid in g["cids"][:k]]
        blocked=[cid for g,k in zip(all_groups,sizes) for cid in g["cids"][k:]]
        col.sched.suspend_cards(blocked[:-1])
        col.sched.bury_cards(blocked[-1:])
        def schedule():
            return col.db.all("select id,did,odid,type,queue,due,ivl,reps,lapses,factor from cards order by id")
        before=schedule()
        assert fp.series_candidates(col,source,group=1)==eligible[:20]
        assert fp.series_candidates(col,source,group=3)==all_groups[2]["cids"]
        assert not fp.series_candidates(col,source,group=5)
        assert fp.start_group_by_index(col,source,1)[1]==2
        assert fp.cleanup_free_decks(col)==1
        assert before==schedule()
        def host():
            sq.mw=SimpleNamespace(col=col,state="deckBrowser",overview=Mock(),
                                  pm=SimpleNamespace(profileFolder=lambda:td))
        host()
        def start(did):
            col.decks.select(did)
            sq._remember_session(did)
            sq.mw.state="review"
        def send(action):
            assert sq.on_js_message((False,None),"sequoia:"+action,None)==(True,None)
        def answer(count):
            for _ in range(count):
                card=col.sched.getCard()
                assert card and card.odid and card.id not in seen
                seen.add(card.id)
                col.sched.answerCard(card,4)
        seen=set()
        with patch.object(sq,"_start_deck_review",side_effect=start),patch.object(sq,"_toast"):
            send(f"series_start:{source}:1")
            did=col.decks.selected()
            assert set(col.find_cards("deck:filtered"))==set(eligible[:20])
            assert not fp.series_next(col,did)
            answer(3)
            assert fp.pending_count(col)==17
            send(f"series_start:{source}:3")
            assert fp.pending_count(col)==17
            col.close()
            fp.clear_series()
            col=Collection(path)
            host()
            send("resume_temp")
            assert col.decks.selected()==did and fp.series_snapshot(col,did)
            answer(17)
            assert schedule()==before and seen==set(eligible[:20])
            state,next_cards=fp.series_next(col,did)
            assert next_cards==eligible[20:]
            fp.restore_series(col,did,dict(state,day=state["day"]-1))
            assert fp.series_next(col,did) is None
            fp.restore_series(col,did,state)
            sq.mw.state="overview"
            send(f"series_next:{did}:1")
            assert not fp.pending_count(col)
            send(f"series_next:{did}:{state['anchor']}")
            assert fp.pending_count(col)==20
            answer(20)
            assert not fp.series_next(col,did)
            assert seen==set(eligible) and before==schedule()
            assert fp.get_deck_groups(col,source)==all_groups
            assert fp.cleanup_free_decks(col)==1
            assert not fp.series_snapshot(col,did)
            print("PASS 2+5+13 / 7+13, 40 scheduler answers, restart, stale token, day, original schedule and groups")
    finally:
        sq.mw=None
        col.close()
