"""The turn router (faked claude.ai viewer): pockets opened without shared words, mood shaping the answer,
a late or broken router never blocking it, feelings opened only when he talks about them."""
import os, json, sys, time
from playwright.sync_api import sync_playwright

SRC = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "index.html")
UID = "u_testas"
MP = "data/users/%s/memory" % UID
NOW = int(time.time() * 1000)
D = 864e5

FAKE = r"""
(function () {
  var store = window.__SEED || {}; window.__dbStore = store; window.__calls = []; window.__mainAt = [];
  function snap(p) { var d = store[p]; return { id: p.split('/').pop(), exists: !!d, data: function () { return d ? JSON.parse(JSON.stringify(d)) : undefined; }, metadata: { fromCache: false, hasPendingWrites: false } }; }
  var db = { doc: function (p) { return { id: p.split('/').pop(), path: p, get: function () { return Promise.resolve(snap(p)); },
    set: function (b) { store[p] = JSON.parse(JSON.stringify(b)); return Promise.resolve(); }, delete: function () { delete store[p]; return Promise.resolve(); } }; } };
  function sample(input, o) {
    o = o || {};
    if (typeof input === 'string') return Promise.resolve({ text: 'Mhm.', truncated: false });
    var first = input[0].content;
    if (input.length === 1 && first.indexOf('Tu esi pokalbio skirstytojas') === 0) {
      window.__routePrompt = first;
      var d = window.__ROUTE_DELAY || 0, t = window.__ROUTE || '{}';
      return new Promise(function (r) { setTimeout(function () { r({ text: t, truncated: false }); }, d); });
    }
    if (input.length === 1) return Promise.resolve({ text: '- x', truncated: false });
    window.__calls.push({ input: input }); window.__mainAt.push(Date.now());
    var text = '[calm] Atsakymas.'; if (o.onText) o.onText({ text: text, delta: text });
    return Promise.resolve({ text: text, truncated: false });
  }
  sample.limits = function () { return Promise.resolve({ maxPromptBytes: 262144, tools: { maxCount: 20 } }); };
  var tts = { speak: function () { return Promise.resolve(); }, add: function () { return Promise.resolve(); }, stop: function () {}, onState: function () {}, onLine: function () {}, onPosition: function () {}, pause: function () {}, resume: function () {}, setRate: function () {} };
  var user = { id: function () { return Promise.resolve('u_testas'); } };
  window.claude = { use: function (n) { return new Promise(function (r) { setTimeout(function () { r(n === 'sample' ? sample : n === 'db' ? db : n === 'user' ? user : n === 'tts' ? tts : null); }, 20); }); } };
})();
"""

BASE = {"user": "Tomas", "voiceOn": False, "narrate": False, "ambient": False, "nudge": "off", "muse": False, "dayMood": False}
FILLER = ["Mėgsta ilgus pasivaikščiojimus miške numeris %d" % i for i in range(20)]
KEY = ["Turi 8 kW saulės elektrinę su Growatt inverteriu",
       "[žmogus] Rasa — žmona, mėgsta džiazą",
       "[žmogus] Mantas — brolis, gyvena Klaipėdoje",
       "[jausmas] lapkričio 27 d. išsekęs dėl rangovų"]
results = []


def check(name, ok, info=""):
    results.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  <<" + str(info)[:300] + ">>"))


def memdoc():
    notes = FILLER + KEY
    noteT = {n: NOW - (60 - i) * D for i, n in enumerate(notes)}
    for n in KEY:
        noteT[n] = NOW - 40 * D
    noteT[KEY[3]] = NOW - 1 * D
    return {"notes": notes, "noteT": noteT, "history": [{"role": "user", "content": "labas", "t": NOW - 3600000}, {"role": "assistant", "content": "Labas.", "t": NOW - 3600000}],
            "_at": NOW - 3600000, "reflectAt": NOW, "sinceReflect": 0}


