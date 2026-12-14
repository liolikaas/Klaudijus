"""Klaudijus inside claude.ai: window.claude is provided by the viewer (faked here before any page script runs).
Checks that the standalone shim steps aside and the app talks, uses tools and saves to the private db path."""
import os, json, sys
from playwright.sync_api import sync_playwright
from atmintis import joined, view, is_mem_path, Cloud

SRC = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "index.html")
URL = "file:///" + SRC.replace("\\", "/")

FAKE = r"""
(function () {
  var store = {}; window.__dbStore = store; window.__calls = []; window.__spoken = [];
  function snap(p) { var d = store[p]; return { id: p.split('/').pop(), exists: !!d, data: function () { return d ? JSON.parse(JSON.stringify(d)) : undefined; }, metadata: { fromCache: false, hasPendingWrites: false } }; }
  var db = { doc: function (p) { return {
    id: p.split('/').pop(), path: p,
    get: function () { return Promise.resolve(snap(p)); },
    set: function (b) { store[p] = JSON.parse(JSON.stringify(b)); return Promise.resolve(); },
    update: function (b) { store[p] = Object.assign({}, store[p] || {}, b); return Promise.resolve(); },
    delete: function () { delete store[p]; return Promise.resolve(); }
  }; } };
  function sample(input, o) {
    o = o || {};
    window.__calls.push({ input: input, opts: Object.keys(o), tier: o.modelTier, toolNames: (o.tools || []).map(function (t) { return t.name; }) });
    var last = Array.isArray(input) ? input[input.length - 1].content : input;
    if (typeof input === 'string') return Promise.resolve({ text: input.indexOf('Tu tvarkai') === 0 ? '- SANTRAUKA' : 'Mhm.', truncated: false, modelTierApplied: 'quick' });
    var m = /TOOL (\w+) (\{.*\})/.exec(last);
    var p = Promise.resolve();
    if (m && o.tools) { var t = o.tools.filter(function (x) { return x.name === m[1]; })[0]; if (t) p = Promise.resolve(t.execute(JSON.parse(m[2]), { signal: new AbortController().signal })); }
    return p.then(function () { var text = '[calm] Atsakymas iš claude.ai.'; if (o.onText) o.onText({ text: text, delta: text }); return { text: text, truncated: false, modelTierApplied: o.modelTier || 'default' }; });
  }
  sample.limits = function () { return Promise.resolve({ maxPromptBytes: 262144, tools: { maxCount: 20 } }); };
  var tts = { speak: function (t) { window.__spoken.push(t); return Promise.resolve(); }, add: function () { return Promise.resolve(); }, stop: function () {}, onState: function () {}, onLine: function () {}, onPosition: function () {}, pause: function () {}, resume: function () {}, setRate: function () {} };
  var user = { id: function () { return Promise.resolve('u_testas'); }, isOwner: function () { return Promise.resolve(true); } };
  window.claude = { use: function (n) { return new Promise(function (r) { setTimeout(function () { r(n === 'sample' ? sample : n === 'db' ? db : n === 'user' ? user : n === 'tts' ? tts : null); }, 20); }); } };
})();
"""

results = []


def check(name, ok, info=""):
    results.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  <<" + str(info)[:300] + ">>"))


