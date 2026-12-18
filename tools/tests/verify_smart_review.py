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
from aqt.reviewer import Reviewer
p=sq.proficiency
with tempfile.TemporaryDirectory() as td:
    col=Collection(td+'/review.anki2')
    try:
        home=int(col.decks.id("English"))
        child=int(col.decks.id("English::First"))
        ids=[]
        for j in range(66):
            n=col.new_note(col.models.by_name("Basic"))
            n["Front"]="podcast"+str(j)
            n["Back"]="测试"
            col.add_note(n,child)
            ids.append(int(n.cards()[0].id))

        assert fp.smart_daily_target(col, home)==home
        sq._picker_state.update(deck_id=home)
        sq.mw=SimpleNamespace(col=col,state="deckBrowser")
        with patch.object(sq,"_start_deck_review") as start:
            sq._smart_start()
            start.assert_called_once_with(home)
            assert fp.is_smart_card(col.get_card(ids[0]))
            fp.end_regular_session()
            assert not fp.is_smart_card(col.get_card(ids[0]))
        with patch.object(sq,'save_cfg') as save,patch.object(sq,'_refresh_active_view'),patch.object(sq,'_start_deck_review') as start:
            sq.on_js_message((False,None),'sequoia:choose_smart',None)
            assert save.call_args.args[0]['smart_enabled']
            assert not start.called
            sq.on_js_message((False,None),'sequoia:start_today_study',None)
            start.assert_called_once_with(home)
            fp.end_regular_session()
        sq.mw.pm=SimpleNamespace(profileFolder=lambda:td)
        sq._remember_session(home)
        assert sq._resume_daily(col)==home
        with patch.object(sq, "_read_session",return_value={"deck":home,"day":-1}):
            assert not sq._resume_daily(col)
        with patch.object(p,'load_proficiency',return_value={'words':{}}):
            assert {p.practice_mode("word", SimpleNamespace(id=i), "en", True, mixed=True) for i in range(3)}=={'shadow','off','syllable'}
            assert {p.practice_mode("word", SimpleNamespace(id=i), "en", False, mixed=True) for i in range(3)}=={'shadow','off'}
        for minutes in [5,20,60]:
            cfg=dict(plan_daily_mins=minutes)
            num=fp.practice_budget(p.get_plan_profile(cfg),0)
            assert 5<=num<=60
            assert fp.practice_budget(p.get_plan_profile(cfg),100)<=num
            with patch.object(p,'weak_practice_cards',side_effect=lambda col,cids,n:ids[-n:]):
                did,count=fp.smart_extra(col,home,cfg)
            assert count==num,(minutes,count,num)
            assert not col.decks.get(did)['resched']
            assert col.get_card(ids[-1]).did==did
            fp.set_smart_deck(did,mixed=True)
            sq._remember_session(did)
            fp.set_smart_deck()
            sq._restore_extra(did)
            assert fp.smart_for_deck(did) and fp.mixed_session()
            fp.set_smart_deck()
            fp.set_session_mode(did,"blind")
            sq._remember_session(did)
            fp.set_smart_deck()
            sq._restore_extra(did)
            assert fp.saved_mode(did)=="blind" and not fp.saved_mode(home)
            assert fp.smart_extra(col,home,cfg)==(0,0)
            assert col.decks.card_count(did,include_subdecks=False)==num
            fp.cleanup_free_decks(col)
            assert all(col.get_card(cid).did==child for cid in ids)
        sq.mw=None
        print('PASS smart selection, planned size, resume, protection and subdecks')
    finally:
        col.close()
for lang in 'zh_CN zh_TW en_US de_DE fr_FR ru_RU ja_JP ko_KR es_ES ar_SA'.split():
    i18n.set_lang(lang)
    hero=theme.render_hero_home_panel(sq.get_cfg(),total_due=8)
    assert hero.count("sequoia:choose_smart")==1 and "sequoia:smart_plan" not in hero
    assert "sequoia:start_today_study" in hero and "sq-one-click" not in hero
    for mode in ('syllable','blind','off','shadow','listen'):
        html=sq.web_assets.inject_front_ui('podcast','podcast','','','播客','',sq.syllabifier.syllabify('podcast'),dict(mode=mode),sq._session_stats)
        assert html.count("sequoia:smart_here")==1
        assert "<select " not in html and html.count("sequoia:family:")==2
        assert 'mode_shadow_' not in html
print("PASS ten UI languages x five renderers")
assert 'id="ansbut"' in str(Reviewer._showAnswerButton.__code__.co_consts)
assert 'id=innertable' in str(Reviewer._bottomHTML.__code__.co_consts)
print("PASS runtime hooks")

from aqt.qt import QMenu
win=QMainWindow()
win.state="deckBrowser"
sq.mw=win
for pair in (("syllable","blind"),("off","listen")):
    with patch.object(QMenu,"exec",lambda self,pos:self.actions()[1]),patch.object(sq,"_set_mode") as apply:
        sq._mode_popup(pair)
        apply.assert_called_once_with(pair[1])
sq.mw=None
print("PASS themed popup dispatch")
