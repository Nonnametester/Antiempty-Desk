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

        for d in [child,other]:
            n=col.new_note(model)
            n['Front']=str(d)
            if d==child:n.tags=['oops']
            col.add_note(n,d)
        cid=col.find_cards('tag:oops')[0]
        c=col.get_card(cid)
        c.type=2
        c.queue=2
        c.due=col.sched.today+2
        c.ivl=5
        col.update_card(c)
        col.sched.suspend_cards([cid])
        col.decks.select(child)
        assert fp.find_next_due_deck(col)[0]==1
        assert i18n.tr("fin_badge") not in theme.render_finished_overview("English::Words",False,local_only=True)
        assert not col.find_cards(fp.mistake_query("oops"))
        assert fp.group_page(col,child,1)[0][0]["available"]==0
        assert fp.start_group_by_index(col,child,1)==(0,0)
        c=col.get_card(cid)
        c.type=1
        c.queue=3
        c.due=col.sched.today+2
        col.update_card(c)
        assert fp.ahead_preview(col)[0]==0
        for i in range(25):
            n=col.new_note(model)
            n['Front']='review'+str(i)
            col.add_note(n,other)
            c=n.cards()[0]
            c.type=c.queue=2
            c.due=col.sched.today+2
            c.ivl=7
            col.update_card(c)
        assert fp.ahead_preview(col)==(20,3)
        assert fp.start_review_ahead(col,None,3)[1]==20
        assert 'retry_home' in theme.render_hero_home_panel({},total_due=-1)
        print("PASS queue filters, local completion, blocked group, daily failure and 20 cap")
        fp.cleanup_free_decks(col)
        short=fp.five_minute_cards(col,other)
        assert len(short)==17 and not fp.five_minute_cards(col,child)
        r=sq.PracticeRound()
        for ix,key in enumerate(["drop","swap","drop","sub"]):
            r.problem=key
            r.rate(other,"blind",2,True,"corrected",short[ix])
        r.rate(other,"shadow",3,True,"pass",short[0])
        r.rate(other,"blind",3,True,"pass",short[2])
        col.sched.suspend_cards([short[3]])
        assert fp.round_retries(col,r,other)=={"all":short[:2],"drop":short[:1],"swap":short[1:2]}
        assert short[3] not in fp.five_minute_cards(col,other)
        assert fp.round_retries(col,r,child)=={"all":[]}
        col.decks.select(other)
        mw=SimpleNamespace(state="overview",col=col)
        def schedule():
            return col.db.all("select id,did,odid,type,queue,due,ivl,reps,lapses,factor from cards order by id")
        before=schedule()
        with patch.object(sq,"mw",mw),patch.object(sq,"_round",r),patch.object(sq,"_start_configured_extra") as start,patch.object(sq,"_toast"):
            def send(cmd):
                sq.on_js_message((False,None),"sequoia:"+cmd,None)
            send(f"retry_round:{child}:drop")
            send(f"short_review:{child}")
            assert not start.called
            send(f"retry_round:{other}:drop")
            assert start.called and col.find_cards("deck:filtered")==short[:1]
            send(f"short_review:{other}")
            assert start.call_count==1
            fp.cleanup_free_decks(col)
            col.decks.select(other)
            selected=fp.five_minute_cards(col,other)
            send(f"short_review:{other}")
            assert start.call_count==2 and set(col.find_cards("deck:filtered"))==set(selected)
            col.decks.select(start.call_args.args[0])
            for i in range(len(selected)):
                card=col.sched.getCard()
                assert card and card.id in selected
                col.sched.answerCard(card,4)
            fp.cleanup_free_decks(col)
            assert before==schedule()
        print("PASS drill routing, pending guard, stale source, 17 answers and original schedule")
        from sequoia_spelling import proficiency as p
        with patch.object(p,'_active_proficiency_path',return_value=td+'/memory.json'):
            p.record_study_event('gift','blind','pass',lang='en')
            p.record_study_event('Gift','blind','fail',lang='de',error_kind="swap")
            p.record_quiz_batch([dict(item=dict(word="Gift",lang="de"),qtype="dictation",outcome="wrong")])
            p._cache_data=None
            data=p.load_proficiency()
            assert data["words"]["gift"]["obs_s"]==1 and data["words"][p._word_key("gift","de")]["obs_s"]==2
            assert 'last_error' not in data["words"]["gift"]
            fresh=SimpleNamespace(reps=0,type=0)
            def first(lang="en",audio=True,**cfg):
                return p.practice_mode("word",fresh,lang,audio,cfg=dict(_introduce=True,**cfg))
            for i in range(15):p.record_study_event("echo","blind","pass")
            assert first()=="shadow"
            for i in range(18):p.record_study_event('car'+chr(i+97),"blind","pass")
            assert first()=="blind" and first("de")=="shadow" and first(audio=False)=="off"
            assert first(_lighter=True)==first(smart_guided=True)=="shadow"
            assert first(smart_focus=True)=="syllable"
            assert p.practice_mode("extraordinary",fresh,"en",True,cfg={"_introduce":True})=="shadow"
            rec=dict(obs_s=4,s=91,ts_s=time.time())
            p._apply_axis_delta(rec,"s",12,7,.154,soft_cap=65)
            assert rec["s"]==91
            for i in range(30):p.record_study_event("weakness"+chr(97+i),"blind","fail")
            p._cache_data=None
            assert first()=="syllable" and not p._task_ready(p.load_proficiency(),"en","blind")
            assert p._task_ready(p.load_proficiency(),"de","blind")
            print("PASS separate languages, quiz, saved history, new-word bands, repeated drills, preferences")
        scope=col.decks.id("Explore")
        for i in range(90):
            n=col.new_note(model)
            n["Front"]="trial"+str(i)
            col.add_note(n,scope)
        ids=[g["cids"] for g in fp.get_deck_groups(col,scope)]
        before=col.db.all("select id,did,queue,due,reps,ivl from cards order by id")
        with patch.object(fp,"start_group_practice",return_value=(1,20)) as start,patch.object(fp,"practice_budget",return_value=20):
            fp.smart_extra(col,scope,{})
            assert start.call_args.args[1]==ids[0]
            fp.smart_extra(col,scope,{"smart_explore":True})
            assert start.call_args.args[1]==ids[0][:-1]+ids[3][:1] and not start.call_args.kwargs["reschedule"]
            fp.smart_extra(col,scope,{"smart_single_group":True,"smart_explore":True})
            assert start.call_args.args[1]==ids[0] and not start.call_args.kwargs["shuffle"]
        assert before==col.db.all("select id,did,queue,due,reps,ivl from cards order by id")
        sets=[{"cids":g} for g in ids]
        allowed=set(sum(ids,[]))
        assert fp._active_group(sets,allowed,allowed,set(ids[0]))==1
        assert fp._extra_candidates(sets,0,allowed,allowed,set(ids[0]),[-1],3,False)==ids[1][:3]
        assert fp._extra_candidates([],0,set(),set(),set(),[1],10,True)==[]
        print("PASS opt-in exploration, scope and scheduling")
    finally:col.close()

