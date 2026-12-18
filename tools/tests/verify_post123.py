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
with tempfile.TemporaryDirectory() as td:
    col=Collection(td+"/test.anki2")
    try:
        media=Path(col.media.dir())
        with patch.object(e,"_http_get_audio",return_value=(b"ID3"+b"0"*8192,".mp3")):
            audio,tier=e.download_best_audio("mañana",str(media),lang="es")
        assert audio and tier=="tts",(audio,tier)
        name=audio[7:-1]
        assert t.is_valid_local_audio(str(media/name))
        print("PASS es",name,(media/name).stat().st_size)
        model=col.models.new("Vocabulario")
        for label in ["Traducción","Palabra","Audio Ejemplo","Audio_ES","Ejemplo"]:
            col.models.add_field(model,col.models.new_field(label))
        tmpl=col.models.new_template("ES")
        tmpl.update(qfmt="{{Palabra}}",afmt="{{Traducción}}")
        col.models.add_template(model,tmpl)
        col.models.add(model)
        did=col.decks.id("General")
        n=col.new_note(model)
        n["Palabra"]="mañana"
        n["Traducción"]="明天"
        n["Audio Ejemplo"]=audio
        n["Ejemplo"]="Hasta mañana."
        col.add_note(n,did)
        cls=dr.classify_model(model)
        fields=dr.extract_note_fields(n)
        assert fields["word"]=="mañana" and fields["meaning_cn"]=="明天",fields
        assert not fields["audio_files"]
        plan=e.inspect_note_gaps(n,model,cls,str(media))
        assert "audio" in plan["gaps"],plan
        assert e.detect_note_language(col,n,did)=="es"
        assert e.apply_enrichment_to_note(n,plan,{},audio)
        assert n["Audio_ES"]==audio and n["Audio Ejemplo"]==audio
        col.update_note(n)
        note=col.get_note(n.id)
        card=note.cards()[0]
        assert lang.resolve_card_language(col,card,note,primary_text="mañana")=="es"
        fields=dr.extract_note_fields(note)
        has,af=sq._resolve_card_playable_audio(card,col,fields)
        assert not has and af==name,(has,af)
        for mode in sq._ALL_MODES:
            ui=sq.web_assets.inject_front_ui(card.question(),"mañana","","","明天","Hasta mañana.",sq.syllabifier.syllabify("mañana","es"),dict(mode=mode),sq._session_stats,lang="es",local_audio_file=af,has_card_audio_override=False)
            assert "sequoia:play_media:" in ui,mode
        assert "audio" not in (e.inspect_note_gaps(note,model,cls,str(media)) or {}).get("gaps",set())
        print("PASS attached, reopened and routed six modes")
        basic=col.new_note(col.models.by_name("Basic"))
        basic["Front"]="mañana"
        basic["Back"]="明天 "+audio
        assert dr.extract_note_fields(basic)["audio_files"]==[name]
        basic["Front"],basic["Back"]="明天","mañana"
        bplan=e.inspect_note_gaps(basic,basic.note_type(),dr.classify_model(basic.note_type()),str(media))
        assert e.apply_enrichment_to_note(basic,bplan,{},audio)
        assert audio in basic["Back"] and basic["Front"]=="明天"
        with patch.object(sq,"mw",SimpleNamespace(state="review",col=col,reviewer=SimpleNamespace(card=card,state="question"))),patch.object(sq,"save_cfg") as save,patch.object(sq,"_refresh_active_view"):
            fp.set_smart_deck(did,regular=True)
            sq._set_mode("shadow")
            assert not save.called and fp.session_mode(card)=="shadow"
            sq.on_js_message((False,None),"sequoia:smart_here",None)
            assert not save.called and fp.is_smart_card(card) and not fp.session_mode(card)
            fp.end_regular_session()
        print("PASS basic, reversed and session mode isolation")
    finally:col.close()
