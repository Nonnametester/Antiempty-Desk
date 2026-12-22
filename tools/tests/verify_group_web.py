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
qt=runtime/'PyQt6'/'Qt6'
os.environ.update(QTWEBENGINEPROCESS_PATH=str(qt/'bin'/'QtWebEngineProcess.exe'),QTWEBENGINE_RESOURCES_PATH=str(qt/'resources'),QTWEBENGINE_LOCALES_PATH=str(qt/'translations'/'qtwebengine_locales'),QTWEBENGINE_CHROMIUM_FLAGS="--disable-gpu")
from aqt.qt import QApplication,QMainWindow,QDialog,QEvent,Qt,QLabel,QPushButton,QScrollArea
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtCore import QEventLoop,QTimer
app=QApplication(["preview"])
import sequoia_spelling as sq
from sequoia_spelling import app_theme as theme,i18n,free_practice as fp,quick_add,updater
from anki.collection import Collection

from PyQt6.QtGui import QFontDatabase,QFont
for ff in ['msyh.ttc','msyhbd.ttc','segoeui.ttf','segoeuib.ttf','seguiemj.ttf','arial.ttf']:
    print(ff,QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+ff))
app.setFont(QFont("Microsoft YaHei UI",10))

print('start',flush=True)
v=QWebEngineView()
print('created',flush=True)

from types import SimpleNamespace
import json
from unittest.mock import patch
def evaluate(js):
    out=[]
    loop=QEventLoop()
    def got(result):
        out.append(result)
        loop.quit()
    v.page().runJavaScript(js,got)
    QTimer.singleShot(2500,loop.quit)
    loop.exec()
    assert out,js[:60]
    return out[0]
def wait(ms=75):
    loop=QEventLoop()
    QTimer.singleShot(ms,loop.quit)
    loop.exec()
def page(markup,w=870,h=710,night=False):
    v.resize(w,h)
    v.show()
    loop=QEventLoop()
    def done(ok):
        QTimer.singleShot(100,loop.quit)
    v.loadFinished.connect(done)
    v.setHtml('<!doctype html><html class="'+('night-mode' if night else '')+'"><head><meta charset=utf-8><script>window.commands=[];function pycmd(cmd){commands.push(cmd)}</script></head><body class="card fancy"><div id="qa">'+markup+'</div></body></html>')
    QTimer.singleShot(3000,loop.quit)
    loop.exec()
    v.loadFinished.disconnect(done)
def click(selector):
    return evaluate('(()=>{commands=[];document.querySelector('+json.dumps(selector)+').click();return commands.pop()})()')
def screenshot(name):
    wait()
    v.grab().save(str(root/('next_'+name+'.png')))

def check_headers():
    raw = """<center><table><tr><th colspan=5 align=start>Колода</th>
    <th class=count>Новые</th><th class=count>Изучаемые</th><th class=count>К повторению</th>
    <th class=optscol></th></tr>
    <tr class="deck current" id="1"><td class=decktd colspan=5><a class=deck>01 四级真题核心词汇 very long deck</a></td>
    <td align=end>12345</td><td align=end>0</td><td align=end>17</td>
    <td class=opts align=center><a>…</a></td></tr></table></center>"""
    geometry = """(()=>{
      const cells=[...document.querySelectorAll("th.count,tr.deck td[align=end]")];
      const boxes=cells.map(c=>{
        let r=document.createRange();r.selectNodeContents(c);
        let a=r.getBoundingClientRect(), b=c.getBoundingClientRect();
        return [c.textContent, a.left-b.left,b.right-a.right,a.right,a.left];
      });
      let btn=document.querySelector(".sq-deck-import-btn").getBoundingClientRect();
      return [boxes,btn.left,btn.right,document.querySelector("table").getBoundingClientRect().width];
    })()"""
    for code in i18n.ALL_LANG_CODES:
        i18n.set_lang(code)
        for night in (False,True):
            body=theme.enhance_deck_browser_html(raw,()) if not night else raw
            markup=theme.DECK_BROWSER_CSS+body+theme.render_deck_enhancements_script(())
            page(markup,825,370,night)
            for width in (825,600,480,375):
                v.resize(width,370)
                wait(50)
                boxes,left,right,table=evaluate(geometry)
                assert len(boxes)==6 and table<=width,(code,width,table)
                for i,(label,start,end,x,y) in enumerate(boxes):
                    assert min(start,end)>=-0.5 and (x<=left or y>=right),(code,width,boxes)
                    if i<3:
                        assert abs(boxes[i+3][4 if i18n.is_rtl() else 3]-(y if i18n.is_rtl() else x))<2,(code,width,boxes)
                if code in ("ru_RU","ar_SA") and width in (825,375):
                    v.grab().save(str(root/f"{code}{width}{night}.png"))
            assert click(".sq-deck-import-btn")=="sequoia:import_apkg"
    i18n.set_lang("zh_CN")
    print("PASS 80 deck headers, alignment and import",flush=True)
