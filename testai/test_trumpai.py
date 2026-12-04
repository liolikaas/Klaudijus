"""Answer length like a person (faked claude.ai viewer): a short remark gets a few words and no spoken opener;
the router's judgement of the needed length wins over the words; the old "always explain" rule is migrated."""
import os, json, sys, time
from playwright.sync_api import sync_playwright

SRC = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "index.html")
UID = "u_testas"
MP = "data/users/%s/memory" % UID
NOW = int(time.time() * 1000)

FAKE = r"""
(function () {
  var store = window.__SEED || {}; window.__dbStore = store; window.__calls = []; window.__singles = [];
  function snap(p) { var d = store[p]; return { id: p.split('/').pop(), exists: !!d, data: function () { return d ? JSON.parse(JSON.stringify(d)) : undefined; } }; }
  var db = { doc: function (p) { return { id: p.split('/').pop(), path: p, get: function () { return Promise.resolve(snap(p)); },
    set: function (b) { store[p] = JSON.parse(JSON.stringify(b)); return Promise.resolve(); }, delete: function () { delete store[p]; return Promise.resolve(); } }; } };
  function sample(input, o) {
    o = o || {};
    if (typeof input === 'string') return Promise.resolve({ text: 'Mhm.', truncated: false });
    var first = input[0].content;
    if (input.length === 1 && first.indexOf('Tu esi pokalbio skirstytojas') === 0) return Promise.resolve({ text: window.__ROUTE || '{}', truncated: false });
    if (input.length === 1) { window.__singles.push(first.slice(0, 200)); return Promise.resolve({ text: 'Na va', truncated: false }); }
    window.__calls.push({ input: input });
    var text = '[calm] Mhm.'; if (o.onText) o.onText({ text: text, delta: text });
    return Promise.resolve({ text: text, truncated: false });
  }
  sample.limits = function () { return Promise.resolve({ maxPromptBytes: 262144, tools: { maxCount: 20 } }); };
  var tts = { speak: function () { return Promise.resolve(); }, add: function () { return Promise.resolve(); }, stop: function () {}, onState: function () {}, onLine: function () {}, onPosition: function () {}, pause: function () {}, resume: function () {}, setRate: function () {} };
  var user = { id: function () { return Promise.resolve('u_testas'); } };
  window.claude = { use: function (n) { return new Promise(function (r) { setTimeout(function () { r(n === 'sample' ? sample : n === 'db' ? db : n === 'user' ? user : n === 'tts' ? tts : null); }, 20); }); } };
})();
"""
SETTINGS = {"user": "Tomas", "voiceOn": True, "narrate": True, "ambient": False, "nudge": "off", "muse": False, "dayMood": False}
results = []


def check(name, ok, info=""):
    results.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  <<" + str(info)[:400] + ">>"))


def mem():
    return {"notes": ["Dirba prie platformos"], "noteT": {}, "history": [
        {"role": "user", "content": "Kiek kainuoja baterija?", "t": NOW - 120000},
        {"role": "assistant", "content": "[calm] Apie tris tūkstančius.", "t": NOW - 110000}], "_at": NOW - 3600000, "reflectAt": NOW, "sinceReflect": 0}


def route(**kw):
    r = {"kisenes": [], "zodziai": [], "nuotaika": "ramus", "skuba": False, "tonas": "rimtai", "sunku": False, "reakcija": "neutralu", "humoras": "nebuvo", "juokelio": False}
    r.update(kw)
    return json.dumps(r, ensure_ascii=False)


