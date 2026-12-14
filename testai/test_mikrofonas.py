"""The mic: a plain on/off button. Tap: it listens; a pause, a tap or a long silence switches it off, the words stay in the
field, another tap adds more, the arrow sends. It never sends and never switches itself back on (that blinked, 2026-12-14).
Also: the keyboard's microphone in claude.ai is sent with the arrow, not by a pause,
and "Duodu pakalbėti kitiems" hands the talk to guests until the owner taps the chip."""
import os, sys
from playwright.sync_api import sync_playwright

SRC = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "index.html")
URL = "file:///" + SRC.replace("\\", "/")

BASE = r"""
(function () {
  var store = {}; window.__calls = [];
  function snap(p) { var d = store[p]; return { id: p.split('/').pop(), exists: !!d, data: function () { return d ? JSON.parse(JSON.stringify(d)) : undefined; } }; }
  var db = { doc: function (p) { return { id: p.split('/').pop(), path: p,
    get: function () { return Promise.resolve(snap(p)); },
    set: function (b) { store[p] = JSON.parse(JSON.stringify(b)); return Promise.resolve(); },
    update: function (b) { store[p] = Object.assign({}, store[p] || {}, b); return Promise.resolve(); },
    delete: function () { delete store[p]; return Promise.resolve(); } }; } };
  function sample(input, o) {
    o = o || {};
    if (typeof input === 'string') return Promise.resolve({ text: 'Mhm.', truncated: false });
    if (o.tools && o.tools.length) window.__calls.push({ input: input });
    var text = 'Supratau.'; if (o.onText) o.onText({ text: text, delta: text });
    return Promise.resolve({ text: text, truncated: false });
  }
  sample.limits = function () { return Promise.resolve({ maxPromptBytes: 262144, tools: { maxCount: 20 } }); };
  var tts = { speak: function () { return Promise.resolve(); }, add: function () { return Promise.resolve(); }, stop: function () {}, onState: function () {}, onLine: function () {}, onPosition: function () {}, pause: function () {}, resume: function () {}, setRate: function () {} };
  var user = { id: function () { return Promise.resolve('u_testas'); }, isOwner: function () { return Promise.resolve(true); } };
  /* a dictation like the phone's: it ends by itself at every pause in speech */
  var cbP = function () {}, cbF = function () {}, cbS = function () {};
  window.__starts = 0;
  var dict = DICT_ON ? {
    onPartial: function (f) { cbP = f; }, onFinal: function (f) { cbF = f; }, onState: function (f) { cbS = f; },
    start: function () { window.__starts++; setTimeout(function () { cbS({ state: 'listening' }); }, 10); return Promise.resolve(); },
    stop: function () { setTimeout(function () { cbS({ state: 'idle', reason: 'stopped' }); }, 10); return Promise.resolve(); },
    active: function () { return false; }
  } : null;
  var lastPart = '';
  window.__say = function (t) { lastPart = t; cbP({ text: t, alts: [] }); };
  /* at a pause the phone settles the words it heard, then stops */
  window.__pause = function () { if (lastPart) cbF({ text: lastPart }); lastPart = ''; cbS({ state: 'idle', reason: 'stopped' }); };
  window.__micSafety = 1500;
  window.claude = { use: function (n) { return new Promise(function (r) { setTimeout(function () {
    r(n === 'sample' ? sample : n === 'db' ? db : n === 'user' ? user : n === 'tts' ? tts : n === 'dictation' ? dict : null); }, 20); }); } };
})();
"""

results = []


def check(name, ok, info=""):
    results.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  <<" + str(info)[:300] + ">>"))


def open_page(b, dict_on):
    ctx = b.new_context()
    ctx.route(lambda u: u.startswith("https://fonts.googleapis.com/") or u.startswith("https://fonts.gstatic.com/"), lambda r: r.abort())
    ctx.add_init_script(BASE.replace("DICT_ON", "true" if dict_on else "false"))
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(URL)
    page.evaluate("() => localStorage.setItem('asist.v2', JSON.stringify({settings: {user: 'Dalius', voiceOn: false, narrate: false, ambient: false, nudge: 'off', muse: false, dayMood: false}, mem: {notes: [], history: []}}))")
    page.reload()
    page.wait_for_timeout(700)
    return ctx, page