import random
r=random.Random(124)
for _ in range(5000):
    groups=[dict(cids=r.choices(range(1,120),k=r.randrange(30))) for i in range(r.randrange(1,14))]
    first=r.randrange(len(groups))
    allowed,studied,recent=[set(r.sample(range(1,120),r.randrange(120))) for i in range(3)]
    limit=r.randrange(1,61)
    weak=r.choices(range(1,120),k=limit*2//3)
    res=fp._extra_candidates(groups,first,allowed,studied,recent,weak,limit,r.choice([True,False]))
    pool=allowed.intersection(weak+[cid for g in groups for cid in g['cids']])
    assert len(set(res))==len(res)==min(len(pool),limit) and set(res)<=pool
    assert allowed.intersection(weak)<=set(res)
print("PASS 5000 scoped cases, weak priority, capacity and uniqueness")
col=Mock()
col.decks.is_filtered.return_value=False
col.decks.children.return_value=[('sub',42)]
for times,n in [([],17),([1200]*7,17),([1200]*8,30),([10000]*8,25),([28000]*9,10),([60000]*60,4),([10000]*9+[60000],25)]:
    col.db.list.side_effect=[times,[1]]
    assert fp.five_minute_cards(col,22)==[1]
    assert col.db.list.call_args.args[1:]==(22,42,n)
print("PASS 7 duration boundaries")

import json
from sequoia_spelling import proficiency as prof
with tempfile.TemporaryDirectory() as td:
    path=Path(td)/'profile.json'
    path.write_text(json.dumps(dict(words={"safe":{"s":90}},attempts={"en":{"short":[]}},task_history={"en":{"blind":{"old":"false"}}},language_cal={"en":{"s":999}})),encoding='utf8')
    with patch.object(prof,'_active_proficiency_path',return_value=str(path)):
        recovered=prof.load_proficiency()
        assert recovered['words']['safe']['s']==90
        assert prof._first_task(recovered,'en','set',True,{})=='shadow'
        assert recovered['task_history']['en']['blind']=={}
        assert recovered['language_cal']['en']=={}
    print("PASS malformed optional evidence preserves mastery")

from types import SimpleNamespace
with tempfile.TemporaryDirectory() as td, patch.object(prof,'_active_proficiency_path',return_value=str(Path(td)/'local.json')):
    for i in range(10):
        word='sun'+chr(97+i)
        for when, did, result in [(100000,10,'pass'),(110000,20,'pass'),(186400,10,'fail'),(186410,10,'pass')]:
            with patch.object(prof.time,'time',return_value=when):
                store=prof.record_study_event(word,'blind',result,card=SimpleNamespace(did=did))
    assert prof._retention_adjustment(store,'en','sun')<-.1
    assert prof._retention_adjustment(store,'es','sun')==0
    assert prof._local_record(store['words']['suna'],10)['obs_s']==3
    assert prof._local_record(store['words']['suna'],20)['obs_s']==1
    assert not prof._local_record(store['words']['suna'],30)
    prof._cache_data=None
    assert prof.load_proficiency()['delayed']==store['delayed']
    print('PASS scoped homographs and delayed recall')