def run(pw):
    b = pw.chromium.launch(**({"executable_path": r"C:\Program Files\Google\Chrome\Application\chrome.exe"} if os.path.exists(r"C:\Program Files\Google\Chrome\Application\chrome.exe") else {}), headless=True)
    errors = []

    def go(rt, settings=None):
        ctx = b.new_context()
        # the page's web fonts are not needed here, and a slow font server holds back the load event (goto timed out)
        ctx.route(lambda u: u.startswith("https://fonts.googleapis.com/") or u.startswith("https://fonts.gstatic.com/"), lambda r: r.abort())
        seed = {MP: mem(), "data/users/%s/settings" % UID: dict(settings or SETTINGS, _at=NOW - 3600000)}
        ctx.add_init_script("window.__SEED = %s; window.__ROUTE = %s;" % (json.dumps(seed, ensure_ascii=False), json.dumps(rt, ensure_ascii=False)))
        ctx.add_init_script(FAKE)
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto("file:///" + SRC.replace("\\", "/"))
        page.wait_for_timeout(1200)
        return ctx, page

    def ask(page, q, wait=1500):
        n0 = len(page.evaluate("() => window.__singles"))
        page.fill("#text", q)
        page.evaluate("() => document.getElementById('form').requestSubmit()")
        page.wait_for_timeout(wait)
        c = page.evaluate("() => window.__calls")
        openers = [x for x in page.evaluate("() => window.__singles")[n0:] if x.startswith("Tu esi balso asistentas")]
        return (c[-1]["input"][0]["content"] if c else ""), openers

    # L1 a short remark, router silent: a few words, and no spoken opener
    ctx, page = go("{}")
    lead, op = ask(page, "Aha, aišku")
    check("L1 short remark gets the few-words line", "Jis tik trumpai atsiliepė („Aha, aišku“)" in lead, lead[-900:])
    check("L1 no spoken opener before it", not op, op)
    check("L1 the general rule is person-like", "į repliką žodis ar keli, į paprastą klausimą vienas sakinys" in lead and "Neaiškink to, ko jis neklausė" in lead)
    check("L1 the old 1-4 anchor is gone", "dažniausiai 1–4 sakiniai" not in lead)
    # L2 a short question without a question mark is not a remark, and gets its opener
    lead, op = ask(page, "kiek kainuoja inverteris")
    check("L2 short question is not a remark", "trumpai atsiliepė" not in lead)
    check("L2 a real question keeps its spoken opener", len(op) == 1, op)
    ctx.close()

    # L3 the router's judgement wins: a longer agreement is a remark; a short "kodėl" is not
    ctx, page = go(route(ilgis="zodziai"))
    lead, _ = ask(page, "Gerai, tada taip ir darom rytoj")
    check("L3 router: longer agreement is a remark", "trumpai atsiliepė" in lead)
    ctx.close()
    ctx, page = go(route(ilgis="placiau"))
    lead, _ = ask(page, "ok")
    check("L3 router: placiau beats the short words", "trumpai atsiliepė" not in lead and "užtenka vieno sakinio" not in lead and "Čia gali kalbėti plačiau" in lead)
    check("L3 no hard sentence cap in the rules", "iki 4 sakinių" not in lead and "tiek, kiek reikia, kad mintis būtų pilna" in lead)
    ctx.close()
    ctx, page = go(route(ilgis="sakinys"))
    lead, _ = ask(page, "O kiek kainuotų su montavimu?")
    check("L4 router: one sentence", "Čia užtenka vieno sakinio." in lead)
    ctx.close()

    # L5 a joke request is never cut to a few words
    ctx, page = go(route(ilgis="zodziai", juokelio=True, tonas="juokauja"))
    lead, _ = ask(page, "Papasakok juokelį")
    check("L5 joke request not cut short", "trumpai atsiliepė" not in lead and "Jis prašo juokelio" in lead)
    ctx.close()

    # L6 the saved "always explain" rule is migrated
    old = dict(SETTINGS, rules="- Pirmiausia atsakyk tiesiai, tik tada trumpai paaiškink.\n- Nepataikauk.")
    ctx, page = go("{}", old)
    lead, _ = ask(page, "labas, kaip sekasi tau šiandien")
    check("L6 old rule replaced", "tik tada trumpai paaiškink" not in lead and "aiškink tik tada, kai klausiu „kodėl“ ar „kaip“" in lead, lead[:3000])
    ctx.close()

    check("no page errors", not errors, errors)
    b.close()


with sync_playwright() as pw:
    run(pw)
fails = [n for n, ok in results if not ok]
print("\n%d/%d passed" % (len(results) - len(fails), len(results)))
