"""Room for the memory (faked claude.ai viewer): the memory is split into a core, the talk, episodes, an archive and one
document per pocket; old all-in-one documents still load; nothing is ever written over 256 KiB; what had to be cut is said;
a pocket keeps its own room; unchanged pockets are not rewritten; a stalled learning is written down and said."""
import os, json, sys, time
from playwright.sync_api import sync_playwright
from atmintis import joined, PART_IDS

SRC = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "index.html")
UID = "u_testas"
BASE = "data/users/%s/" % UID
MP = BASE + "memory"
NOW = int(time.time() * 1000)
H = 36e5
LIMIT = 256 * 1024

FAKE = r"""
(function () {
  var store = window.__SEED || {}; window.__dbStore = store; window.__writes = [];
  function snap(p) { var d = store[p]; return { id: p.split('/').pop(), exists: !!d, data: function () { return d ? JSON.parse(JSON.stringify(d)) : undefined; } }; }
  var db = { doc: function (p) { return { id: p.split('/').pop(), path: p, get: function () { return Promise.resolve(snap(p)); },
    set: function (b) {
      var size = new TextEncoder().encode(JSON.stringify(b)).length;
      window.__writes.push({ p: p, size: size });
      if (window.__FAILCODE) { var e = new Error('x'); e.code = window.__FAILCODE; return Promise.reject(e); }
      if (size > 262144) { var e2 = new Error('too big'); e2.code = 'invalid_argument'; return Promise.reject(e2); }
      store[p] = JSON.parse(JSON.stringify(b)); return Promise.resolve(); },
    delete: function () { delete store[p]; return Promise.resolve(); } }; } };
  function sample(input, o) {
    o = o || {};
    if (typeof input === 'string') return Promise.resolve({ text: 'Mhm.', truncated: false });
    var first = input[0].content;
    if (input.length === 1 && first.indexOf('Tu esi pokalbio skirstytojas') === 0) return Promise.resolve({ text: '{}', truncated: false });
    if (input.length === 1 && first.indexOf('ramiai apmąstai') !== -1) { window.__reflN = (window.__reflN || 0) + 1; return window.__REFL_FAIL ? Promise.reject({ code: 'rate_limited', message: 'per daug' }) : Promise.resolve({ text: '### AŠ\nAš esu kandus kosminis pašnekovas ir mėgstu trumpus atsakymus.\n### JIS\nJis skuba ir nemėgsta ilgų įžangų, kai klausia kainos.', truncated: false }); }
    if (input.length === 1) return Promise.resolve({ text: '- x', truncated: false });
    var last = input[input.length - 1].content, m = /TOOL (\w+) (\{.*\})/.exec(typeof last === 'string' ? last : '');
    var p = Promise.resolve();
    if (m && o.tools) { var t = o.tools.filter(function (x) { return x.name === m[1]; })[0]; if (t) p = Promise.resolve(t.execute(JSON.parse(m[2]), { signal: new AbortController().signal })).catch(function (e) { window.__toolErr = String(e); }); }
    return p.then(function () { var text = '[calm] Atsakymas.'; if (o.onText) o.onText({ text: text, delta: text }); return { text: text, truncated: false }; });
  }
  sample.limits = function () { return Promise.resolve({ maxPromptBytes: 262144, tools: { maxCount: 20 } }); };
  var tts = { speak: function () { return Promise.resolve(); }, add: function () { return Promise.resolve(); }, stop: function () {}, onState: function () {}, onLine: function () {}, onPosition: function () {}, pause: function () {}, resume: function () {}, setRate: function () {} };
  var user = { id: function () { return Promise.resolve('u_testas'); } };
  window.claude = { use: function (n) { return new Promise(function (r) { setTimeout(function () { r(n === 'sample' ? sample : n === 'db' ? db : n === 'user' ? user : n === 'tts' ? tts : null); }, 20); }); } };
})();
"""
SETTINGS = {"user": "Tomas", "voiceOn": False, "narrate": False, "ambient": False, "nudge": "off", "muse": False, "dayMood": False}
results = []


def check(name, ok, info=""):
    results.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  <<" + str(info)[:300] + ">>"))


def mem(**kw):
    m = {"notes": ["Dirba prie platformos", "[žmogus] Rasa yra jo sesuo", "[aš] Mėgstu juodąsias skyles"], "noteT": {"Dirba prie platformos": NOW - H},
         "history": [{"role": "user", "content": "labas", "t": NOW - 120000}, {"role": "assistant", "content": "Sveikas.", "t": NOW - 110000}],
         "summary": "Santrauka.", "self": "Aš esu Klaudijus.", "_at": NOW - H, "reflectAt": NOW, "sinceReflect": 0}
    m.update(kw)
    return m