with sync_playwright() as pw:
    b = pw.chromium.launch(**({"executable_path": r"C:\Program Files\Google\Chrome\Application\chrome.exe"} if os.path.exists(r"C:\Program Files\Google\Chrome\Application\chrome.exe") else {}), headless=True)
    ctx = b.new_context()
    # the page's web fonts are not needed here, and a slow font server holds back the load event (goto timed out)
    ctx.route(lambda u: u.startswith("https://fonts.googleapis.com/") or u.startswith("https://fonts.gstatic.com/"), lambda r: r.abort())
    ctx.add_init_script(FAKE)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    blocked = []
    page.route("**/*", lambda r: (blocked.append(r.request.url) or r.abort()) if any(h in r.request.url for h in ["anthropic.com", "elevenlabs", "gstatic.com/firebasejs", "127.0.0.1:8787"]) else r.continue_())
    page.goto(URL)
    page.evaluate("() => localStorage.setItem('asist.v2', JSON.stringify({settings: {user: 'Tomas', voiceOn: true, narrate: false, ambient: false, nudge: 'off', muse: false, dayMood: false}, mem: {notes: ['[žmogus] Rasa — žmona'], history: []}}))")
    page.reload()
    page.wait_for_timeout(800)
    check("shim stepped aside (no key settings, no cloud box)", page.evaluate("() => !document.getElementById('kAn') && !document.getElementById('cloudBox') && !window.__klaudijusShim"))
    check("no request to API/ElevenLabs/Firebase/bridge", not blocked, blocked)
    page.fill("#text", "TOOL remember {\"fact\": \"Mėgsta kavą\", \"kind\": \"preference\"}")
    page.evaluate("() => document.getElementById('form').requestSubmit()")
    page.wait_for_timeout(1500)
    calls = page.evaluate("() => window.__calls")
    main = [c for c in calls if isinstance(c["input"], list)]
    check("answer came from claude.ai sample", bool(main) and page.evaluate("() => document.getElementById('talk').textContent").find("Atsakymas iš claude.ai") != -1)
    check("instructions ride in the first user turn", bool(main) and main[-1]["input"][0]["role"] == "user" and "balso asistentas" in main[-1]["input"][0]["content"])
    check("only known options passed", bool(main) and not set(main[-1]["opts"]) - {"modelTier", "cache", "tools", "onText", "signal"}, main[-1]["opts"] if main else None)
    check("tools offered (no computer/model tools)", bool(main) and "remember" in main[-1]["toolNames"] and "computer_task" not in main[-1]["toolNames"] and "switch_model" not in main[-1]["toolNames"], main[-1]["toolNames"] if main else None)
    store = page.evaluate("() => window.__dbStore")
    memdoc = joined(store, "data/users/u_testas/memory") or {}
    check("memory saved to the private path", "[pomėgis] Mėgsta kavą" in memdoc.get("notes", []) and memdoc.get("history", [{}])[-1].get("content") == "Atsakymas iš claude.ai.", list(store.keys()))
    check("settings saved too", (store.get("data/users/u_testas/settings") or {}).get("user") == "Tomas")
    check("spoken through claude.ai voice", any("Atsakymas iš claude.ai" in t for t in page.evaluate("() => window.__spoken")), page.evaluate("() => window.__spoken"))
    # a second visit with an empty browser takes the memory back from the private store
    page2 = ctx.new_page()
    page2.on("pageerror", lambda e: errors.append(str(e)))
    page2.goto(URL)
    page2.evaluate("() => { localStorage.clear(); }")
    st = json.dumps(store, ensure_ascii=False)
    page2.add_init_script("window.__seed = " + st + ";")
    page2.reload()
    page2.evaluate("s => { Object.assign(window.__dbStore, s); }", store)
    page2.wait_for_timeout(100)
    # mic: claude.ai offers no dictation here -> the button stays and a tap explains the keyboard way
    vis = page.evaluate("() => !document.getElementById('mic').hidden")
    check("mic button visible without dictation", vis)
    page.locator("#mic").click()
    page.wait_for_timeout(300)
    note = page.evaluate("() => Array.from(document.querySelectorAll('.msg.note')).map(n => n.textContent).join(' | ')")
    check("tap explains and gives the keyboard tip", "klaviatūr" in note and "neveikia" in note, note[-300:])
    # keyboard voice: what the keyboard's mic writes waits for the arrow; a pause to think must not send half of it
    n0 = page.evaluate("() => window.__calls.filter(c => Array.isArray(c.input)).length")
    check("placeholder tells to use the keyboard mic", "klaviatūroje" in page.get_attribute("#text", "placeholder"))
    page.locator("#text").press_sequentially("labas kaip sekasi", delay=40)
    page.wait_for_timeout(4000)
    sent_alone = page.evaluate("() => window.__calls.filter(c => Array.isArray(c.input)).length") > n0
    check("not sent by a pause", not sent_alone)
    page.evaluate("() => document.getElementById('form').requestSubmit()")
    page.wait_for_timeout(1500)
    calls = page.evaluate("() => window.__calls.filter(c => Array.isArray(c.input))")
    check("sent with the arrow", len(calls) > n0 and "labas kaip sekasi" in calls[-1]["input"][-1]["content"], len(calls))
    page.wait_for_timeout(800)
    # dictation exists but the language is not served -> start() rejects unavailable
    ctx2 = b.new_context()
    # the page's web fonts are not needed here, and a slow font server holds back the load event (goto timed out)
    ctx2.route(lambda u: u.startswith("https://fonts.googleapis.com/") or u.startswith("https://fonts.gstatic.com/"), lambda r: r.abort())
    ctx2.add_init_script(FAKE.replace("n === 'tts' ? tts : null", "n === 'tts' ? tts : n === 'dictation' ? dict : null").replace(
        "var user = {", "var dict = { start: function () { return Promise.reject({code: 'unavailable', message: 'lt'}); }, stop: function () { return Promise.resolve(); }, active: function () { return false; }, onPartial: function () {}, onFinal: function () {}, onState: function () {} }; var user = {"))
    p3 = ctx2.new_page()
    p3.on("pageerror", lambda e: errors.append(str(e)))
    p3.goto(URL)
    p3.wait_for_timeout(600)
    p3.locator("#mic").click()
    p3.wait_for_timeout(400)
    note = p3.evaluate("() => Array.from(document.querySelectorAll('.msg.note')).map(n => n.textContent).join(' | ')")
    check("unsupported language explained", "neveikia" in note and "klaviatūr" in note, note[-300:])
    ctx2.close()
    check("no page errors", not errors, errors)
    b.close()

fails = [n for n, ok in results if not ok]
print("\n%d/%d passed" % (len(results) - len(fails), len(results)))
