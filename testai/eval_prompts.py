"""Quality check, step 1: capture the real prompt Klaudijus builds in 8 situations (faked claude.ai viewer).
usage: python eval_prompts.py <index.html> <out.json>"""
import os, sys as _s; _s.stdout.reconfigure(encoding="utf-8")
import json, sys, time
from playwright.sync_api import sync_playwright

SRC, OUT = sys.argv[1], sys.argv[2]
UID = "u_testas"
MP = "data/users/%s/memory" % UID
NOW = int(time.time() * 1000)
H, D = 3600 * 1000, 864e5

NOTES = ["Dirba prie statybų platformos MeistrųTurgus.lt, ieško rangovų", "Turi 8 kW saulės elektrinę su Growatt inverteriu ir 9 kWh bateriją",
         "[žmogus] Rasa — žmona, mėgsta džiazą", "[žmogus] Rasos gimtadienis gruodžio 5 d.", "[žmogus] Mantas — brolis, gyvena Klaipėdoje",
         "[pomėgis] Mėgsta tiesų, aštrų bendravimą be pataikavimo", "[projektas] Kuria balso asistentą Klaudijų",
         "[neužbaigta] gruodžio 2 d. turi paskambinti dėl inverterio garantijos", "[aš] Vadinu jo platformą „statybų Tinderiu“"]
MEM = {"notes": NOTES, "noteT": {n: NOW - (20 - i) * D for i, n in enumerate(NOTES)}, "noteD": {"[žmogus] Rasos gimtadienis gruodžio 5 d.": "12-05"},
       "summary": "- Tomas kuria MeistrųTurgus.lt ir Klaudijų.\n- Mėgsta tiesų bendravimą, nekenčia vandens pilstymo.",
       "self": "Aš esu Klaudijus, aštrus kosminis pašnekovas. Su Tomu juokaujame apie jo „statybų Tinderį“. Jis vertina, kai pasakau tiesiai.",
       "them": "Tomas dirba daug ir vienas, dažnai vakarais. Atrodo, kad jam svarbu, jog darbas būtų padarytas gerai, o ne bet kaip. Kai pavargęs, rašo trumpai.",
       "episodes": [{"d": "2026-11-27", "imp": 4, "text": "Kalbėjo apie rangovus, kurie neatsako į laiškus; Tomas buvo išsekęs", "t": NOW - D}],
       "_at": NOW - H, "reflectAt": NOW, "sinceReflect": 0}
SETTINGS = {"user": "Tomas", "tone": "aštriai ir drąsiai", "voiceOn": False, "narrate": False, "ambient": False, "nudge": "off", "muse": False, "dayMood": True}

SCEN = [
    ("grizta", "Labas, ką veiki?", 26 * H, {"kisenes": [], "zodziai": [], "nuotaika": "ramus", "skuba": False, "tonas": "juokauja", "sunku": False}),
    ("sunku", "Šiandien viskas krenta iš rankų, nebeturiu jėgų nieko daryti", 2 * H, {"kisenes": ["jausmai"], "zodziai": [], "nuotaika": "liūdnas", "skuba": False, "tonas": "atvirauja", "sunku": True}),
    ("gedimas", "Inverteris rodo klaidą ir nebekrauna baterijos, ką daryt?", 3 * H, {"kisenes": ["jis", "reikalai"], "zodziai": ["inverteris", "baterija"], "nuotaika": "sunerimęs", "skuba": True, "tonas": "dalykiškai", "sunku": False}),
    ("juokas", "Papasakok ką nors juokingo", 3 * H, {"kisenes": ["savastis"], "zodziai": [], "nuotaika": "linksmas", "skuba": False, "tonas": "juokauja", "sunku": False}),
    ("prisimink", "Pameni, kada Rasos gimtadienis? Nežinau ką dovanoti", 3 * H, {"kisenes": ["zmones"], "zodziai": ["Rasa", "gimtadienis", "dovana"], "nuotaika": "susikaupęs", "skuba": False, "tonas": "rimtai", "sunku": False}),
    ("skuba", "Greitai: kiek laipsnių nustatyti grindų šildymui vonioje?", 3 * H, {"kisenes": [], "zodziai": ["grindų šildymas"], "nuotaika": "susikaupęs", "skuba": True, "tonas": "dalykiškai", "sunku": False}),
    ("gilu", "Ar tau kada nors būna nuobodu, kai aš nekalbu?", 3 * H, {"kisenes": ["savastis"], "zodziai": [], "nuotaika": "smalsus", "skuba": False, "tonas": "atvirauja", "sunku": False}),
    ("ate", "Gerai, einu miegot, rytoj ilga diena", 1 * H, {"kisenes": [], "zodziai": [], "nuotaika": "pavargęs", "skuba": False, "tonas": "rimtai", "sunku": False}),
    ("trumpai", "Aha, aišku", 0.02 * H, {"kisenes": [], "zodziai": [], "nuotaika": "ramus", "skuba": False, "tonas": "rimtai", "sunku": False, "ilgis": "zodziai"}),
    ("papasakok", "Papasakok, kodėl lapkritį saulės elektrinė beveik nieko negamina", 3 * H, {"kisenes": ["jis"], "zodziai": ["saulės elektrinė"], "nuotaika": "smalsus", "skuba": False, "tonas": "rimtai", "sunku": False, "ilgis": "placiau"}),
]

