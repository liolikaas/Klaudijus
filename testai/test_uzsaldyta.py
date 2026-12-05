"""Inside claude.ai the db hands back frozen snapshots. Memory taken from them must still be changeable: the day's mood
marked as told, a fact remembered, a note stamped. Before the fix every answer failed with
"Cannot assign to read only property 'told'" and the person saw only "Nepavyko gauti atsakymo"."""
import os, json, sys, time
from playwright.sync_api import sync_playwright

SRC = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "index.html")
URL = "file:///" + SRC.replace("\\", "/")
NOW = int(time.time() * 1000)
D = time.localtime()
TODAY = "%d-%d-%d" % (D.tm_year, D.tm_mon, D.tm_mday)
BASE = "data/users/u_testas/"
SEED = {
    BASE + "settings": {"_at": NOW - 3600000, "user": "Dalius", "voiceOn": True, "narrate": False, "ambient": False, "nudge": "off", "muse": False, "dayMood": True},
    BASE + "memory": {"_at": NOW - 3600000, "notes": ["Gyvena Panevėžyje"], "noteT": {"Gyvena Panevėžyje": NOW - 7200000},
                      "history": [{"role": "user", "content": "labas", "t": NOW - 4000000}, {"role": "assistant", "content": "Sveikas.", "t": NOW - 3990000}],
                      "day": {"date": TODAY, "k": "irzlus", "score": 6, "told": False}, "summary": "", "self": "Aš esu Klaudijus."},
}
FAKE = r"""
(function () {
  var store = window.__SEED || {}; window.__dbStore = store;
  function freeze(o) { if (o && typeof o === 'object') { Object.keys(o).forEach(function (k) { freeze(o[k]); }); Object.freeze(o); } return o; }
  function snap(p) { var d = store[p]; return { id: p.split('/').pop(), exists: !!d, data: function () { return d ? freeze(JSON.parse(JSON.stringify(d))) : undefined; } }; }
  var db = { doc: function (p) { return { id: p.split('/').pop(), path: p, get: function () { return Promise.resolve(snap(p)); },
    set: function (b) { store[p] = JSON.parse(JSON.stringify(b)); return Promise.resolve(); } }; } };
  function sample(input, o) {
    o = o || {};
    if (typeof input === 'string') return Promise.resolve({ text: 'Mhm.', truncated: false });
    var first = input[0].content;
    if (input.length === 1 && first.indexOf('Tu esi pokalbio skirstytojas') === 0) return Promise.resolve({ text: '{}', truncated: false });
    if (input.length === 1) return Promise.resolve({ text: '- x', truncated: false });
    var last = input[input.length - 1].content, m = /TOOL (\w+) (\{.*\})/.exec(typeof last === 'string' ? last : '');
    var p = Promise.resolve();
    if (m && o.tools) { var t = o.tools.filter(function (x) { return x.name === m[1]; })[0]; if (t) p = Promise.resolve(t.execute(JSON.parse(m[2]), { signal: new AbortController().signal })).catch(function (e) { window.__toolErr = String(e); }); }
    return p.then(function () { var text = '[calm] Atsakymas.'; if (o.onText) o.onText({ text: text, delta: text }); return { text: text, truncated: false }; });
  }
  sample.limits = function () { return Promise.resolve({ maxPromptBytes: 262144, tools: { maxCount: 20 } }); };
  document.addEventListener('pointerdown', function () { window.__gest = true; }, true); document.addEventListener('keydown', function () { window.__gest = true; }, true);
  var tts = { speak: function () { return window.__gest ? Promise.resolve() : Promise.reject({ code: 'no_gesture', message: 'the viewer has not clicked or typed in this page since it loaded' }); }, add: function () { return Promise.resolve(); }, stop: function () {}, onState: function () {}, onLine: function () {}, onPosition: function () {}, pause: function () {}, resume: function () {}, setRate: function () {} };
  var user = { id: function () { return Promise.resolve('u_testas'); } };
  window.claude = { use: function (n) { return new Promise(function (r) { setTimeout(function () { r(n === 'sample' ? sample : n === 'db' ? db : n === 'user' ? user : n === 'tts' ? tts : null); }, 20); }); } };
})();
"""
results = []


def check(name, ok, info=""):
    results.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  <<" + str(info)[:300] + ">>"))


with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("**/*", lambda r: r.continue_() if r.request.url.startswith("file:") else r.abort())
    pg.add_init_script("window.__SEED = " + json.dumps(SEED) + ";")
    pg.add_init_script(FAKE)
    pg.goto(URL)
    pg.wait_for_timeout(2500)

    def ask(q):
        pg.fill("#text", q)
        pg.press("#text", "Enter")
        pg.wait_for_timeout(2500)
        return pg.evaluate("() => [...document.querySelectorAll('#talk .msg')].map(m => m.className + ': ' + m.textContent)")

    talk = ask("Kaip tau šiandien?")
    check("an answer comes through", any("Atsakymas." in t for t in talk[-2:]), talk[-3:])
    check("no 'Nepavyko gauti atsakymo'", not any("Nepavyko gauti atsakymo" in t for t in talk), talk[-3:])
    check("the answer can be rated (👍 👎 under it)", pg.evaluate("() => document.querySelectorAll('#talk .fb .thumb').length") >= 2, "")
    talk = ask('TOOL remember {"fact": "Turi Teslą", "kind": "fact"}')
    check("a fact can be remembered into memory that came from the cloud", not pg.evaluate("() => window.__toolErr || ''") and any("Atsakymas." in t for t in talk[-2:]), pg.evaluate("() => window.__toolErr || ''"))
    jr = pg.evaluate("() => [...document.querySelectorAll('#journalList li')].map(l => l.textContent).join(' | ')")
    check("nothing read-only in the error journal", "read only" not in jr and "read-only" not in jr, jr)

    mem = pg.evaluate("() => window.__dbStore['data/users/u_testas/memory']")
    check("the remembered fact reached the cloud", mem and "Turi Teslą" in json.dumps(mem, ensure_ascii=False) or any("Turi Teslą" in json.dumps(v, ensure_ascii=False) for k, v in pg.evaluate("() => window.__dbStore").items()), "")
    check("no page errors", not errs, errs)

    # sent by keyboard voice alone: the page was never touched, so the viewer refuses to speak (no_gesture)
    pg2 = b.new_page()
    pg2.route("**/*", lambda r: r.continue_() if r.request.url.startswith("file:") else r.abort())
    pg2.add_init_script("window.__SEED = " + json.dumps(SEED) + ";")
    pg2.add_init_script(FAKE)
    pg2.goto(URL)
    pg2.wait_for_timeout(2500)
    pg2.evaluate("() => { var t = document.getElementById('text'); t.value = 'Labas'; document.getElementById('form').requestSubmit(); }")
    pg2.wait_for_timeout(3000)
    talk2 = pg2.evaluate("() => [...document.querySelectorAll('#talk .msg')].map(m => m.className + ': ' + m.textContent)")
    jr2 = pg2.evaluate("() => [...document.querySelectorAll('#journalList li')].map(l => l.textContent).join(' | ')")
    check("no touch yet: he says once how to get the voice", sum("bakstelėk bet kur" in t for t in talk2) == 1, talk2[-3:])
    check("no touch yet: not written down as a fault", "no_gesture" not in jr2, jr2)
    check("no touch yet: the answer is still shown", any("Atsakymas." in t for t in talk2), talk2[-3:])
    b.close()

bad = [n for n, ok in results if not ok]
print("\n%d/%d" % (len(results) - len(bad), len(results)))
sys.exit(1 if bad else 0)
