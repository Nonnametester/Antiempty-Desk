"""Read-only deck diagnostics. Repairs use the existing preview and commit path."""
import re
if __package__:
    from . import languages
else:
    import languages


def conflict(name, fields, selected):
    field = languages.detect_hint_language(fields.get("target_field", ""))
    deck = languages.detect_hint_language(name.split("::")[-1])
    return any(hint and hint != selected for hint in (field, deck))


def referenced_fields(model):
    result = set()
    for template in model.get("tmpls", ()):
        for side in ("qfmt", "afmt"):
            for token in re.findall(r"{{([^{}]+)}}", template.get(side, "")):
                token = token.strip()
                if not token.startswith(("#", "^", "/")):
                    result.add(token.split(":")[-1].strip())
    return result


def referenced(note, fields, names):
    return any(name in note and any(filename in note[name] for filename in fields["audio_files"])
               for name in names)


def details(parent, report):
    from aqt.qt import (QDialog, QComboBox, QVBoxLayout, QHBoxLayout, QPushButton,
                        QPlainTextEdit, QLabel, QLineEdit, Qt)
    from . import app_theme, i18n
    tr = i18n.tr
    win = QDialog(parent)
    if i18n.is_rtl():
        win.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    win.setWindowTitle(tr("health_title"))
    app_theme.apply_dialog_theme(win)
    win.resize(540, 430)
    layout = QVBoxLayout(win)
    category = QComboBox(win)
    for key in ("failed", "invalid", "missing", "language", "fields", "template"):
        if report.get(key):
            category.addItem(f'{tr("health_"+key)} · {len(report[key])}', key)
    layout.addWidget(category)
    search = QLineEdit(win)
    search.setPlaceholderText(tr("health_filter"))
    search.setClearButtonEnabled(True)
    layout.addWidget(search)
    view = QPlainTextEdit(win)
    view.setReadOnly(True)
    layout.addWidget(view)
    row = QHBoxLayout()
    layout.addLayout(row)
    def button(label, action, style="sqGhostBtn"):
        btn = QPushButton(app_theme.qt_text(label), win)
        btn.setObjectName(style)
        btn.setAutoDefault(False)
        btn.clicked.connect(action)
        row.addWidget(btn)
        return btn
    prev = button("‹", lambda: show(page-1))
    counter = QLabel(win)
    row.addWidget(counter)
    nxt = button("›", lambda: show(page+1))
    row.addStretch()
    button(tr("common_close"), win.reject)
    repair = button(tr("health_repair"), win.accept, "sqPrimaryBtn")
    page = 0
    rows = []
    def refresh():
        nonlocal rows
        term = search.text().strip().casefold()
        source = report[category.currentData()]
        rows = [r for r in source if term in f"{r[1]} {r[2]} {r[0]}".casefold()] if term else source
        repair.setText(app_theme.qt_text(tr("health_matches" if term else "health_repair")) + f" · {len(rows)}")
        repair.setEnabled(bool(rows))
        show(0)

    def show(index):
        nonlocal page
        page = index
        key = category.currentData()
        for widget in (prev, counter, nxt):
            widget.setVisible(len(rows) > 100)
        prev.setEnabled(index > 0)
        nxt.setEnabled((index+1)*100 < len(rows))
        counter.setText(f"{index+1} / {(len(rows)+99)//100}")
        repair.setVisible(key in ("missing", "invalid", "failed"))
        view.setPlainText("\n".join(f"{word}   {lang or '—'}   ·   {nid}"
                                   for nid, word, lang in rows[index*100:index*100+100]))
    category.currentIndexChanged.connect(lambda _: refresh())
    search.textChanged.connect(lambda _: refresh())
    refresh()
    app_theme._polish_input_controls(win, app_theme.is_night_mode())
    try:
        if win.exec() and category.currentData() in ("missing", "invalid", "failed"):
            return {row[0] for row in rows}
        return set()
    finally:
        win.deleteLater()
