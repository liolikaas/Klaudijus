"""Humour (faked claude.ai viewer): a joke asked for comes at once, from his own world, without the day's mood;
jokes that landed are kept and come back as a callback at most once a day; flops are not tried again; guests and hard moments are left alone."""
import os, json, sys, time
from playwright.sync_api import sync_playwright
from atmintis import joined

SRC = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "index.html")
UID = "u_testas"
MP = "data/users/%s/memory" % UID
NOW = int(time.time() * 1000)
D = 864e5

FAKE = r"""
(function () {
  var store = window.__SEED || {}; window.__dbStore = store; window.__calls = [];
  function snap(p) { var d = store[p]; return { id: p.split('/').pop(), exists: !!d, data: function () { return d ? JSON.parse(JSON.stringify(d)) : undefined; } }; }
  var db = { doc: function (p) { return { id: p.split('/').pop(), path: p, get: function () { return Promise.resolve(snap(p)); },
    set: function (b) { store[p] = JSON.parse(JSON.stringify(b)); return Promise.resolve(); }, delete: function () { delete store[p]; return Promise.resolve(); } }; } };
  function sample(input, o) {
    o = o || {};
    if (typeof input === 'string') return Promise.resolve({ text: 'Mhm.', truncated: false });
    var first = input[0].content;
    if (input.length === 1 && first.indexOf('Tu esi pokalbio skirstytojas') === 0) { window.__routePrompt = first; return Promise.resolve({ text: window.__ROUTE || '{}', truncated: false }); }
    if (input.length === 1) return Promise.resolve({ text: '- x', truncated: false });
    window.__calls.push({ input: input, tier: o.modelTier, keys: Object.keys(o) });
    var text = '[joy] Atsakymas su pokštu.'; if (o.onText) o.onText({ text: text, delta: text });
    return Promise.resolve({ text: text, truncated: false });
  }
  sample.limits = function () { return Promise.resolve({ maxPromptBytes: 262144, tools: { maxCount: 20 } }); };
  var tts = { speak: function () { return Promise.resolve(); }, add: function () { return Promise.resolve(); }, stop: function () {}, onState: function () {}, onLine: function () {}, onPosition: function () {}, pause: function () {}, resume: function () {}, setRate: function () {} };
  var user = { id: function () { return Promise.resolve('u_testas'); } };
  window.claude = { use: function (n) { return new Promise(function (r) { setTimeout(function () { r(n === 'sample' ? sample : n === 'db' ? db : n === 'user' ? user : n === 'tts' ? tts : null); }, 20); }); } };
})();
"""
SETTINGS = {"user": "Tomas", "voiceOn": False, "narrate": False, "ambient": False, "nudge": "off", "muse": False, "dayMood": True}
results = []


def check(name, ok, info=""):
    results.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  <<" + str(info)[:400] + ">>"))


def mem(**kw):
    m = {"notes": ["[projektas] Stato saulės elektrinę ant tvarto stogo", "[žmogus] Rasa yra jo sesuo", "[jausmas] Liūdna dėl darbo"], "noteT": {"[projektas] Stato saulės elektrinę ant tvarto stogo": NOW - D},
         "history": [{"role": "user", "content": "Inverteris vėl pypsi", "t": NOW - 120000}, {"role": "assistant", "content": "[calm] Inverteris pypsi, nes ilgisi tavęs.", "t": NOW - 110000}],
         "episodes": [{"d": "2026-11-28", "imp": 3, "text": "Visą dieną derino inverterio nustatymus", "t": NOW - D}],
         "_at": NOW - 3600000, "reflectAt": NOW, "sinceReflect": 0}
    m.update(kw)
    return m


def route(**kw):
    r = {"kisenes": [], "zodziai": [], "nuotaika": "linksmas", "skuba": False, "tonas": "juokauja", "sunku": False, "reakcija": "neutralu", "humoras": "nebuvo", "juokelio": False}
    r.update(kw)
    return json.dumps(r, ensure_ascii=False)


