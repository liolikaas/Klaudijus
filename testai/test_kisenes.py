"""Pockets in the live page (faked claude.ai viewer): per-turn choice of notes, the pocket index, the kisene tool,
guest privacy through it, and how much shorter the prompt gets."""
import os, json, sys, time
from playwright.sync_api import sync_playwright
from atmintis import joined, view, is_mem_path, Cloud

SRC = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "index.html")
OLD = sys.argv[2] if len(sys.argv) > 2 else None
UID = "u_testas"
MP = "data/users/%s/memory" % UID
NOW = int(time.time() * 1000)
D = 864e5

FAKE = r"""
(function () {
  var store = window.__SEED || {}; window.__dbStore = store; window.__calls = []; window.__toolOut = [];
  function snap(p) { var d = store[p]; return { id: p.split('/').pop(), exists: !!d, data: function () { return d ? JSON.parse(JSON.stringify(d)) : undefined; }, metadata: { fromCache: false, hasPendingWrites: false } }; }
  var db = { doc: function (p) { return { id: p.split('/').pop(), path: p, get: function () { return Promise.resolve(snap(p)); },
    set: function (b) { store[p] = JSON.parse(JSON.stringify(b)); return Promise.resolve(); }, delete: function () { delete store[p]; return Promise.resolve(); } }; } };
  function sample(input, o) {
    o = o || {}; window.__calls.push({ input: input, tools: (o.tools || []).map(function (t) { return t.name; }) });
    if (typeof input === 'string') return Promise.resolve({ text: 'Mhm.', truncated: false });
    var first = input[0].content;
    if (input.length === 1 && first.indexOf('Tu tvarkai') === 0) { window.__sumPrompts = (window.__sumPrompts || []).concat([first]); return Promise.resolve({ text: window.__SUMMARY_REPLY || '- SANTRAUKA', truncated: false }); }
    if (input.length === 1 && first.indexOf('ramiai apmąstai') !== -1) return Promise.resolve({ text: window.__REFLECT_REPLY || '### AŠ\nTrumpai.\n### JIS\nTrumpai.', truncated: false });
    var last = input[input.length - 1].content, m = /TOOL (\w+) (\{.*\})/.exec(last), p = Promise.resolve();
    if (m && o.tools) { var t = o.tools.filter(function (x) { return x.name === m[1]; })[0];
      if (t) p = Promise.resolve(t.execute(JSON.parse(m[2]), { signal: new AbortController().signal })).then(function (r) { window.__toolOut.push(r); }); }
    return p.then(function () { var text = '[calm] Atsakymas.'; if (o.onText) o.onText({ text: text, delta: text }); return { text: text, truncated: false }; });
  }
  sample.limits = function () { return Promise.resolve({ maxPromptBytes: 262144, tools: { maxCount: 20 } }); };
  var tts = { speak: function () { return Promise.resolve(); }, add: function () { return Promise.resolve(); }, stop: function () {}, onState: function () {}, onLine: function () {}, onPosition: function () {}, pause: function () {}, resume: function () {}, setRate: function () {} };
  var user = { id: function () { return Promise.resolve('u_testas'); } };
  window.claude = { use: function (n) { return new Promise(function (r) { setTimeout(function () { r(n === 'sample' ? sample : n === 'db' ? db : n === 'user' ? user : n === 'tts' ? tts : null); }, 20); }); } };
})();
"""

SETTINGS = {"user": "Tomas", "voiceOn": False, "narrate": False, "ambient": False, "nudge": "off", "muse": False, "dayMood": False}
FILLER = ["Mėgsta ilgus pasivaikščiojimus miške numeris %d" % i for i in range(20)] + \
         ["[projektas] Tvarko sodo tvorą etapas %d" % i for i in range(8)]
KEY_NOTES = ["Turi 8 kW saulės elektrinę su Growatt inverteriu",
             "[neužbaigta] lapkričio 18 d. turi skambinti dėl inverterio garantijos",
             "[žmogus] Rasa — žmona, mėgsta džiazą ir dirba mokykloje",
             "[žmogus] Ona (sesuo): mėgsta kavą",
             "[žmogus] Mantas — brolis, gyvena Klaipėdoje",
             "[aš] Man patinka juodosios skylės",
             "[jausmas] lapkričio 27 d. išsekęs dėl rangovų"]
results = []


def check(name, ok, info=""):
    results.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  <<" + str(info)[:300] + ">>"))


