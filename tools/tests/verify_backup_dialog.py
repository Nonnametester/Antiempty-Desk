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


from sequoia_spelling.backup_dialog import BackupDialog
from sequoia_spelling import snapshots as st
from types import SimpleNamespace
from aqt.taskman import TaskManager
from PyQt6.QtGui import QFontDatabase,QFont
from PyQt6.QtWidgets import QFileDialog
for ff in ['msyh.ttc','msyhbd.ttc','segoeui.ttf','segoeuib.ttf','arial.ttf']:
    QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+ff)
app.setFont(QFont("Microsoft YaHei UI",10))
with tempfile.TemporaryDirectory() as folder:
    base=Path(folder)
    profile=base/"Test"
    profile.mkdir()
    col=Collection(str(profile/st.DB))
    (profile/"backups").mkdir()
    host=QMainWindow()
    host.pm=SimpleNamespace(profileFolder=lambda:str(profile),backupFolder=lambda:str(profile/"backups"))
    host.col=col
    import weakref
    host.weakref=weakref.ref(host)
    host.taskman=TaskManager(host)
    def wait_idle():
        limit=time.monotonic()+10
        while dlg.busy and time.monotonic()<limit:
            app.processEvents()
            time.sleep(.005)
        assert not dlg.busy, dlg.status.text()
    try:
        for night in (False,True):
            for lang in "zh_CN zh_TW en_US de_DE ru_RU ja_JP ko_KR fr_FR es_ES ar_SA".split():
                i18n.set_lang(lang)
                with patch.object(theme,"is_night_mode",return_value=night):
                    dlg=BackupDialog(None,host,sq.get_cfg())
                    dlg.show()
                    app.processEvents()
                    assert dlg.width()<=620,(lang,dlg.width())
                    for btn in dlg.findChildren(QPushButton):
                        if btn.isVisible():
                            assert btn.width()>=btn.fontMetrics().horizontalAdvance(btn.text()),(lang,btn.text())
                    if lang in ("zh_CN","de_DE","ar_SA"):
                        dlg.grab().save(str(root/f"backup_{lang}_{night}.png"))
                    if lang=="zh_CN" and not night:
                        with patch.object(QFileDialog,"getExistingDirectory",return_value=folder):
                            dlg.create_btn.click()
                            wait_idle()
                            print("created",dlg.status.text())
                            assert "已创建" in dlg.status.text() and "校验通过" in dlg.status.text()
                            path=next(base.glob("*.aedbackup"))
                            with patch.object(QFileDialog,"getOpenFileName",return_value=(str(path),"")):
                                dlg.inspect_btn.click()
                                wait_idle()
                                app.processEvents()
                                assert dlg.restore_btn.isVisible() and not dlg.busy
                                assert dlg.status.text().startswith("校验通过")
                                dlg.grab().save(str(root/"backup_verify.png"))
                                dlg.restore_btn.click()
                                wait_idle()
                                assert "已恢复" in dlg.status.text() and "校验通过" in dlg.status.text()
                                assert len(list(base.glob('Antiempty-*/collection.anki2')))==1
                            assert not dlg.restore_btn.isVisible()
                        dlg.quick_btn.click()
                        wait_idle()
                        assert list((profile/"backups").glob("*.colpkg")),dlg.status.text()
                        with patch.object(QFileDialog,"getOpenFileName",return_value=(str(path),"")):
                            dlg.inspect_btn.click()
                            dlg.close()
                            assert dlg.isVisible() and dlg.cancelled.is_set()
                            wait_idle()
                        assert not dlg.restore_btn.isVisible(),dlg.status.text()
                    dlg.close()
                    dlg.deleteLater()
                    app.processEvents()
        print('PASS dialog, ten languages, two themes, worker round trip and close guard')
    finally:
        col.close()