def run(pw):
    b = pw.chromium.launch(**({"executable_path": r"C:\Program Files\Google\Chrome\Application\chrome.exe"} if os.path.exists(r"C:\Program Files\Google\Chrome\Application\chrome.exe") else {}), headless=True)
    errors = []

    def go(memdoc, rt):
        ctx = b.new_context()
        # the page's web fonts are not needed here, and a slow font server holds back the load event (goto timed out)
        ctx.route(lambda u: u.startswith("https://fonts.googleapis.com/") or u.startswith("https://fonts.gstatic.com/"), lambda r: r.abort())
        seed = {MP: memdoc, "data/users/%s/settings" % UID: dict(SETTINGS, _at=NOW - 3600000)}
        ctx.add_init_script("window.__SEED = %s; window.__ROUTE = %s;" % (json.dumps(seed, ensure_ascii=False), json.dumps(rt, ensure_ascii=False)))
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
        c = page.evaluate("() => window.__calls")
        return c[-1]["input"][0]["content"] if c else ""

    def stored(page):
        return joined(page.evaluate("() => window.__dbStore"), MP)

    # J1 asked for a joke: at once, from his world, no day mood, no proverbs
    ctx, page = go(mem(), route(juokelio=True))
    lead = ask(page, "Papasakok ką nors juokingo")
    check("J1 joke asked: told to say it at once", "Jis prašo juokelio. Papasakok jį IŠ KARTO" in lead, lead[-1500:])
    check("J1 material from his life (notes, not his sore days)", "Medžiaga iš jo gyvenimo" in lead and "saulės elektrinę ant tvarto" in lead and "derino inverterio" not in lead.split("Medžiaga iš jo gyvenimo")[-1].split("\n\n")[0], lead[-1500:])
    check("J1 laughs with him, not at him", "KARTU su juo, ne iš jo" in lead)
    check("J1 feelings are not joke material", "Liūdna dėl darbo" not in lead.split("Medžiaga iš jo gyvenimo")[-1].split("\n\n")[0])
    check("J1 day mood and proverbs stay out", "Tavo šiandienos nuotaika" not in lead and "Kalbi gyva, sodria lietuvių kalba" not in lead)
    check("J1 length follows the joke, no hard cap", "tiek, kiek reikia puantai" in lead and "iki 50 žodžių" not in lead)
    c = page.evaluate("() => window.__calls")[-1]
    check("J8 a joke gets the stronger model, without unknown options", c["tier"] == "default" and "boost" not in c["keys"], c)

    ctx.close()

    # J1b the words alone are enough, even when the router is late or says nothing
    ctx, page = go(mem(), "{}")
    lead = ask(page, "Pralinksmink mane kuo nors")
    check("J1b request seen from his words", "Jis prašo juokelio" in lead)
    ctx.close()

    # J2 a joke that landed is kept, without its mood tag
    ctx, page = go(mem(), route(reakcija="patiko", pastaba="juokėsi", humoras="pavyko"))
    ask(page, "Cha cha, gera")
    js = stored(page).get("jokes", [])
    check("J2 landed joke kept", js and js[-1]["a"] == "Inverteris pypsi, nes ilgisi tavęs.", js)
    ctx.close()

    # J3 an old joke that landed comes back as a callback, at most once a day
    old = [{"t": NOW - 3 * D, "a": "Tavo inverteris turi daugiau nuotaikų nei aš", "why": "juokėsi"}]
    ctx, page = go(mem(jokes=old), route())
    lead = ask(page, "Ką tu, šposininke")
    check("J3 callback offered", "patiko šis tavo pokštas: „Tavo inverteris turi daugiau nuotaikų nei aš“" in lead, lead[-800:])
    lead = ask(page, "Ir dar?")
    check("J3 not again the same day", "patiko šis tavo pokštas" not in lead)
    check("J3 the day of the callback is kept", stored(page).get("jokeCall", 0) > NOW - 60000)
    ctx.close()

    # J4 a fresh joke (less than a day) is not called back yet; flops are named so they are not tried again
    ctx, page = go(mem(jokes=[{"t": NOW - 3600000, "a": "Šviežias pokštas", "why": ""}], flops=[{"t": NOW - D, "a": "Juodoji skylė įeina į barą", "why": "nejuokinga"}]), route())
    lead = ask(page, "Na ir kas toliau, juokdary")
    check("J4 fresh joke not called back", "Šviežias pokštas" not in lead)
    check("J4 flop named", "tokių nebekartok: „Juodoji skylė įeina į barą“ (nejuokinga)" in lead, lead[-600:])
    ctx.close()

    # J5 a flop is stored
    ctx, page = go(mem(), route(reakcija="nepatiko", pastaba="nejuokinga", humoras="nepavyko"))
    ask(page, "Nejuokinga")
    fl = stored(page).get("flops", [])
    check("J5 flop stored", fl and fl[-1]["a"].startswith("Inverteris pypsi") and fl[-1]["why"] == "nejuokinga", fl)
    ctx.close()

    # J6 a guest: no owner's episodes as material, no callbacks, guest's laughter does not teach him
    g = {"name": "Ona", "rel": "sesuo", "since": NOW - 60000, "lastAt": NOW - 30000, "start": 0}
    ctx, page = go(mem(speaker=g, jokes=old), route(juokelio=True, humoras="pavyko"))
    lead = ask(page, "Papasakok juokelį")
    check("J6 guest: no owner's episodes, no callback", "derino inverterio" not in lead and "patiko šis tavo pokštas" not in lead, lead[-800:])
    check("J6 guest laughter not stored", len(stored(page).get("jokes", [])) == 1)
    ctx.close()

    # J7 hard moment: no joke even if words ask for one; plain talk: no joke lines at all
    ctx, page = go(mem(), route(sunku=True, nuotaika="liūdnas", tonas="atvirauja", juokelio=True))
    lead = ask(page, "Papasakok ką nors juokingo, nes viskas blogai")
    check("J7 hard moment: no joke instruction", "Jis prašo juokelio" not in lead and "Jam dabar sunku" in lead)
    ctx.close()
    ctx, page = go(mem(jokes=old), route(tonas="rimtai", nuotaika="ramus"))
    lead = ask(page, "Kiek kainuoja baterija?")
    check("J7 plain question: no joke lines", "juokelio" not in lead and "patiko šis tavo pokštas" not in lead)
    check("J8 a plain answer stays on the fast model", page.evaluate("() => window.__calls")[-1]["tier"] == "quick")
    ctx.close()

    check("no page errors", not errors, errors)
    b.close()


with sync_playwright() as pw:
    run(pw)
fails = [n for n, ok in results if not ok]
print("\n%d/%d passed" % (len(results) - len(fails), len(results)))