def run(pw):
    b = pw.chromium.launch(**({"executable_path": r"C:\Program Files\Google\Chrome\Application\chrome.exe"} if os.path.exists(r"C:\Program Files\Google\Chrome\Application\chrome.exe") else {}), headless=True)
    errors = []

    def go(route, q, settings=BASE, delay=0):
        ctx = b.new_context()
        # the page's web fonts are not needed here, and a slow font server holds back the load event (goto timed out)
        ctx.route(lambda u: u.startswith("https://fonts.googleapis.com/") or u.startswith("https://fonts.gstatic.com/"), lambda r: r.abort())
        seed = {MP: memdoc(), "data/users/%s/settings" % UID: dict(settings, _at=NOW - 3600000)}
        ctx.add_init_script("window.__SEED = %s; window.__ROUTE = %s; window.__ROUTE_DELAY = %d;" % (json.dumps(seed, ensure_ascii=False), json.dumps(route, ensure_ascii=False), delay))
        ctx.add_init_script(FAKE)
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto("file:///" + SRC.replace("\\", "/"))
        page.wait_for_timeout(1200)
        t0 = page.evaluate("() => Date.now()")
        page.fill("#text", q)
        page.evaluate("() => document.getElementById('form').requestSubmit()")
        for _ in range(80):
            page.wait_for_timeout(100)
            if page.evaluate("() => window.__calls.length"):
                break
        page.wait_for_timeout(300)
        c = page.evaluate("() => window.__calls")
        at = page.evaluate("() => window.__mainAt")
        rp = page.evaluate("() => window.__routePrompt || ''")
        ctx.close()
        return (c[-1]["input"][0]["content"] if c else ""), ((at[0] - t0) if at else None), rp

    # X1 "my family" shares no word with "Rasa — žmona", the router opens the people pocket
    lead, _, rp = go('{"kisenes": ["zmones"], "zodziai": ["šeima"], "nuotaika": "ramus", "skuba": false, "tonas": "rimtai", "sunku": false}', "Kaip ten mano šeimai sekasi?")
    check("X1 router asked with pockets and people names", "zmones (žmonės" in rp and "Rasa" in rp and "Kaip ten mano šeimai" in rp, rp[:300])
    check("X1 people pocket opened without shared words", KEY[1] in lead and KEY[2] in lead)
    check("X1 mood line in the prompt", "Kaip jis dabar atrodo" in lead and "nuotaika – ramus" in lead)
    check("X1 never mention pockets out loud", "niekada neminėk kišenių" in lead)

    # X7 the router's words find what the question's words would not
    lead, _, _ = go('{"kisenes": [], "zodziai": ["inverteris", "saulės elektrinė"], "nuotaika": "susikaupęs", "skuba": false, "tonas": "dalykiškai", "sunku": false}', "Kodėl vakar taip mažai pagamino?")
    check("X7 router words find the inverter note", KEY[0] in lead)
    check("X7 businesslike tone shapes the answer", "be nukrypimų ir pokštų" in lead)

    # X2 when it is hard: no swearing, no proverb quota, gentle answer — even in the cynic tone
    cyn = dict(BASE, tone="išprotėjęs cinikas", swears="rupūžė\nvelnias", phrases="kaip sakoma\nne kiekvienas")
    lead, _, _ = go('{"kisenes": ["jausmai"], "zodziai": [], "nuotaika": "liūdnas", "skuba": false, "tonas": "atvirauja", "sunku": true}', "Šiandien viskas krenta iš rankų, nebeturiu jėgų", settings=cyn)
    check("X2 no swear block when it is hard", "Tavo keiksmažodžiai" not in lead and "rupūžė" not in lead)
    check("X2 no proverb quota when it is hard", "būtinai natūraliai įpink" not in lead and "Tavo žodynas" not in lead)
    check("X2 gentle instruction present", "Jam dabar sunku" in lead)
    check("X2 feelings opened when he talks about them", KEY[3] in lead)
    # and the cynic still swears on an ordinary day
    lead, _, _ = go('{"kisenes": [], "zodziai": [], "nuotaika": "linksmas", "skuba": false, "tonas": "juokauja", "sunku": false}', "Papasakok ką nors juokingo", settings=cyn)
    check("X2 ordinary day keeps the cynic's swearing", "Tavo keiksmažodžiai" in lead)

    # X6 feelings stay closed for a matter-of-fact question even if the router lists them
    lead, _, _ = go('{"kisenes": ["jausmai"], "zodziai": [], "nuotaika": "ramus", "skuba": true, "tonas": "dalykiškai", "sunku": false}', "Kiek kainuoja kilovatvalandė?")
    check("X6 feelings not opened for a factual question", KEY[3] not in lead)
    check("X6 hurry noted", "pirmas sakinys yra pats atsakymas" in lead)

    # X3 a late router never holds the answer
    lead, ms, _ = go('{"kisenes": ["zmones"], "zodziai": [], "nuotaika": "ramus", "skuba": false, "tonas": "rimtai", "sunku": false}', "Kaip ten mano šeimai?", delay=6000)
    check("X3 answer starts within ~3 s despite a late router", ms is not None and ms < 3600, ms)
    check("X3 no stale mood line", "Kaip jis dabar atrodo" not in lead)

    # X4 a broken router answer is ignored
    lead, ms, _ = go("atsiprašau, nesupratau", "Labas")
    check("X4 garbage route: answer still made", bool(lead) and "Kaip jis dabar atrodo" not in lead, ms)
    lead, ms, _ = go('{"kisenes": ["nesamone", "zmones"], "nuotaika": "keistas", "tonas": "šaukia", "zodziai": "ne masyvas"}', "Kaip šeima?")
    check("X4 unknown values filtered", KEY[1] in lead and "nuotaika – keistas" not in lead)

    check("no page errors", not errors, errors)
    b.close()


with sync_playwright() as pw:
    run(pw)
fails = [n for n, ok in results if not ok]
print("\n%d/%d passed" % (len(results) - len(fails), len(results)))
