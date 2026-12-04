"""Phase 3, learning from his own answers (faked claude.ai viewer): reactions read by the router, the next answer
adjusting, self-critique turning into candidate lessons, promotion only on a second, separate moment, limits and expiry."""
import os, json, sys, time
from playwright.sync_api import sync_playwright
from atmintis import joined, view, is_mem_path, Cloud

SRC = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "index.html")
UID = "u_testas"
MP = "data/users/%s/memory" % UID
NOW = int(time.time() * 1000)
D = 864e5

FAKE = r"""
(function () {
  var store = window.__SEED || {}; window.__dbStore = store; window.__calls = [];
  function snap(p) { var d = store[p]; return { id: p.split('/').pop(), exists: !!d, data: function () { return d ? JSON.parse(JSON.stringify(d)) : undefined; }, metadata: { fromCache: false, hasPendingWrites: false } }; }
  var db = { doc: function (p) { return { id: p.split('/').pop(), path: p, get: function () { return Promise.resolve(snap(p)); },
    set: function (b) { store[p] = JSON.parse(JSON.stringify(b)); return Promise.resolve(); }, delete: function () { delete store[p]; return Promise.resolve(); } }; } };
  function sample(input, o) {
    o = o || {};
    if (typeof input === 'string') return Promise.resolve({ text: 'Mhm.', truncated: false });
    var first = input[0].content;
    if (input.length === 1 && first.indexOf('Tu esi pokalbio skirstytojas') === 0) { window.__routePrompt = first; return Promise.resolve({ text: window.__ROUTE || '{}', truncated: false }); }
    if (input.length === 1 && first.indexOf('ramiai apmąstai') !== -1) { window.__reflPrompts = (window.__reflPrompts || []).concat([first]); var r = (window.__REFL || []).shift() || '### AŠ\\nx\\n### JIS\\nx'; return Promise.resolve({ text: r, truncated: false }); }
    if (input.length === 1) return Promise.resolve({ text: '- x', truncated: false });
    window.__calls.push({ input: input });
    var text = '[calm] Atsakymas.'; if (o.onText) o.onText({ text: text, delta: text });
    return Promise.resolve({ text: text, truncated: false });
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
    m = {"notes": ["Dirba prie platformos"], "noteT": {}, "history": [
        {"role": "user", "content": "Kiek kainuoja saulės elektrinė?", "t": NOW - 120000},
        {"role": "assistant", "content": "Ilgas ilgas atsakymas apie saulės elektrines su daugybe detalių ir įžangų.", "t": NOW - 110000}],
        "_at": NOW - 3600000, "reflectAt": NOW, "sinceReflect": 0}
    m.update(kw)
    return m


def run(pw):
    b = pw.chromium.launch(**({"executable_path": r"C:\Program Files\Google\Chrome\Application\chrome.exe"} if os.path.exists(r"C:\Program Files\Google\Chrome\Application\chrome.exe") else {}), headless=True)
    errors = []

    def go(memdoc, route="{}", refl=None):
        ctx = b.new_context()
        # the page's web fonts are not needed here, and a slow font server holds back the load event (goto timed out)
        ctx.route(lambda u: u.startswith("https://fonts.googleapis.com/") or u.startswith("https://fonts.gstatic.com/"), lambda r: r.abort())
        seed = {MP: memdoc, "data/users/%s/settings" % UID: dict(SETTINGS, _at=NOW - 3600000)}
        ctx.add_init_script("window.__SEED = %s; window.__ROUTE = %s; window.__REFL = %s;" % (json.dumps(seed, ensure_ascii=False), json.dumps(route, ensure_ascii=False), json.dumps(refl or [], ensure_ascii=False)))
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

    R_BAD = json.dumps({"kisenes": [], "zodziai": [], "nuotaika": "susinervinęs", "skuba": True, "tonas": "dalykiškai", "sunku": False, "reakcija": "nepatiko", "pastaba": "per ilgai, prašė tik kainos"}, ensure_ascii=False)
    R_FIX = json.dumps({"kisenes": [], "zodziai": [], "nuotaika": "ramus", "skuba": False, "tonas": "rimtai", "sunku": False, "reakcija": "pataise", "pastaba": "kalbėjo apie 8 kW, ne 5 kW"}, ensure_ascii=False)
    R_OK = json.dumps({"kisenes": [], "zodziai": [], "nuotaika": "ramus", "skuba": False, "tonas": "rimtai", "sunku": False, "reakcija": "neutralu"}, ensure_ascii=False)

    # M1 an implicit "too long" is read, kept and acted on in the very next answer
    ctx, page = go(mem(), R_BAD)
    lead = ask(page, "Ech, per ilgai. Tik kainą sakyk.")
    rp = page.evaluate("() => window.__routePrompt || ''")
    check("M1 router asked about his reaction", "reakcija" in rp and "Ilgas ilgas atsakymas" in rp, rp[-500:])
    sg = stored(page).get("signals", [])
    check("M1 signal stored with what was asked and answered", sg and sg[-1]["k"] == "nepatiko" and "saulės elektrinė" in sg[-1]["q"] and sg[-1]["a"].startswith("Ilgas ilgas"), sg)
    check("M1 next answer told to change", "Tavo ankstesnis atsakymas jam nepatiko (per ilgai, prašė tik kainos)" in lead, lead[-800:])
    ctx.close()

    # M2 a correction is accepted plainly
    ctx, page = go(mem(), R_FIX)
    lead = ask(page, "Ne, aš sakiau 8 kW, ne 5.")
    check("M2 correction noted", "Jis tave pataisė (kalbėjo apie 8 kW, ne 5 kW)" in lead)
    ctx.close()

    # M3 a neutral reaction leaves nothing behind
    ctx, page = go(mem(), R_OK)
    lead = ask(page, "O kiek atsipirks?")
    check("M3 neutral: no signal, no line", not stored(page).get("signals") and "ankstesnis atsakymas" not in lead)
    ctx.close()

    # M4 a guest's reaction does not teach him
    ctx, page = go(mem(speaker={"name": "Ona", "rel": "sesuo", "since": NOW - 60000, "lastAt": NOW - 30000, "start": 0}), R_BAD)
    ask(page, "Per ilgai kalbi")
    check("M4 guest reaction not stored", not stored(page).get("signals"))
    ctx.close()

    # M5 self-critique: one mistake is a candidate; the same moment seen again by an overlapping look (the next
    # reflection) is still one mistake; a second, separate moment makes it a rule
    refl1 = """### AŠ
