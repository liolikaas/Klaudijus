"""He kept going back to the same old open matter ("ar jau sutvarkei namą?") and asked several questions in every answer.
Inside a faked claude.ai viewer this checks the prompt he gets:
- an open matter is not listed when the talk does not touch it, and is listed when it does
- an open matter is raised as an opening (PROGA) at most twice; then only he brings it up
- after two answers in a row that asked something, this one is told to ask nothing, and no question-type opening is offered
- otherwise: at most one question
- "Protingesnis mąstymas" in settings sends the answer to the fuller model (default stays quick); the router stays quick"""
import os, json, sys, time
from playwright.sync_api import sync_playwright

SRC = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "index.html")
URL = "file:///" + SRC.replace("\\", "/")
NOW = int(time.time() * 1000)
H, D = 3600 * 1000, 864e5
BASE = "data/users/u_testas/"
OPEN = "[neužbaigta] Sutvarkyti namo stogą"
NOTES = ["Gyvena Panevėžyje", "Turi Teslą", "[žmogus] Petras yra jo brolis", OPEN]


def nid(n):
    h = 5381
    for ch in n:
        h = ((h << 5) + h + ord(ch)) & 0xFFFFFFFF
    out, digits = "", "0123456789abcdefghijklmnopqrstuvwxyz"
    while True:
        out = digits[h % 36] + out
        h //= 36
        if not h:
            return out


def seed(history, ask_n=0, asked_at=0, smart=None):
    m = {"_at": NOW - H, "notes": NOTES, "noteT": {n: NOW - 10 * D for n in NOTES}, "history": history, "self": "Aš esu Klaudijus.",
         "askN": {nid(OPEN): ask_n} if ask_n else {}, "noteAsk": {OPEN: asked_at} if asked_at else {}}
    st = {"_at": NOW - H, "user": "Dalius", "voiceOn": False, "narrate": False, "ambient": False, "nudge": "off", "muse": False, "dayMood": False}
    if smart is not None:
        st["smart"] = smart
    return {BASE + "memory": m, BASE + "settings": st}


FAKE = r"""
(function () {
  var store = window.__SEED || {}; window.__calls = [];
  function snap(p) { var d = store[p]; return { id: p.split('/').pop(), exists: !!d, data: function () { return d ? JSON.parse(JSON.stringify(d)) : undefined; } }; }
  var db = { doc: function (p) { return { id: p.split('/').pop(), path: p, get: function () { return Promise.resolve(snap(p)); }, set: function (b) { store[p] = JSON.parse(JSON.stringify(b)); return Promise.resolve(); } }; } };
  function sample(input, o) {
    o = o || {};
    if (typeof input === 'string') return Promise.resolve({ text: 'Mhm.', truncated: false });
    var first = input[0].content;
    if (input.length === 1 && first.indexOf('Tu esi pokalbio skirstytojas') === 0) { window.__routerTier = o.modelTier; return Promise.resolve({ text: window.__ROUTE || '{}', truncated: false }); }
    if (input.length === 1) return Promise.resolve({ text: '- x', truncated: false });
    window.__calls.push({ prompt: (o.system || '') + '\n' + input.map(function (m) { return typeof m.content === 'string' ? m.content : ''; }).join('\n'), tier: o.modelTier });
    return Promise.resolve({ text: '[calm] Gerai.', truncated: false });
  }
  sample.limits = function () { return Promise.resolve({ maxPromptBytes: 262144, tools: { maxCount: 20 } }); };
  var user = { id: function () { return Promise.resolve('u_testas'); } };
  window.claude = { use: function (n) { return new Promise(function (r) { setTimeout(function () { r(n === 'sample' ? sample : n === 'db' ? db : n === 'user' ? user : null); }, 20); }); } };
})();
"""
results = []


def check(name, ok, info=""):
    results.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  <<" + str(info)[:300] + ">>"))