check_headers()
from urllib.parse import unquote
from sequoia_spelling import deck_registry as dr
raw="""<center><table><tr><th colspan=5 align=start>牌组</th><th class=count>新</th><th class=count>学</th><th class=count>复</th><th class=optscol></th></tr><tr class='deck current' id='1'><td colspan=5 class=decktd><a class="deck">默认</a></td></tr></table></center>"""
for empty in (True,False):
    page(theme.DECK_BROWSER_CSS+theme.enhance_deck_browser_html(raw,(),is_empty_col=empty)+theme.render_deck_enhancements_script((),is_empty_col=empty),740,340)
    assert evaluate("document.querySelectorAll('tr.deck').length")==int(not empty)
    if empty:
        assert click(".sq-get-decks button")=="shared"
        v.grab().save(str(root/"empty.png"))
for filtered in (True,False):
    page(theme.OVERVIEW_CSS+theme.render_finished_overview("01 四级真题核心词",filtered,total=1162,studied=52,unstudied=1110,ahead_count=42,retry_count=11,next_deck=(1,2,"02 实用口语短语",7)),840,440)
    assert evaluate("!document.querySelector('details').open && document.querySelectorAll('.sq-fin-cta button').length<=3")
    if not filtered:v.grab().save(str(root/"compact.png"))
    click("details summary")
    assert click('[onclick*="open_free_picker"]')=="sequoia:open_free_picker"
    if not filtered:assert click('[onclick*="extend_current:10"]')=="sequoia:extend_current:10"
line="Great. One window seat, please."
for sep in ("<br>", " ", "</div><div>"):
    raw=line+sep+"太好了。要一个靠窗座位。[sound:line.mp3]"
    assert "太好了" in dr._strip_plain(raw)
    assert dr._spoken_line(raw,"en")==line
markup=sq.web_assets.inject_phrase_card_ui('<div class="en">One window seat, please.</div><div class="line">'+raw+'</div>',"One window seat, please.",dr._spoken_line(raw,"en"),True)
page(markup,780,420)
assert unquote(click(".line .sq-tts-btn"))=="sequoia:speak_sentence:en:"+line
wait(250)
assert evaluate("commands.length")==0  # click() already popped the expected command
for mode in ("listen","off"):
    for auto in (True, False):
        page(sq.web_assets.inject_phrase_card_ui("demo","Hello.","",False,mode=mode,autoplay=auto))
        wait(250)
        assert evaluate("commands.length")==int(auto),(mode,auto,evaluate("commands"))
