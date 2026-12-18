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


from sequoia_spelling import browser_ui as ui
from types import SimpleNamespace
from aqt.qt import QComboBox
with tempfile.TemporaryDirectory() as folder:
    col=Collection(str(Path(folder)/"collection.anki2"))
    try:
        did=col.decks.id("English")
        sub=col.decks.id("English::Practice")
        fr=col.decks.id("French")
        def add(term,deck=did,kind='Basic'):
            note=col.new_note(col.models.by_name(kind))
            note["Front"]=term
            note["Back"]="test"
            col.add_note(note,deck)
            return note
        first=add("<b>Café</b> /kafe/")
        second=add("CAFE\u0301",sub)
        other=add("café",fr)
        add("cafe")
        add("unique",did,'Basic (and reversed card)')
        add('Maße')
        add('Masse')
        decks=[dict(id=did,name="English",lang="en"),dict(id=fr,name="French",lang="fr")]
        rows=ui._duplicate_batches(col,decks,2)
        try:
            while True:next(rows)
        except StopIteration as done:
            pairs=done.value
        print(pairs)
        assert len(pairs)==1 and len(pairs[0][1])==2
        assert col.find_cards("cid:0")==[]
        host=QMainWindow()
        box=QComboBox(host)
        box.setEditable(True)
        host.form=SimpleNamespace(searchEdit=box)
        host.col=col
        queries=[]
        host.search_for=queries.append
        with patch.object(fp,'list_practice_decks',return_value=decks):
            ui.attach_browser_enhancements(host)
        app.processEvents()
        bar=host._sq_bar
        deck=bar['deck_combo']
        groups=bar['group_combo']
        def select_dupes():
            deck.setCurrentIndex(deck.findData(-1))
            deck.activated.emit(deck.currentIndex())
        def pump():
            for _ in range(25):
                app.processEvents()
                time.sleep(.004)
        select_dupes()
        pump()
        assert groups.isEnabled() and groups.count()==1
        assert set(col.find_cards(queries[-1]))=={first.cards()[0].id,second.cards()[0].id}
        select_dupes()
        box.lineEdit().textEdited.emit("new")
        prev=len(queries)
        pump()
        assert deck.currentData()==0 and len(queries)==prev
        select_dupes()
        bar['studied_btn'].click()
        pump()
        assert queries[-1]=="-is:new" and deck.currentData()==0
        col.remove_notes([second.id])
        select_dupes()
        pump()
        assert not groups.isEnabled() and queries[-1]=="cid:0"
        print("PASS distinct notes, Unicode, accents, sibling cards, deck languages, empty, cancellation and filters")
        host.close()
    finally:
        col.close()