def run(b, sd, q, route=None):
    ctx = b.new_context()
    ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith("file:") else r.abort())
    ctx.add_init_script("window.__SEED = %s; window.__ROUTE = %s;" % (json.dumps(sd, ensure_ascii=False), json.dumps(json.dumps(route or {}))))
    ctx.add_init_script(FAKE)
    pg = ctx.new_page()
    pg.goto(URL)
    pg.wait_for_timeout(1500)
    pg.fill("#text", q)
    pg.evaluate("() => document.getElementById('form').requestSubmit()")
    for _ in range(80):
        pg.wait_for_timeout(100)
        if pg.evaluate("() => window.__calls.length"):
            break
    c = pg.evaluate("() => window.__calls")
    rt = pg.evaluate("() => window.__routerTier")
    store = pg.evaluate("() => window.__SEED")
    ctx.close()
    return (c[-1] if c else {"prompt": "", "tier": None}), rt, store


QHIST = [{"role": "user", "content": "kaip tu", "t": NOW - 5 * 60000}, {"role": "assistant", "content": "Normaliai. O tu ką veiki?", "t": NOW - 4 * 60000},
         {"role": "user", "content": "nieko", "t": NOW - 3 * 60000}, {"role": "assistant", "content": "Nieko? Gal stogą jau sutvarkei?", "t": NOW - 2 * 60000}]
CALM = [{"role": "user", "content": "kaip tu", "t": NOW - 5 * 60000}, {"role": "assistant", "content": "Normaliai, kaip visada.", "t": NOW - 4 * 60000}]
OLD = [{"role": "user", "content": "labas", "t": NOW - 30 * H}, {"role": "assistant", "content": "Sveikas.", "t": NOW - 30 * H}]

with sync_playwright() as p:
    b = p.chromium.launch()
    c, rt, _ = run(b, seed(QHIST), "Ką tu sakai")
    check("a remark that does not touch it: the open matter is not in the prompt", "Sutvarkyti namo stogą" not in c["prompt"], c["prompt"][-400:])
    check("after two answers that asked: this one is told to ask nothing", "JOKIO klausimo" in c["prompt"], "")
    check("by default the answer stays on the quick model", c["tier"] == "quick", c["tier"])
    c, rt, _ = run(b, seed(CALM, smart=True), "Ką tu sakai")
    check("'Protingesnis mąstymas' on: the answer goes to the fuller model", c["tier"] == "default", c["tier"])
    check("'Protingesnis mąstymas' on: the router stays quick", rt == "quick", rt)
    c, _, _ = run(b, seed(CALM), "O kaip ten tas stogas?")
    check("he mentions it: the open matter is in the prompt", "Sutvarkyti namo stogą" in c["prompt"], "")
    check("otherwise: at most one question", "daugiausia vienas klausimas" in c["prompt"] and "JOKIO klausimo" not in c["prompt"], "")
    c, _, st = run(b, seed(OLD), "Labas")
    check("coming back after a day: the open matter may be raised once (PROGA)", "PROGA (neužbaigtas reikalas)" in c["prompt"], c["prompt"][-600:])
    m = st[BASE + "memory"]
    check("raising it is counted", (m.get("askN") or {}).get(nid(OPEN)) == 1, m.get("askN"))
    c, _, _ = run(b, seed(OLD, ask_n=1, asked_at=NOW - 4 * D), "Labas")
    check("asked once 4 days ago: not again yet (9 days)", "PROGA (neužbaigtas reikalas)" not in c["prompt"], "")
    c, _, _ = run(b, seed(OLD, ask_n=2, asked_at=NOW - 30 * D), "Labas")
    check("asked twice: never raised again by him", "PROGA (neužbaigtas reikalas)" not in c["prompt"], "")
    b.close()

bad = [n for n, ok in results if not ok]
print("\n%d/%d" % (len(results) - len(bad), len(results)))
sys.exit(1 if bad else 0)