def run(pw):
    b = pw.chromium.launch(**({"executable_path": r"C:\Program Files\Google\Chrome\Application\chrome.exe"} if os.path.exists(r"C:\Program Files\Google\Chrome\Application\chrome.exe") else {}), headless=True)
    errors = []

    def go(seed_mem=None, extra=None, init=""):
        ctx = b.new_context()
        # the page's web fonts are not needed here, and a slow font server holds back the load event (goto timed out)
        ctx.route(lambda u: u.startswith("https://fonts.googleapis.com/") or u.startswith("https://fonts.gstatic.com/"), lambda r: r.abort())
        seed = {BASE + "settings": dict(SETTINGS, _at=NOW - H)}
        if seed_mem is not None:
            seed[MP] = seed_mem
        seed.update(extra or {})
        ctx.add_init_script("window.__SEED = %s;%s" % (json.dumps(seed, ensure_ascii=False), init))
        ctx.add_init_script(FAKE)
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto("file:///" + SRC.replace("\\", "/"))
        page.wait_for_timeout(1200)
        return ctx, page

    def ask(page, q, wait=1200):
        page.fill("#text", q)
        page.evaluate("() => document.getElementById('form').requestSubmit()")
        page.wait_for_timeout(wait)

    def store(page):
        return page.evaluate("() => window.__dbStore")

    def writes(page):
        return page.evaluate("() => window.__writes")

    def talk(page):
        return page.evaluate("() => document.getElementById('talk').textContent")

    def health(page):
        return page.evaluate("() => Array.from(document.querySelectorAll('#healthList li')).map(l => l.textContent)")

    # V1 an old all-in-one memory loads, and the first save splits it into its parts
    ctx, page = go(mem())
    ask(page, "kaip sekasi?")
    st = store(page)
    core = st.get(MP, {})
    check("V1 core no longer carries notes or talk", "notes" not in core and "history" not in core and core.get("summary") == "Santrauka.", list(core.keys()))
    check("V1 talk has its own document", st.get(BASE + "mem_talk", {}).get("history", [{}])[-1].get("content") == "Atsakymas.")
    check("V1 each pocket has its own document", st.get(BASE + "mem_p_zmones", {}).get("notes") == ["[žmogus] Rasa yra jo sesuo"] and st.get(BASE + "mem_p_savastis", {}).get("notes") == ["[aš] Mėgstu juodąsias skyles"])
    j = joined(st, MP)
    check("V1 joined memory keeps note order and stamps", j["notes"] == mem()["notes"] and j["noteT"].get("Dirba prie platformos") == NOW - H, (j["notes"], j.get("noteT")))
    # V2 the next answer does not rewrite pockets that did not change
    w0 = len(writes(page))
    ask(page, "o dabar?")
    new = [w["p"].split("/")[-1] for w in writes(page)[w0:]]
    check("V2 unchanged pockets not rewritten", "mem_talk" in new and "memory" in new and not any(x.startswith("mem_p_") for x in new), new)
    ctx.close()

    # V3 a reload reads the split memory back whole (and a newer all-in-one core from an older app version wins over older parts)
    ctx, page = go(None, {k: v for k, v in st.items() if k.startswith(BASE + "mem") or k == MP})
    notes = page.evaluate("() => Array.from(document.querySelectorAll('#notes li')).map(l => l.textContent).join(' | ')")
    check("V3 split memory loads whole", "Rasa yra jo sesuo" in notes and "juodąsias" in notes, notes[:300])
    ctx.close()
    old = dict(mem(notes=["SENOS_PROGRAMOS faktas"]), _at=NOW + 60000)
    parts = {k: v for k, v in st.items() if k.startswith(BASE + "mem_")}
    ctx, page = go(old, parts)
    notes = page.evaluate("() => Array.from(document.querySelectorAll('#notes li')).map(l => l.textContent).join(' | ')")
    check("V3 newer all-in-one core wins over older parts", "SENOS_PROGRAMOS" in notes and "Rasa" not in notes, notes[:300])
    ctx.close()

    # V4 a huge talk never makes a document too big; the newest talk is kept; what was cut is said once
    hist = [{"role": "user" if i % 2 == 0 else "assistant", "content": ("klausimas %d " % i) + "ąčęėįšųūž" * 400, "t": NOW - 600000 + i} for i in range(118)]
    ctx, page = go(mem(history=hist))
    ask(page, "paskutinis klausimas")
    ws = writes(page)
    check("V4 every write fits in a document", ws and max(w["size"] for w in ws) <= LIMIT, max((w["size"] for w in ws), default=0))
    th = store(page).get(BASE + "mem_talk", {}).get("history", [])
    check("V4 newest talk kept word for word", th and th[-2]["content"] == "paskutinis klausimas" and th[-1]["content"] == "Atsakymas.", th[-2:])
    check("V4 cut of the talk is told", "Atminties dalis „pokalbis“ nebetilpo" in talk(page) and "kopija" not in talk(page), talk(page)[-300:])
    n_note = talk(page).count("nebetilpo")
    ask(page, "dar vienas")
    check("V4 and written in the journal", any(x["k"] == "vieta" and "pokalbis" in x["m"] for x in joined(store(page), MP).get("journal", [])), joined(store(page), MP).get("journal"))
    check("V4 the warning is not repeated the same day", talk(page).count("nebetilpo") == n_note)
    ctx.close()

    # V5 a full pocket folds its own oldest note, not another pocket's; 390 notes fit, no document over the limit
    many = ["[žmogus] Žmogus numeris %d gyvena Kaune ir dirba statybose" % i for i in range(200)] + ["Faktas apie jį numeris %d ąčęėįšųūž" % i for i in range(190)]
    ctx, page = go(mem(notes=many))
    ask(page, "TOOL remember {\"fact\": \"Petras yra jo kaimynas\", \"kind\": \"person\"}")
    ask(page, "kaip ten?")
    j = joined(store(page), MP)
    ppl = [n for n in j["notes"] if n.startswith("[žmogus]")]
    check("V5 pocket full: its own oldest folds", len(ppl) == 200 and "[žmogus] Petras yra jo kaimynas" in ppl and "[žmogus] Žmogus numeris 0 gyvena Kaune ir dirba statybose" not in ppl, len(ppl))
    check("V5 other pocket untouched", len([n for n in j["notes"] if n.startswith("Faktas")]) == 190, len([n for n in j["notes"] if n.startswith("Faktas")]))
    check("V5 no document over the limit", max(w["size"] for w in writes(page)) <= LIMIT, max(w["size"] for w in writes(page)))
    ctx.close()

    # V6 removing the last note of a pocket empties that pocket's document (it does not come back after a reload)
    ctx, page = go(mem())
    ask(page, "TOOL forget {\"match\": \"Rasa yra jo sesuo\"}")
    ask(page, "gerai")
    st6 = store(page)
    check("V6 emptied pocket written empty", st6.get(BASE + "mem_p_zmones", {}).get("notes") == [], st6.get(BASE + "mem_p_zmones"))
    ctx.close()
    ctx, page = go(None, {k: v for k, v in st6.items() if k.startswith(BASE + "mem") or k == MP})
    notes = page.evaluate("() => Array.from(document.querySelectorAll('#notes li')).map(l => l.textContent).join(' | ')")
    check("V6 forgotten note stays forgotten", "Rasa" not in notes, notes[:200])
    ctx.close()

    # V7 a save the store refuses is said in the talk, with the reason, once
    ctx, page = go(mem(), init="window.__FAILCODE = 'quota_exceeded';")
    ask(page, "labas")
    ask(page, "ir vėl")
    t = talk(page)
    check("V7 refused save is said with its reason", "baigėsi vieta" in t and t.count("Negaliu išsaugoti") == 1, t[-300:])
    ctx.close()

    # V8 reflection that fails is written down; a long stall is said
    hist8 = [{"role": "user" if i % 2 == 0 else "assistant", "content": "pokalbis %d" % i, "t": NOW - 600000 + i} for i in range(10)]
    ctx, page = go(mem(history=hist8, sinceReflect=31, reflectAt=NOW - 9 * 24 * H), init="window.__REFL_FAIL = true;")
    ask(page, "pasikalbam", wait=8500)
    j = joined(store(page), MP)
    check("V8 failed reflection is in the journal", any(x["k"] == "apmąstymas" and "rate_limited" in x["m"] for x in j.get("journal", [])), j.get("journal"))
    check("V8 stalled learning is said", "nesimokau" in talk(page), talk(page)[-300:])
    ctx.close()

    # V9 the health list shows learning and room
    ctx, page = go(mem(signals=[{"t": NOW, "k": "nepatiko", "why": "x", "q": "a", "a": "b"}], cand=[{"text": "kandidatas apie kainas", "n": 1, "t": NOW, "last": NOW}]))
    ask(page, "labas")
    hl = " | ".join(health(page))
    check("V9 health shows reflection, lessons, reactions, saving and room",
          "Paskutinis apmąstymas" in hl and "1 laukia antro patvirtinimo" in hl and "nepatiko 1" in hl and "Išsaugota debesyje" in hl and "pokalbis:" in hl and "kišenė „žmonės“" in hl, hl)
    ctx.close()

    # V10 a daily backup of a huge memory still fits
    hist10 = [{"role": "user" if i % 2 == 0 else "assistant", "content": "ąčęėįšųūž" * 500, "t": NOW - 600000 + i} for i in range(118)]
    ctx, page = go(mem(history=hist10, _at=NOW - 30 * H))
    page.evaluate("() => { localStorage.setItem('asist.v2.sync', JSON.stringify({ uid: 'u_testas', bk: 'vakar' })); }")
    ask(page, "labas")
    bw = [w for w in writes(page) if "/backup_" in w["p"]]
    check("V10 backup written and within the limit", bw and max(w["size"] for w in bw) <= LIMIT, bw)
    ctx.close()

    check("no page errors", not errors, errors)
    b.close()


with sync_playwright() as pw:
    run(pw)
fails = [n for n, ok in results if not ok]
print("\n%d/%d passed" % (len(results) - len(fails), len(results)))
