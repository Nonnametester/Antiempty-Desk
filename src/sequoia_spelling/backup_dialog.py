"""Backup dialog. Only the collection worker touches files and the collection backend."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from threading import Event
from zipfile import BadZipFile
from aqt.qt import (QDialog, QFileDialog, QHBoxLayout, QLabel, QProgressBar, QPushButton,
                    Qt, QVBoxLayout, qconnect)
if __package__:
    from . import desk_log as diag
    from . import app_theme, i18n, snapshots
else:
    import desk_log as diag
    import app_theme
    import i18n
    import snapshots


class BackupDialog(QDialog):
    def __init__(self, parent, host, cfg):
        super().__init__(parent)
        self.host = host
        self.cfg = dict(cfg)
        self.profile = Path(host.pm.profileFolder()).resolve()
        self.collection = host.col
        self.archive = None
        self.busy = False
        self.cancelled = Event()
        self.setWindowTitle(i18n.tr("snap_title"))
        if i18n.is_rtl():
            self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        app_theme.apply_dialog_theme(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(10)

        def label(key, style):
            widget = QLabel(i18n.tr(key) if key else "", self)
            widget.setTextFormat(Qt.TextFormat.PlainText)
            widget.setWordWrap(True)
            widget.setObjectName(style)
            layout.addWidget(widget)
            return widget

        def button(key, callback, primary=False):
            widget = QPushButton(app_theme.qt_text(i18n.tr(key)), self)
            widget.setObjectName("sqPrimaryBtn" if primary else "sqGhostBtn")
            widget.setAutoDefault(False)
            qconnect(widget.clicked, callback)
            return widget

        label("snap_title", "sqDlgTitle")
        label("snap_intro", "sqDlgSub")
        self.create_btn = button("snap_create", self.create, True)
        layout.addWidget(self.create_btn)
        self.inspect_btn = button("snap_inspect", self.inspect)
        layout.addWidget(self.inspect_btn)
        label("snap_safe", "sqDlgSub")
        self.progress = QProgressBar(self)
        self.progress.setRange(0, 0)
        self.progress.setMaximumHeight(5)
        self.progress.hide()
        layout.addWidget(self.progress)
        self.status = label("", "sqSecTitle")
        self.status.hide()
        self.path_label = label("", "sqDlgSub")
        self.path_label.hide()
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.restore_btn = button("snap_restore", self.restore)
        layout.addWidget(self.restore_btn)
        self.restore_btn.hide()
        row = QHBoxLayout()
        self.quick_btn = button("tool_backup_now", self.quick)
        row.addWidget(self.quick_btn)
        row.addStretch(1)
        self.close_btn = button("common_close", self.reject)
        row.addWidget(self.close_btn)
        layout.addLayout(row)
        self.resize(520, self.sizeHint().height())

    def reject(self):
        if self.busy:
            self.cancelled.set()
            self.close_btn.setEnabled(False)
        else:
            super().reject()

    def closeEvent(self, event):
        if self.busy:
            self.reject()
            event.ignore()
        else:
            super().closeEvent(event)

    def _set_busy(self, busy):
        self.busy = busy
        self.progress.setVisible(busy)
        for button in (self.create_btn, self.inspect_btn, self.quick_btn):
            button.setEnabled(not busy)
        self.close_btn.setText(app_theme.qt_text(i18n.tr("common_cancel" if busy else "common_close")))
        self.close_btn.setEnabled(True)
        self.restore_btn.setVisible(not busy and self.archive is not None)

    def _start(self, task, path=None, *, verify=False, quick=False, restoring=False):
        if self.busy:
            return
        if self.host.col is not self.collection or Path(self.host.pm.profileFolder()).resolve() != self.profile:
            self.status.show()
            self.status.setText(i18n.tr("snap_changed"))
            return
        self.archive = None
        self.cancelled.clear()
        self.status.show()
        self.path_label.hide()
        self.status.setText(i18n.tr("snap_work"))
        self._set_busy(True)
        if quick:
            self.close_btn.setEnabled(False)

        @diag.bound
        def done(future):
            display_path = False
            try:
                info = future.result()
                if quick:
                    text = i18n.tr("bak_done_toast" if info else "snap_unchanged")
                else:
                    text = i18n.tr("snap_ok", n=info["media"], r=info["notes"],
                                   size=f'{info["size"]/1048576:.2f}')
                    display_path = True
                    if verify:
                        self.archive = path
                    else:
                        message = i18n.tr("snap_restored") if restoring else i18n.tr("snap_created")
                        text = message + "\n" + text
            except snapshots.SnapshotError as err:
                if str(err) != "snap_cancelled":
                    diag.warn("backup.operation")
                key = str(err)
                if key == "snap_exists":
                    key = "snap_location"
                text = i18n.tr(key if key in ("snap_invalid", "snap_space", "snap_location",
                                                "snap_changed", "snap_cancelled") else "snap_error")
            except (BadZipFile, ValueError, KeyError):
                diag.warn("backup.invalid")
                text = i18n.tr("snap_invalid")
            except Exception:
                diag.warn("backup.worker", error=True)
                text = i18n.tr("snap_error")
            try:
                self._set_busy(False)
                self.status.setText(text)
                if display_path:
                    fm = self.path_label.fontMetrics()
                    self.path_label.setText(fm.elidedText(str(path), Qt.TextElideMode.ElideMiddle,
                                                         max(260, self.width()-60)))
                    self.path_label.setToolTip(str(path))
                    self.path_label.show()
                self.resize(self.width(), self.sizeHint().height())
            except RuntimeError:
                pass  # Host shutdown destroyed the dialog.

        try:
            self.host.taskman.run_in_background(task, done, uses_collection=True)
        except Exception:
            diag.warn("backup.dispatch", error=True)
            self._set_busy(False)
            self.status.setText(i18n.tr("snap_error"))

    def _tick(self):
        if self.cancelled.is_set():
            raise snapshots.SnapshotError("snap_cancelled")

    def quick(self):
        folder = self.host.pm.backupFolder()
        col = self.collection
        self._start(lambda: col.create_backup(backup_folder=folder, force=True, wait_for_completion=True),
                    quick=True)

    def create(self):
        folder = QFileDialog.getExistingDirectory(self, i18n.tr("snap_create"))
        if folder:
            path = Path(folder) / datetime.now().strftime("Antiempty-%Y%m%d-%H%M%S.aedbackup")
            self._start(lambda: snapshots.create(self.collection, self.profile, path, self.cfg, self._tick), path)

    def inspect(self):
        filename, _ = QFileDialog.getOpenFileName(self, i18n.tr("snap_inspect"), "", "Antiempty Desk (*.aedbackup)")
        if filename:
            path = Path(filename)
            self._start(lambda: snapshots.inspect_archive(path, self._tick), path, verify=True)

    def restore(self):
        source = self.archive
        if source is None:
            return
        folder = QFileDialog.getExistingDirectory(self, i18n.tr("snap_restore"))
        if folder:
            target = Path(folder) / datetime.now().strftime("Antiempty-%Y%m%d-%H%M%S")
            self._start(lambda: snapshots.restore_copy(source, target, self.profile, self._tick), target, restoring=True)