def sent(page):
    return [c["input"][-1]["content"] for c in page.evaluate("() => window.__calls")]


errors = []
with sync_playwright() as pw:
    b = pw.chromium.launch(**({"executable_path": r"C:\Program Files\Google\Chrome\Application\chrome.exe"} if os.path.exists(r"C:\Program Files\Google\Chrome\Application\chrome.exe") else {}), headless=True)

    # 1. tap, speak, pause: the mic simply stops, nothing is sent, the words stay; tap again adds; the arrow sends
    ctx, page = open_page(b, True)
    mic = lambda: page.evaluate("() => document.getElementById('mic').getAttribute('aria-pressed')")
    page.locator("#mic").click()
    page.wait_for_timeout(100)
    check("a tap switches the mic on", mic() == "true", mic())
    page.evaluate("() => window.__say('aš noriu tau papasakoti')")
    page.evaluate("() => window.__pause()")
    page.wait_for_timeout(400)
    check("a pause does not send anything", not sent(page), sent(page))
    check("after the pause the mic is plainly off (no blinking back on)", mic() == "false", mic())
    check("the recognizer was not restarted by itself", page.evaluate("() => window.__starts") == 1, page.evaluate("() => window.__starts"))
    check("the words stay in the field", page.input_value("#text") == "aš noriu tau papasakoti", page.input_value("#text"))
    notes = page.evaluate("() => Array.from(document.querySelectorAll('.msg.note')).map(n => n.textContent).join(' | ')")
    check("first time it says: send with the arrow or tap to add", "➤" in notes and "pridėti" in notes, notes[-200:])
    page.locator("#mic").click()
    page.wait_for_timeout(100)
    check("tap again: listening again", mic() == "true", mic())
    page.evaluate("() => window.__say('apie savo namą')")
    page.wait_for_timeout(100)
    check("new words are added after the old ones", page.input_value("#text") == "aš noriu tau papasakoti apie savo namą", page.input_value("#text"))
    page.locator("#mic").click()
    page.wait_for_timeout(400)
    check("a tap while listening switches it off", mic() == "false", mic())
    check("...and does not send", not sent(page), sent(page))
    page.wait_for_timeout(600)
    check("it stays off (no restart after the tap)", mic() == "false" and page.evaluate("() => window.__starts") == 2, (mic(), page.evaluate("() => window.__starts")))
    page.evaluate("() => document.getElementById('form').requestSubmit()")
    page.wait_for_timeout(700)
    s = sent(page)
    check("the arrow sends the whole thing once", len(s) == 1 and "aš noriu tau papasakoti apie savo namą" in s[0], s)
    tips = page.evaluate("() => Array.from(document.querySelectorAll('.msg.note')).filter(n => n.textContent.indexOf('➤') !== -1).length")
    check("the tip is said only once", tips == 1, tips)

    # 2. forgot to tap: a long silence switches the mic off, but sends nothing
    page.locator("#mic").click()
    page.wait_for_timeout(100)
    page.evaluate("() => window.__say('labas vakaras')")
    page.wait_for_timeout(2300)
    check("long silence switches the mic off", mic() == "false", mic())
    check("...and does not send", len(sent(page)) == 1, sent(page))
    check("...and the words wait in the field", page.input_value("#text") == "labas vakaras", page.input_value("#text"))

    # 3. a recognizer that keeps dying does not spin: one start per tap
    page.fill("#text", "")
    n0 = page.evaluate("() => window.__starts")
    page.locator("#mic").click()
    page.wait_for_timeout(60)
    page.evaluate("() => window.__say('trumpai')")
    for _ in range(6):
        page.evaluate("() => window.__pause()")
        page.wait_for_timeout(30)
    page.wait_for_timeout(500)
    check("a dying recognizer is not restarted again and again", page.evaluate("() => window.__starts") == n0 + 1, page.evaluate("() => window.__starts") - n0)
    check("...nothing sent, words kept", len(sent(page)) == 1 and page.input_value("#text") == "trumpai", (sent(page), page.input_value("#text")))
    ctx.close()

    # 4. claude.ai without dictation: the keyboard's mic is sent with the arrow, not by a pause
    ctx, page = open_page(b, False)
    check("placeholder says to tap the arrow", "➤" in (page.get_attribute("#text", "placeholder") or ""), page.get_attribute("#text", "placeholder"))
    page.locator("#text").press_sequentially("labas kaip sekasi", delay=30)
    page.wait_for_timeout(3500)
    check("keyboard text is not sent by a pause", not sent(page), sent(page))
    page.evaluate("() => document.getElementById('form').requestSubmit()")
    page.wait_for_timeout(600)
    check("the arrow sends it", len(sent(page)) == 1 and "labas kaip sekasi" in sent(page)[0], sent(page))

    # 5. party: one tap on the main screen hands the talk to guests; it stays theirs, until the chip
    check("the guests button is on the main screen", page.locator("#guestsTop").is_visible())
    page.locator("#guestsTop").click()
    page.wait_for_timeout(300)
    check("the guests button hides while guests talk", not page.locator("#guestsTop").is_visible())
    check("his memory in the side panel is hidden from guests", not page.locator("#sideInfo").is_visible() and not page.locator("#tInfo").is_visible())
    chip = page.evaluate("() => document.getElementById('whoChip').textContent")
    check("chip shows guests are talking", "svečiai" in chip and "grįžtu aš" in chip, chip)
    check("settings closed when handed over", page.evaluate("() => document.getElementById('panel').hidden"))
    shown = page.evaluate("() => document.getElementById('talk').textContent")
    check("his earlier talk is gone from the screen", "labas kaip sekasi" not in shown, shown[-200:])
    page.locator("#gear").click()
    page.wait_for_timeout(200)
    check("guests cannot open the settings", page.evaluate("() => document.getElementById('panel').hidden"))
    page.fill("#text", "Labas, kas tu toks?")
    page.evaluate("() => document.getElementById('form').requestSubmit()")
    page.wait_for_timeout(700)
    first = page.evaluate("() => window.__calls[window.__calls.length - 1].input[0].content")
    check("guests are kept from his private things", "Neatskleisk svečiui" in first, first[-400:])
    check("asks who is talking as the phone goes around", "iš rankų į rankas" in first, first[-400:])
    # a long pause does not give the phone back to him by itself (a party has long pauses)
    page.evaluate("() => { var c = document.getElementById('whoChip'); }")
    page.reload()
    page.wait_for_timeout(700)
    chip = page.evaluate("() => document.getElementById('whoChip').textContent")
    check("after a reload the guests still have it", "svečiai" in chip, chip)
    page.locator("#whoChip").click()
    page.wait_for_timeout(200)
    check("the chip gives it back to him", page.evaluate("() => document.getElementById('whoChip').textContent") == "")
    check("the guests button is back", page.locator("#guestsTop").is_visible())
    check("the side panel button is back", page.locator("#tInfo").is_visible())
    page.locator("#gear").click()
    page.wait_for_timeout(200)
    check("then the settings open again", not page.evaluate("() => document.getElementById('panel').hidden"))
    # the same from the settings
    page.locator("#guestsNow").click()
    page.wait_for_timeout(300)
    check("from the settings too: settings close, guests have it", page.evaluate("() => document.getElementById('panel').hidden") and "svečiai" in page.evaluate("() => document.getElementById('whoChip').textContent"))
    ctx.close()

    check("no page errors", not errors, errors)
    b.close()

fails = [n for n, ok in results if not ok]
print("\n%d/%d passed" % (len(results) - len(fails), len(results)))
sys.exit(1 if fails else 0)