print("PASS empty deck, compact actions and exact example TTS",flush=True)
with tempfile.TemporaryDirectory() as t:
    c=Collection(t+'/web.anki2')
    try:
        from anki.collection import AddNoteRequest
        req=[]
        did=c.decks.id("English")
        alt=c.decks.id("Deutsch")
        words="strategy podcast prepare obstacle unity cultivate precise observe preserve revise follow adapt remove language structure plan explore victory understand welcome".split()
        for i in range(603):
            n=c.new_note(c.models.by_name("Basic"))
            n['Front']=words[(i//20+i)%len(words)] if i<600 else "Deutsch"
            n["Back"]="释义"
            req.append(AddNoteRequest(note=n,deck_id=did if i<600 else alt))
        c.add_notes(req)
        decks=[dict(id=did,short_name="英语核心词汇"),dict(id=alt,short_name="Deutsch")]
        for code,night,width in [('zh_CN',False,900),('de_DE',True,570),('ar_SA',True,410),('en_US',False,720)]:
            i18n.set_lang(code)
            hero=theme.render_hero_home_panel(sq.get_cfg(),total_due=20,picker_decks=decks,active_picker_did=did)
            page(theme.DECK_BROWSER_CSS+hero,width,725,night)
            sq.mw=SimpleNamespace(state='deckBrowser',web=SimpleNamespace(eval=evaluate),col=c)
            cmd=click('#sq-group-toggle')
            assert cmd==f'sequoia:group_page:{did}:0',cmd
            sq.on_js_message((False,None),cmd,None)
            assert evaluate('document.querySelectorAll(".sq-group-tile").length')==9
            screenshot('groups_'+code)
            evaluate('document.querySelector(".sq-page-nav button:last-child").focus()')
            cmd=click('.sq-page-nav button:last-child')
            assert cmd==f'sequoia:group_page:{did}:2',cmd
            sq.on_js_message((False,None),cmd,None)
            assert click('.sq-group-tile')==f'sequoia:start_group:{did}:10'
            assert evaluate('document.activeElement.matches(".sq-page-nav button:last-child")')
            def jump(value,key="Enter"):
                return evaluate("""(()=>{commands=[];const input=document.querySelector('.sq-page-number');input.focus();input.value="%s";input.dispatchEvent(new KeyboardEvent("keydown",{key:"%s",bubbles:true,cancelable:true}));return commands.pop()})()"""%(value,key))
            assert jump('99') is None
            assert jump('3','Escape') is None
            cmd=jump('٤' if code=="ar_SA" else '4')
            assert cmd==f'sequoia:group_page:{did}:4',cmd
            sq.on_js_message((False,None),cmd,None)
            assert evaluate('document.activeElement.matches(".sq-page-number")')
            assert click('.sq-group-tile')==f'sequoia:start_group:{did}:28'
            assert evaluate("document.querySelector('#sq-series').getBoundingClientRect().width>0")
            click('#sq-series')
            assert click('.sq-group-tile')==f'sequoia:series_start:{did}:28'
            if code in ("zh_CN","ar_SA"):
                v.grab().save(str(root/f'series_{code}.png'))
            cmd=click('.sq-gd-deck:last-child')
            sq.on_js_message((False,None),cmd,None)
            assert evaluate("!document.querySelector('#sq-series').checked && document.querySelector('#sq-series').getBoundingClientRect().width===0")
            assert click('.sq-group-tile')==f'sequoia:start_group:{alt}:1'
            assert evaluate('document.querySelector(".sq-gt-prev").textContent.includes("Deutsch")')
            html=theme.render_finished_overview("English",True,series=(123,456,7),retry_count=3)
            page(theme.OVERVIEW_CSS+html,width,440,night)
            assert click('.sq-fin-btn.primary')=="sequoia:series_next:123:456"
            if code=="zh_CN":
                v.grab().save(str(root/"series_done.png"))
            print(code,'group page and switches OK')
            sq.mw=None
        i18n.set_lang('zh_CN')
        n=c.get_note(req[0].note.id)
        card=n.cards()[0]
        sq.mw=SimpleNamespace(state="review",reviewer=SimpleNamespace(card=card,state="question"),col=c)
        for mode in ['syllable','blind','listen','shadow','off']:
            cfg=sq.get_cfg()
            cfg['mode']=mode
            with patch.object(sq,'get_cfg',return_value=cfg):
                markup=sq.on_card_will_show("strategy",card,"reviewQuestion")
                assert '{event}' not in markup
                page(markup,830,675)
                assert evaluate('document.querySelectorAll(".sq-seg button").length')==5
                if mode=='blind':
                    evaluate('''(()=>{const i=document.querySelector('#typeans');i.value="strtegy";i.dispatchEvent(new KeyboardEvent("keydown",{key:"Enter",bubbles:true}));})()''')
                    print('blind feedback',evaluate('commands'))
                    assert any(':mark_mistake:' in x for x in evaluate('commands'))
                    screenshot("correct")
                if mode=='listen':
                    assert f'sequoia:question:{sq._question_epoch}:ans' in markup
                if mode=='syllable':
                    screenshot('study')
            print('PASS',mode)
    finally:
        sq.mw=None
        c.close()

from aqt.reviewer import Reviewer
bar=Reviewer._bottomHTML.__code__.co_consts[1]%dict(editkey="E",edit="编辑",morekey="M",more="更多",downArrow="▼",time=0)
question='<table><tr><td class=stat2><button id=ansbut onclick="pycmd(\'ans\')">显示答案<span class=stattxt><span class=new-count><u>20</u></span> + <span class=learn-count>0</span> + <span class=review-count>24</span></span></button></td></tr></table>'
grade='<center><table><tr>'+''.join('<td><button data-ease="%s" %s onclick="pycmd(\'ease%s\')"><span class=nobold style="position:absolute;left:-10px">%s</span>%s</button></td>'%(j,'id=defease' if j==3 else '',j,t,l) for j,(t,l) in enumerate(zip(['&lt;10 分','1 天','2 天','4 天'],['重来','困难','良好','简单']),1))+'</tr></table></center>'
def replace_mid(html):
    evaluate('document.querySelector("#middle").innerHTML='+json.dumps(html)+';true')
    wait(40)
for width,night in [(870,False),(360,True)]:
    page(theme.BOTTOM_BAR_CSS+theme.review_bar_script()+bar,width,108,night)
    for i in range(2):
        replace_mid(question)
        assert evaluate("document.querySelector('#ansbut').textContent")=="显示答案"
        assert evaluate("document.querySelector('.sq-counts').textContent")=="新卡20学习中0待复习24"
        assert click('#ansbut')=='ans'
        screenshot('question'+str(width))
        replace_mid(grade)
        assert evaluate("document.querySelectorAll('.sq-counts').length")==1
        assert evaluate("Array.from(document.querySelectorAll('.nobold')).every(x=>{let a=x.getBoundingClientRect(),b=x.parentElement.getBoundingClientRect();return a.left>=b.left&&a.right<=b.right&&a.bottom<=b.bottom&&a.top>b.top+16})")
        assert click('#defease')=='ease3'
        screenshot('grade'+str(width))
    replace_mid(question.replace("class=stattxt","class=notstats"))
    assert not evaluate("document.querySelector('.sq-counts')!=null")
print("PASS dynamic bar and grading")
word="strategy"
cfg=dict(mode="context",_question_epoch=11)
markup=sq.web_assets.inject_front_ui(word,word,'IPA','','策略','We need a new strategy to succeed.',sq.syllabifier.syllabify(word),cfg,sq._session_stats)
page(markup,820,555)
assert evaluate("document.querySelector('.sq-blank').textContent")=='______'
assert not evaluate("document.querySelector('#sq-panel').innerText.toLowerCase().includes('strategy')")
screenshot("context")
def enter(value):
    return evaluate("""(()=>{const el=document.querySelector('#typeans');el.value='%s';el.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true}));return commands})()"""%value)
assert any(':mark_mistake:swap:' in x for x in enter("strtaegy"))
screenshot("context_feedback")
assert any(':result:corrected' in x for x in enter("strategy"))
print('PASS context, swap and retry')


for f in (True,False):
    summary=sq.PracticeRound()
    for n in range(10):
        if n in (3,6):
            summary.problem="drop"
        summary.rate(5,"context",3,True,"corrected" if summary.problem else "pass",n+1)
    html=theme.render_finished_overview("英语核心词汇",f,studied=80,total=100,unstudied=20,today_reviews=24,streak=6,round_summary=summary.summary(5,i18n.tr),retry_count=len(summary.difficult))
    page(theme.OVERVIEW_CSS+html,860,500)
    screenshot("done"+str(f))
    assert click('[onclick*="retry_round"]')=="sequoia:retry_round"
    assert evaluate("document.body.innerText.includes('80%')")
print("PASS completion summary and retry")

i18n.set_lang("zh_CN")
for width in (600,860):
    markup=theme.render_finished_overview("西班牙语",False,next_deck=(1,2,"Deutsch & <test>",5))
    page(theme.OVERVIEW_CSS+markup,width,520)
    v.grab().save(str(root/("next"+str(width)+".png")))
    assert click(".sq-fin-btn.primary")=="sequoia:continue_daily:1:2"
for mode in ("off","listen","shadow"):
    for auto in (False, True):
        cfg=dict(mode=mode,_auto_local_audio=auto,_question_epoch=10)
        markup=sq.web_assets.inject_front_ui("mañana","mañana","","","明天","Hasta mañana.",sq.syllabifier.syllabify("mañana"),cfg,sq._session_stats,lang="es",local_audio_file="es.mp3",has_card_audio_override=False)
        page(markup,760,565)
        wait(600)
        assert evaluate("commands.filter(x=>x.includes('play_media')).length")==int(auto),(mode,auto,evaluate("commands"))
print("PASS continuation and autoplay")
cfg=dict(mode="shadow",_auto_local_audio=False,_guided_recall=True,_question_epoch=56,auto_flip_on_pass=False)
markup=sq.web_assets.inject_front_ui("test","test","","","测试","",sq.syllabifier.syllabify("test"),cfg,sq._session_stats,lang="en",has_card_audio_override=False)
page(markup,700,535)
assert evaluate("document.querySelectorAll('.sq-ghost').length")==4
assert evaluate("document.getElementById('sq-shadow-word').classList.contains('visible')")
evaluate("window._sqTypeChar('t');document.getElementById('sq-recall').click()")
wait(220)
assert evaluate("document.querySelectorAll('.sq-ok').length===1 && getComputedStyle(document.querySelector('.sq-ghost')).display==='none' && getComputedStyle(document.querySelector('#sq-shadow-word')).opacity==='0'")
v.grab().save(str(root/"recall.png"))
evaluate("document.getElementById('sq-recall').click()")
assert evaluate("document.activeElement.id==='typeans' && commands.length===0")
evaluate("document.getElementById('sq-recall').click();for (let c of 'est') window._sqTypeChar(c)")
assert evaluate("commands.filter(c=>c.includes('result:')).length")==1
print("PASS guided recall, typed prefix, focus, single result")
def press(key,repeat=False):
    evaluate("document.querySelector('#typeans').dispatchEvent(new KeyboardEvent('keydown',{key:%s,repeat:%s,bubbles:true,cancelable:true}))"%(json.dumps(key),json.dumps(repeat)))
def practice(mode,**options):
    cfg=dict(mode=mode,_question_epoch=74,_auto_local_audio=False,sound_effects=False,**options)
    markup=sq.web_assets.inject_front_ui(word,word,'IPA','','策略','We need a new strategy to succeed.',sq.syllabifier.syllabify(word),cfg,sq._session_stats)
    assert 'sq-ahead-pill' not in markup
    page(markup,720,570)
def no_flip():
    wait(800)
    assert not evaluate("commands.some(c=>c.endsWith(':ans'))"),evaluate('commands')
def corrected_once():
    no_flip()
    assert evaluate("commands.filter(c=>c.includes(':result:')).length===1 && commands.some(c=>c.endsWith(':corrected'))"),evaluate('commands')
for mode in ('blind','context','syllable','shadow'):
    practice(mode)
    for key in ('Enter',' ','Enter'):
        press(key)
    press('Enter',True)
    assert evaluate("!document.querySelector('#sq-pending').hidden && commands.length===0"),(mode,evaluate("commands"))
    if mode=='blind':
        wait(220)
        v.grab().save(str(root/'empty_submit.png'))
        enter('  ... ')
        assert evaluate("commands.length===0")
    press('Escape')
    assert evaluate("document.querySelector('#sq-pending').hidden")
    evaluate("window._sqAskReveal(73)")
    assert evaluate("document.querySelector('#sq-pending').hidden")
    evaluate("window._sqAskReveal(74)")
    assert evaluate("!document.querySelector('#sq-pending').hidden")
    evaluate("window._sqTypeChar('s')")
    assert evaluate("document.querySelector('#sq-pending').hidden")
    evaluate("document.querySelector('#sq-skip').click()")
    assert evaluate("commands.length===0 && !document.querySelector('#sq-pending').hidden")
    assert click('#sq-confirm-reveal')=='sequoia:question:74:reveal'
print('PASS empty, held key, punctuation, escape, stale native, resume, explicit reveal')
for mode in ('blind','context'):
    practice(mode)
    enter('strtaegy')
    assert evaluate("commands.filter(c=>c.endsWith(':effort:1')).length===1")
    no_flip()
    assert evaluate("document.querySelector('#sq-blind-diff').innerText.includes('strategy') && !document.querySelector('#sq-retry').hidden")
    if mode=='blind':v.grab().save(str(root/'retry.png'))
    press('Enter',True)
    assert evaluate("!document.querySelector('#sq-retry').hidden")
    press(' ')
    press('Enter')
    assert evaluate("document.querySelector('#sq-blind-diff').style.display==='none'")
    enter('strategy')
    corrected_once()
    evaluate("document.querySelector('#sq-retry').click()")
    enter('strategy')
    corrected_once()
    press('Enter')
    assert evaluate("commands.filter(c=>c.endsWith(':ans')).length===1")
for mode in ('syllable','shadow'):
    practice(mode)
    evaluate("for(let ch of 'xstrategy')window._sqTypeChar(ch)")
    no_flip()
    assert evaluate("document.querySelectorAll('.sq-ok,.sq-pass').length===8 && !document.querySelector('#sq-retry').hidden")
    if mode=='syllable':
        v.grab().save(str(root/'tiles.png'))
        press('Enter')
    else:evaluate("document.querySelector('#sq-retry').click()")
    evaluate("for(let ch of 'strategy')window._sqTypeChar(ch)")
    corrected_once()
    press(' ')
    assert evaluate("commands.filter(c=>c.endsWith(':ans')).length===1")
practice('blind')
enter('strategy')
wait(750)
assert evaluate("commands.filter(c=>c.endsWith(':ans')).length===1 && commands.some(c=>c.endsWith(':pass'))")
practice('blind')
enter('wrong')
assert evaluate("commands.filter(c=>c.endsWith(':effort:2')).length===1")
practice('blind')
evaluate("window._sqPeek()")
assert evaluate("commands.some(c=>c.endsWith(':effort:2'))")
enter('strategy')
corrected_once()
practice('blind',auto_flip_on_pass=False)
enter('strategy')
no_flip()
practice('blind',_retry_redraw=True)
enter('strategy')
corrected_once()
page(theme.BOTTOM_BAR_CSS+theme.review_bar_script(True)+bar,760,108)
replace_mid(grade.replace("id=defease","").replace('data-ease="2"', 'id=defease data-ease="2"'))
wait(170)
assert evaluate("document.querySelector('.sq-counts').textContent.includes('Enter')")
v.grab().save(str(root/'suggest.png'))
assert click('#defease')=='ease2'
assert click('button[data-ease="4"]')=='ease4'
print('PASS untimed retry, one result, manual flip, clean pass, redraw')
from aqt.studydeck import StudyDeck
from aqt.qt import QVBoxLayout, QWidget, QListWidget, QHBoxLayout
i18n.set_lang("zh_CN")
page(theme.STATS_WEB_CSS+'<div class="range-box"><div><label><input type=radio checked>牌组</label><label><input type=radio>集合</label><input value="deck:current"></div></div><p>用户牌组</p>',680,125)
sq._inject_stats_web_css(SimpleNamespace(eval=evaluate))
wait(150)
assert evaluate("document.querySelector('label').textContent==='词库' && document.querySelector('p').textContent==='用户牌组' && document.querySelector('input').checked")
evaluate("document.querySelector('label').lastChild.data='牌組'")
wait()
assert evaluate("document.querySelector('label').textContent==='詞庫'")
evaluate("document.querySelector('label').lastChild.data='牌组'")
wait(170)
v.grab().save(str(root/"stats124.png"))
with tempfile.TemporaryDirectory() as td:
    col=Collection(td+'/stats.anki2')
    try:
        did=col.decks.id('English')
        n=col.new_note(col.models.by_name("Basic"))
        n["Front"]="strategy"
        col.add_note(n,did)
        tmp,count=fp.start_group_practice(col,[n.cards()[0].id])
        assert count==1
        area=QWidget()
        row=QHBoxLayout(area)
        label=QLabel("牌组")
        btn=QPushButton()
        row.addWidget(label)
        row.addWidget(btn)
        chooser=SimpleNamespace(deckLabel=label,deck=btn,_widget=area,mw=SimpleNamespace(col=col),_update_button_label=lambda:btn.setText(fp.FREE_DECK_NAME))
        sq._style_stats_chooser(SimpleNamespace(deck_chooser=chooser))
        chooser._update_button_label()
        assert label.text()=="词库" and btn.text()=="🎮 自由练习"
        picker=StudyDeck.__new__(StudyDeck)
        QDialog.__init__(picker,area)
        picker.mw=chooser.mw
        picker.setWindowTitle("选择牌组")
        picker.form=SimpleNamespace(list=QListWidget())
        picker.origNames=["我的牌组（保留）",fp.FREE_DECK_NAME]
        layout=QVBoxLayout(picker)
        layout.addWidget(picker.form.list)
        layout.addWidget(label)
        layout.addWidget(btn)
        picker.redraw("",fp.FREE_DECK_NAME)
        assert picker.windowTitle()=="选择词库" and picker.form.list.item(0).text()==picker.origNames[0]
        assert picker.form.list.item(1).text()=="🎮 自由练习"
        theme.apply_dialog_theme(picker)
        picker.resize(490,245)
        picker.show()
        wait(160)
        picker.grab().save(str(root/"chooser124.png"))
        picker.redraw("自由",fp.FREE_DECK_NAME)
        assert picker.form.list.item(0).text()=="🎮 自由练习" and picker.names==[fp.FREE_DECK_NAME]
        picker.accept_with_callback=lambda:None
        picker.accept()
        assert picker.name==fp.FREE_DECK_NAME
        picker.hide()
    finally:col.close()
print("PASS stats rendered terms, title, filter, exact callback")
for code in i18n.ALL_LANG_CODES:
    i18n.set_lang(code)
    for filtered in (False, True):
        body=theme.render_finished_overview("English",filtered,retry_groups={"drop":3,"listen":1},retry_deck=42,short_count=14,retry_count=4,today_reviews=18,streak=3,studied=48,total=120,unstudied=72,local_only=True)
        page(theme.OVERVIEW_CSS+body,380 if code!="zh_CN" else 760,620,filtered)
        assert not evaluate("document.querySelector('details').open")
        evaluate("document.querySelector('details').open=true")
        wait(80)
        assert evaluate("document.body.scrollWidth<=innerWidth"),code
        if code in ("zh_CN","ar_SA"):
            v.grab().save(str(root/f"drills-{code}-{filtered}.png"))
        assert click('[onclick*="retry_round:42:drop"]')=="sequoia:retry_round:42:drop"
        if not filtered:
            assert click('[onclick*="short_review"]')=="sequoia:short_review:42"
        else:
            assert not evaluate("!!document.querySelector('[onclick*=short_review]')")
print("PASS ten languages, collapsed extra drills and scoped actions")
# Repeated key events must not submit a fresh attempt.
practice("blind")
evaluate("document.querySelector('#typeans').value='strategy'; commands=[]")
press("Enter",True)
assert not evaluate("commands.some(c=>c.includes(':result:'))")
press("Enter")
assert evaluate("commands.filter(c=>c.endsWith(':result:pass')).length")==1
for token3,expected3,lang3 in [("cafe\u0301","café","es"),("fu\u0308r","für","de"),("e\u0301te\u0301","été","fr"),("l’été","l’été","fr"),("co-op","co-op","en"),("𠮷田","𠮷田","ja"),("كِتَاب","كتاب","ar"),("a"*100,"a"*100,"en")]:
    markup=sq.web_assets.inject_front_ui(token3,token3,'','','例','',sq.syllabifier.syllabify(token3,lang3),dict(mode="shadow",sound_effects=False,auto_flip_on_pass=False),sq._session_stats,lang=lang3)
    page(markup,540,550)
    assert evaluate("Array.from(document.querySelectorAll('.sq-tile')).every(x=>x.getBoundingClientRect().left>=0&&x.getBoundingClientRect().right<=innerWidth)")
    if lang3=='ar':assert evaluate("document.querySelector('#sq-shadow-word').textContent")==token3
    for ch3 in expected3:
        evaluate("(()=>{const el=document.querySelector('#typeans');el.value+="+json.dumps(ch3)+";el.dispatchEvent(new Event('input'))})()")
    assert evaluate("commands.filter(c=>c.endsWith(':result:pass')).length")==1,(token3,evaluate("commands"))
print("PASS repeat suppression, NFC, supplementary characters, Arabic and long tiles")

cfg=dict(mode="shadow",_auto_local_audio=True,_question_epoch=10)
markup=sq.web_assets.inject_front_ui("mañana","mañana","","","明天","",sq.syllabifier.syllabify("mañana"),cfg,sq._session_stats,lang="es",local_audio_file="es.mp3",has_card_audio_override=False)
page(markup+"<script>window._sqReplay()</script>",760,565)
wait(350)
assert evaluate("commands.filter(x=>x.includes('play_media')).length")==1,evaluate("commands")
print("PASS manual replay suppresses pending autoplay")

# The IME owns its candidate keys, including repeats without an isComposing flag.
for lang, token in (("zh","你好"),("ja","かな"),("ko","한글")):
    for mode in ("blind","context","syllable","shadow"):
        cfg=dict(mode=mode,_question_epoch=83,_auto_local_audio=False,
                 auto_flip_on_pass=False,sound_effects=False)
        markup=sq.web_assets.inject_front_ui(token,token,"","","test","Example "+token+" here.",
            sq.syllabifier.syllabify(token,lang),cfg,sq._session_stats,lang=lang)
        page(markup,720,570)
        state=evaluate("""(()=>{
          const el=document.querySelector('#typeans');
          const pending=document.querySelector('#sq-pending');
          commands=[];
          let escaped=0, blocked=0;
          document.addEventListener('keydown',()=>escaped++);
          el.focus();
          el.dispatchEvent(new CompositionEvent('compositionstart',{bubbles:true}));
          el.value=%s;
          el.dispatchEvent(new InputEvent('input',{bubbles:true,isComposing:true,data:el.value}));
          for(const key of ['Enter',' ','Escape']){
            for(const opts of [{isComposing:true},{repeat:true},{keyCode:229}]){
              const ev=new KeyboardEvent('keydown',{key,bubbles:true,cancelable:true,...opts});
              if(!el.dispatchEvent(ev)) blocked++;
            }
          }
          window._sqAskReveal(83);
          return [pending.hidden,commands.slice(),escaped,blocked,el.value];
        })()"""%json.dumps(token))
        assert state==[True,[],0,0,token],(lang,mode,state)
        evaluate("""(()=>{
          const el=document.querySelector('#typeans');
          el.dispatchEvent(new CompositionEvent('compositionend',{bubbles:true,data:el.value}));
          el.dispatchEvent(new InputEvent('input',{bubbles:true,data:el.value}));
        })()""")
        if mode in ("blind","context"):
            assert not evaluate("commands.length")
            press("Enter")
        wait(60)
        assert evaluate("commands.filter(c=>c.endsWith(':result:pass')).length===1 && !commands.some(c=>/:ans$|:reveal$|mark_mistake/.test(c))"),(lang,mode,evaluate("commands"))
print("PASS IME zh/ja/ko x four modes, candidate keys, no host leakage, one committed result")

v.close()