def mem_with(notes, speaker=None):
    noteT = {n: NOW - (60 - i) * D for i, n in enumerate(notes)}
    for n in KEY_NOTES:
        if n in noteT:
            noteT[n] = NOW - 40 * D  # older than the filler, so only relevance can bring them in
    for n in notes:
        if n.startswith("[jausmas]"):
            noteT[n] = NOW - 1 * D  # a feeling older than 4 days fades into the summary by design
    m = {"notes": notes, "noteT": noteT, "history": [{"role": "user", "content": "labas", "t": NOW - 3600000}, {"role": "assistant", "content": "Labas.", "t": NOW - 3600000}],
         "summary": "", "self": "", "_at": NOW - 3600000, "reflectAt": NOW, "sinceReflect": 0}
    if speaker:
        m["speaker"] = speaker
    return m


def run(pw):
    b = pw.chromium.launch(**({"executable_path": r"C:\Program Files\Google\Chrome\Application\chrome.exe"} if os.path.exists(r"C:\Program Files\Google\Chrome\Application\chrome.exe") else {}), headless=True)
    errors = []

    def open_page(memdoc, src=SRC):
        ctx = b.new_context()
        # the page's web fonts are not needed here, and a slow font server holds back the load event (goto timed out)
        ctx.route(lambda u: u.startswith("https://fonts.googleapis.com/") or u.startswith("https://fonts.gstatic.com/"), lambda r: r.abort())
        ctx.add_init_script("window.__SEED = %s;" % json.dumps({MP: memdoc, "data/users/%s/settings" % UID: dict(SETTINGS, _at=NOW - 3600000)}, ensure_ascii=False))
        ctx.add_init_script(FAKE)
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto("file:///" + src.replace("\\", "/"))
        page.wait_for_timeout(1200)
        return ctx, page

    def ask(page, q):
        n0 = page.evaluate("() => window.__calls.length")
        page.fill("#text", q)
        page.evaluate("() => document.getElementById('form').requestSubmit()")
        for _ in range(40):
            page.wait_for_timeout(100)
            if page.evaluate("() => window.__calls.filter(c => Array.isArray(c.input)).length") and page.evaluate("() => window.__calls.length") > n0:
                break
        page.wait_for_timeout(400)
        mains = page.evaluate("() => window.__calls.filter(c => Array.isArray(c.input))")
        return mains[-1]

    # K1 a small memory: everything is shown, no index; only an open matter the talk does not touch stays out
    # (listed in every prompt, it was what he reached for whenever he had nothing to say)
    ctx, page = open_page(mem_with(KEY_NOTES))
    c = ask(page, "kaip sekasi?")
    lead = c["input"][0]["content"]
    check("K1 small memory: all notes shown", all(n in lead for n in KEY_NOTES if not n.startswith("[pamoka]") and not n.startswith("[neužbaigta]")))
    check("K1 small memory: an open matter the talk does not touch is not shown", not any(n in lead for n in KEY_NOTES if n.startswith("[neužbaigta]")))
    check("K1 small memory: no pocket index", "atminties kišenės" not in lead)
    check("K1 kisene tool offered", "kisene" in c["tools"], c["tools"])
    ctx.close()

    # K2 a big memory: the inverter question opens the inverter notes, not the filler
    big = FILLER + KEY_NOTES
    ctx, page = open_page(mem_with(big))
    c = ask(page, "Klausyk, inverteris vėl rodo klaidą, ką daryti?")
    lead = c["input"][0]["content"]
    check("K2 inverter notes chosen", KEY_NOTES[0] in lead and KEY_NOTES[1] in lead)
    check("K2 unrelated people not shown", "Mantas" not in lead.split("atminties kišenės")[0], lead[lead.find("susiję su šiuo pokalbiu"):][:600])
    sect = lead.split("susiję su šiuo pokalbiu")[1].split("\n\n")[0]
    check("K2 at most 16 notes shown", sect.count("\n- ") <= 16, sect.count("\n- "))
    check("K2 pocket index present with people names", "atminties kišenės" in lead and "zmones (žmonės)" in lead and "Rasa" in lead.split("atminties kišenės")[1], lead[lead.find("atminties kišenės"):][:400])
    # K3 the tool digs into a pocket on demand
    ask(page, 'TOOL kisene {"pocket": "zmones", "query": "Rasos gimtadienis"}')
    out = page.evaluate("() => window.__toolOut")
    check("K3 kisene finds Rasa by another case form", out and any("Rasa" in i for i in out[-1].get("items", [])), out[-1:] if out else None)
    ask(page, 'TOOL kisene {"pocket": "zmones", "query": "dinozaurai"}')
    out = page.evaluate("() => window.__toolOut")
    check("K3 nothing found says so", out and not out[-1].get("items") and "nepameni" in out[-1].get("note", ""), out[-1:])
    ask(page, 'TOOL kisene {"pocket": "jausmai"}')
    out = page.evaluate("() => window.__toolOut")
    check("K3 a pocket without query lists its newest", out and any("išsekęs" in i for i in out[-1].get("items", [])), out[-1:])
    ctx.close()

    # K4 a guest cannot read the owner's notes through the tool
    spk = {"name": "Ona", "rel": "sesuo", "since": NOW - 60000, "lastAt": NOW - 30000, "start": 0}
    ctx, page = open_page(mem_with(big, spk))
    ask(page, 'TOOL kisene {"pocket": "visos", "query": "Rasa inverteris Ona"}')
    out = page.evaluate("() => window.__toolOut")
    items = out[-1].get("items", []) if out else []
    check("K4 guest sees only her own note", items and all("Ona" in i or i.startswith("[aš]") for i in items) and not any("Rasa" in i or "inverter" in i for i in items), items)
    ctx.close()

    # K5 how much shorter the prompt is with a big memory
    if OLD:
        ctx, page = open_page(mem_with(big), src=OLD)
        old_len = len(ask(page, "Klausyk, inverteris vėl rodo klaidą, ką daryti?")["input"][0]["content"])
        ctx.close()
        ctx, page = open_page(mem_with(big))
        new_len = len(ask(page, "Klausyk, inverteris vėl rodo klaidą, ką daryti?")["input"][0]["content"])
        ctx.close()
        print("     prompt: old %d chars, new %d chars (%d%%)" % (old_len, new_len, round(100 * new_len / old_len)))
        check("K5 prompt shorter with a big memory", new_len < old_len)

    # ---------- episodes, what he told, what used to be true ----------
    def open_with(memdoc, js=""):
        ctx = b.new_context()
        # the page's web fonts are not needed here, and a slow font server holds back the load event (goto timed out)
        ctx.route(lambda u: u.startswith("https://fonts.googleapis.com/") or u.startswith("https://fonts.gstatic.com/"), lambda r: r.abort())
        ctx.add_init_script("window.__SEED = %s;" % json.dumps({MP: memdoc, "data/users/%s/settings" % UID: dict(SETTINGS, _at=NOW - 3600000)}, ensure_ascii=False))
        if js:
            ctx.add_init_script(js)
        ctx.add_init_script(FAKE)
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto("file:///" + SRC.replace("\\", "/"))
        page.wait_for_timeout(1200)
        return ctx, page

    def stored(page):
        return joined(page.evaluate("() => window.__dbStore"), MP)

    # E1 a summary in the new shape: a short core and dated episodes
    reply = "### SANTRAUKA\n- Tomas kuria platformą rangovams.\n### EPIZODAI\n- 2026-11-17 | 4 | Nusprendė perkelti Klaudijų į Firebase ir kalbėjo apie inverterio garantiją\n- 2026-11-18 | 2 | Juokėsi iš katino, kuris miega ant kompiuterio\n- blogas formatas be datos"
    hist36 = [{"role": "user" if i % 2 == 0 else "assistant", "content": "senas %d" % i, "t": NOW - 5 * 3600000 + i * 1000} for i in range(36)]
    m = mem_with(KEY_NOTES); m["history"] = hist36; m["summaryAt"] = NOW - 3600000
    ctx, page = open_with(m, "window.__SUMMARY_REPLY = %s;" % json.dumps(reply, ensure_ascii=False))
    ask(page, "kaip sekasi?")
    page.wait_for_timeout(800)
    st = stored(page)
    check("E1 summary keeps only the core", st["summary"] == "- Tomas kuria platformą rangovams.", st["summary"])
    check("E1 two episodes stored, bad line skipped", [e["d"] for e in st.get("episodes", [])] == ["2026-11-17", "2026-11-18"], st.get("episodes"))
    sp = page.evaluate("() => (window.__sumPrompts || []).pop() || ''")
    check("E1 summary prompt asks for episodes", "### EPIZODAI" in sp)
    # E2 the right episode comes up with the topic, and the tool finds it
    c = ask(page, "O kaip ten tas inverteris su garantija?")
    lead = c["input"][0]["content"]
    check("E2 matching episode in the prompt", "Firebase ir kalbėjo apie inverterio garantiją" in lead, lead[lead.find("Ką kartu"):][:300])
    ask(page, 'TOOL kisene {"pocket": "epizodai", "query": "katinas"}')
    out = page.evaluate("() => window.__toolOut")
    check("E2 kisene epizodai finds the cat", out and any("katino" in i for i in out[-1].get("items", [])), out[-1:])
    ctx.close()

    # E3 an old-shape summary answer is still kept whole
    m = mem_with(KEY_NOTES); m["history"] = hist36; m["summaryAt"] = NOW - 3600000
    ctx, page = open_with(m, "window.__SUMMARY_REPLY = %s;" % json.dumps("- Senas formatas be skyrių."))
    ask(page, "labas")
    page.wait_for_timeout(800)
    check("E3 old-shape summary kept", stored(page)["summary"] == "- Senas formatas be skyrių.", stored(page)["summary"])
    ctx.close()

    # E4 reflection notes what HE told, and the prompt warns against repeating it
    refl = "### AŠ\nAš esu kosminis pašnekovas, mėgstu juodąsias skyles ir sausą humorą.\n### JIS\nJis atrodo užsiėmęs, bet mėgsta juokauti apie savo projektus.\n### KLAUSIMAI\n- Kaip atsirado tavo pirmasis projektas? | įdomu\n### PASAKOJAU\n- juokelis apie juodąją skylę ir mokesčius\n- pravardė Bosas"
    m = mem_with(KEY_NOTES); m["sinceReflect"] = 8; m["reflectAt"] = 0
    m["history"] = [{"role": "user" if i % 2 == 0 else "assistant", "content": "pokalbis %d" % i, "t": NOW - 3600000 + i} for i in range(6)]
    ctx, page = open_with(m, "window.__REFLECT_REPLY = %s;" % json.dumps(refl, ensure_ascii=False))
    ask(page, "pasikalbam")
    page.wait_for_timeout(5500)
    st = stored(page)
    check("E4 told ledger stored", [x["g"] for x in st.get("told", [])] == ["juokelis apie juodąją skylę ir mokesčius", "pravardė Bosas"], st.get("told"))
    check("E4 curiosity still parsed", any("pirmasis projektas" in c["q"] for c in st.get("curious", [])), st.get("curious"))
    c = ask(page, "pajuokauk")
    check("E4 prompt lists what he already told", "juokelis apie juodąją skylę ir mokesčius" in c["input"][0]["content"])
    ctx.close()

    # E5 a corrected fact becomes 'used to be' and stays findable
    ctx, page = open_with(mem_with(["Gyvena Vilniuje, Žirmūnuose"] + KEY_NOTES))
    ask(page, 'TOOL remember {"fact": "Gyvena Kaune", "replaces": "gyvena vilniuje"}')
    st = stored(page)
    check("E5 old fact moved to past", st.get("past") and st["past"][-1]["text"] == "Gyvena Vilniuje, Žirmūnuose" and "Gyvena Vilniuje, Žirmūnuose" not in st["notes"], st.get("past"))
    ask(page, 'TOOL kisene {"pocket": "visos", "query": "Vilniuje"}')
    out = page.evaluate("() => window.__toolOut")
    check("E5 kisene answers 'anksčiau'", out and any(i.startswith("anksčiau (iki") and "Vilniuje" in i for i in out[-1].get("items", [])), out[-1:])
    ctx.close()

    # E6 a guest gets no episodes, no told ledger and no old truths
    m = mem_with(KEY_NOTES, {"name": "Ona", "rel": "sesuo", "since": NOW - 60000, "lastAt": NOW - 30000, "start": 0})
    m["episodes"] = [{"d": "2026-11-17", "imp": 4, "text": "Kalbėjo apie inverterio garantiją ir Rasos staigmeną", "t": NOW - 3600000}]
    m["told"] = [{"g": "slaptas juokelis apie Rasą", "t": NOW, "n": 1}]
    m["past"] = [{"text": "Gyvena Vilniuje", "from": 0, "until": NOW - D}]
    ctx, page = open_with(m)
    c = ask(page, "kaip ten inverteris ir Rasa?")
    lead = c["input"][0]["content"]
    check("E6 guest prompt has no episodes or told", "staigmeną" not in lead and "slaptas juokelis" not in lead, lead[-400:])
    ask(page, 'TOOL kisene {"pocket": "epizodai", "query": "inverteris"}')
    out = page.evaluate("() => window.__toolOut")
    check("E6 guest cannot open episodes", out and not out[-1].get("items"), out[-1:])
    ctx.close()

    check("no page errors", not errors, errors)
    b.close()


with sync_playwright() as pw:
    run(pw)
fails = [n for n, ok in results if not ok]
print("\n%d/%d passed" % (len(results) - len(fails), len(results)))