Aš esu kandus kosminis pašnekovas, mėgstu trumpus atsakymus.
### JIS
Jis skuba ir nemėgsta ilgų įžangų, kai klausia kainos.
### KLAUSIMAI
- Kodėl pasirinkai saulės energiją? | įdomu
### SAVIKRITIKA
- Kai jis klausia kainos, iškart sakyk skaičių be įžangos | ilga įžanga apie inverterius ir jų rūšis
- Mažiau juokauk apie juodąsias skyles | -
### PASAKOJAU
-"""
    refl2 = """### AŠ
Aš esu kandus kosminis pašnekovas, mėgstu trumpus atsakymus.
### JIS
Jis skuba ir nemėgsta ilgų įžangų, kai klausia kainos.
### SAVIKRITIKA
- Klausiant kainos, sakyk skaičių iškart, be įžangų | vėl ta ilga įžanga apie inverterių rūšis
### PASAKOJAU
-"""
    refl3 = """### AŠ
Aš esu kandus kosminis pašnekovas, mėgstu trumpus atsakymus.
### JIS
Jis skuba ir nemėgsta ilgų įžangų, kai klausia kainos.
### SAVIKRITIKA
- Klausiant kainos, skaičių sakyk iškart be įžangų | ilga įžanga apie baterijų chemiją prieš kainą
### PASAKOJAU
-"""
    hist = [{"role": "user", "content": "Kiek kainuoja inverteris?", "t": NOW - 3 * 3600000},
            {"role": "assistant", "content": "Ilga įžanga apie inverterius ir jų rūšis, o kaina tik pabaigoje.", "t": NOW - 3 * 3600000 + 1000},
            {"role": "user", "content": "Aišku. O kiek kainuoja baterija?", "t": NOW - 600000},
            {"role": "assistant", "content": "Ilga įžanga apie baterijų chemiją, o kaina tik pabaigoje.", "t": NOW - 599000},
            {"role": "user", "content": "Gerai", "t": NOW - 300000},
            {"role": "assistant", "content": "Mhm.", "t": NOW - 299000}]
    ctx, page = go(mem(history=hist, sinceReflect=8, reflectAt=0, signals=[{"t": NOW - 60000, "k": "nepatiko", "why": "per ilgai", "q": "Kiek kainuoja?", "a": "Ilgas atsakymas"}]), R_OK, [refl1, refl2, refl3])
    ask(page, "pasikalbam", wait=5500)
    st = stored(page)
    rp = (page.evaluate("() => window.__reflPrompts || []") or [""])[-1]
    check("M5 reflection asked for self-critique with his reactions", "### SAVIKRITIKA" in rp and "nepatiko (per ilgai)" in rp, rp[-600:])
    check("M5 first sighting stays a candidate", len(st.get("cand", [])) == 2 and not any(n.startswith("[pamoka]") for n in st["notes"]), (st.get("cand"), st["notes"]))
    check("M5 curiosity and told still parsed", any("saulės energiją" in c["q"] for c in st.get("curious", [])))
    page.evaluate("() => { document.getElementById('reflectNow').click(); }")
    page.wait_for_timeout(1500)
    st = stored(page)
    c0 = [c for c in st.get("cand", []) if "kainos" in c["text"]]
    check("M5 the same moment seen again stays a candidate", c0 and c0[0]["n"] == 2 and not any(n.startswith("[pamoka]") for n in st["notes"]), (st.get("cand"), st["notes"]))
    page.evaluate("() => { document.getElementById('reflectNow').click(); }")
    page.wait_for_timeout(1500)
    st = stored(page)
    pam = [n for n in st["notes"] if n.startswith("[pamoka]")]
    check("M5 a second, separate moment makes it an active lesson", len(pam) == 1 and "kainos" in pam[0], (pam, st.get("cand")))
    check("M5 the other candidate keeps waiting", len(st.get("cand", [])) == 1 and "juodąsias" in st["cand"][0]["text"], st.get("cand"))
    check("M5 journal records the new rule", any(j["k"] == "pamoka" for j in st.get("journal", [])), st.get("journal"))
    ctx.close()

    # M6 at most 8 active lessons; an old unconfirmed candidate fades
    eight = ["[pamoka] sena pamoka nr %d apie kalbėjimą" % i for i in range(8)]
    old_c = [{"text": "Senas kandidatas apie orus ir lietų", "ev": "", "n": 1, "t": NOW - 40 * D, "last": NOW - 40 * D},
             {"text": "Klausiant kainos sakyk skaičių iškart be įžangų", "ev": "", "n": 1, "t": NOW - D, "last": NOW - D}]
    refl3 = "### AŠ\nAš esu kandus kosminis pašnekovas, mėgstu trumpus atsakymus.\n### JIS\nJis skuba ir nemėgsta ilgų įžangų.\n### SAVIKRITIKA\n- Kai klausia kainos, skaičių sakyk iškart | dar kartą\n### PASAKOJAU\n-"
    ctx, page = go(mem(history=hist, notes=["Dirba prie platformos"] + eight, sinceReflect=8, reflectAt=0, cand=old_c), R_OK, [refl3])
    ask(page, "pasikalbam", wait=5500)
    st = stored(page)
    pam = [n for n in st["notes"] if n.startswith("[pamoka]")]
    check("M6 still 8 active lessons, newest in, oldest out", len(pam) == 8 and any("kainos" in n for n in pam) and "[pamoka] sena pamoka nr 0 apie kalbėjimą" not in pam, pam)
    check("M6 replaced lesson folded, not lost", any("sena pamoka nr 0" in f for f in st.get("fold", [])), st.get("fold"))
    check("M6 40-day-old candidate faded", not any("orus" in c["text"] for c in st.get("cand", [])), st.get("cand"))
    ctx.close()

    check("no page errors", not errors, errors)
    b.close()


with sync_playwright() as pw:
    run(pw)
fails = [n for n, ok in results if not ok]
print("\n%d/%d passed" % (len(results) - len(fails), len(results)))