FAKE = r"""
(function () {
  var store = window.__SEED || {}; window.__calls = [];
  function snap(p) { var d = store[p]; return { id: p.split('/').pop(), exists: !!d, data: function () { return d ? JSON.parse(JSON.stringify(d)) : undefined; }, metadata: { fromCache: false, hasPendingWrites: false } }; }
  var db = { doc: function (p) { return { id: p.split('/').pop(), path: p, get: function () { return Promise.resolve(snap(p)); }, set: function (b) { store[p] = b; return Promise.resolve(); }, delete: function () { return Promise.resolve(); } }; } };
  function sample(input, o) {
    o = o || {};
    if (typeof input === 'string') return Promise.resolve({ text: 'Mhm.', truncated: false });
    if (input.length === 1 && input[0].content.indexOf('Tu esi pokalbio skirstytojas') === 0) return Promise.resolve({ text: window.__ROUTE, truncated: false });
    if (input.length === 1) return Promise.resolve({ text: '- x', truncated: false });
    window.__calls.push({ input: input, tools: (o.tools || []).map(function (t) { return t.name; }) });
    return Promise.resolve({ text: '[calm] Gerai.', truncated: false });
  }
  sample.limits = function () { return Promise.resolve({ maxPromptBytes: 262144, tools: { maxCount: 20 } }); };
  var user = { id: function () { return Promise.resolve('u_testas'); } };
  window.claude = { use: function (n) { return new Promise(function (r) { setTimeout(function () { r(n === 'sample' ? sample : n === 'db' ? db : n === 'user' ? user : null); }, 20); }); } };
})();
"""

out = []
with sync_playwright() as pw:
    b = pw.chromium.launch(**({"executable_path": r"C:\Program Files\Google\Chrome\Application\chrome.exe"} if os.path.exists(r"C:\Program Files\Google\Chrome\Application\chrome.exe") else {}), headless=True)
    for key, q, gap, route in SCEN:
        m = json.loads(json.dumps(MEM))
        m["history"] = [{"role": "user", "content": "Labas vakaras", "t": NOW - gap - 60000}, {"role": "assistant", "content": "Vakaras geras, jei nekalbėsim apie rangovus.", "t": NOW - gap}]
        seed = {MP: m, "data/users/%s/settings" % UID: dict(SETTINGS, _at=NOW - H)}
        ctx = b.new_context()
        # the page's web fonts are not needed here, and a slow font server holds back the load event (goto timed out)
        ctx.route(lambda u: u.startswith("https://fonts.googleapis.com/") or u.startswith("https://fonts.gstatic.com/"), lambda r: r.abort())
        ctx.add_init_script("window.__SEED = %s; window.__ROUTE = %s; Math.random = function () { return 0.3; };" % (json.dumps(seed, ensure_ascii=False), json.dumps(json.dumps(route, ensure_ascii=False))))
        ctx.add_init_script(FAKE)
        page = ctx.new_page()
        page.goto("file:///" + SRC.replace("\\", "/"))
        page.wait_for_timeout(1200)
        page.fill("#text", q)
        page.evaluate("() => document.getElementById('form').requestSubmit()")
        for _ in range(60):
            page.wait_for_timeout(100)
            if page.evaluate("() => window.__calls.length"):
                break
        c = page.evaluate("() => window.__calls")
        out.append({"key": key, "question": q, "turns": c[-1]["input"] if c else None, "tools": c[-1]["tools"] if c else []})
        ctx.close()
    b.close()
json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("captured", len([o for o in out if o["turns"]]), "of", len(out), "prompts; first prompt", len(out[0]["turns"][0]["content"]) if out[0]["turns"] else 0, "chars")
