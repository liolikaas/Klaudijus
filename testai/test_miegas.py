"""Sleep, habits, associations and the second device (faked claude.ai viewer).
S: the night's review sees the whole day (also what the summary took), never goes over the same talk twice,
   retires a fact only for a reason about that fact said by him, and says so.
H: a lesson becomes a habit only after five different days; a habit that slips goes back among the lessons;
   habits and mistakes are listed and can be deleted.
N: talk on the phone counts as being here: the open window does not speak up about a silence that was not one.
A: a memory tied to many others (a hub) does not crowd out a specific association."""
import os, json, sys, time, datetime
from playwright.sync_api import sync_playwright
from atmintis import joined

SRC = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "index.html")
UID = "u_testas"
BASE = "data/users/%s/" % UID
MP = BASE + "memory"
NOW = int(time.time() * 1000)
H = 3600000
D = 864e5

FAKE = r"""
(function () {
  var store = window.__SEED || {}; window.__dbStore = store; window.__calls = []; window.__sleeps = [];
  function snap(p) { var d = store[p]; return { id: p.split('/').pop(), exists: !!d, data: function () { return d ? JSON.parse(JSON.stringify(d)) : undefined; }, metadata: { fromCache: false, hasPendingWrites: false } }; }
  var db = { doc: function (p) { return { id: p.split('/').pop(), path: p, get: function () { return Promise.resolve(snap(p)); },
    set: function (b) { store[p] = JSON.parse(JSON.stringify(b)); return Promise.resolve(); }, delete: function () { delete store[p]; return Promise.resolve(); } }; } };
  /* {{text}} in a canned night review becomes the number of the note line holding that text */
  function numbered(r, prompt) {
    return r.replace(/\{\{([^}]+)\}\}/g, function (m, t) {
      var lines = prompt.split('\n');
      for (var i = 0; i < lines.length; i++) { var x = /^(\d+)\. (.*)$/.exec(lines[i]); if (x && x[2].indexOf(t) !== -1) return x[1]; }
      return '99';
    });
  }
  function sample(input, o) {
    o = o || {};
    if (typeof input === 'string') return Promise.resolve({ text: 'Mhm.', truncated: false });
    var first = input[0].content;
    if (input.length === 1 && first.indexOf('Dabar naktis') !== -1) { window.__sleeps.push(first); var r = (window.__SLEEP || []).shift() || '### JUNGTYS\n-\n### PASENO\n-\n### KLAIDOS\n-\n### PAMOKOS\n-'; return Promise.resolve({ text: numbered(r, first), truncated: false }); }
    if (input.length === 1 && first.indexOf('Tu esi pokalbio skirstytojas') === 0) return Promise.resolve({ text: '{}', truncated: false });
    if (input.length === 1 && first.indexOf('ramiai apmąstai') !== -1) return Promise.resolve({ text: '### AŠ\nx\n### JIS\nx', truncated: false });
    if (input.length === 1) return Promise.resolve({ text: '### SANTRAUKA\n- santrauka\n### EPIZODAI\n-', truncated: false });
    window.__calls.push({ input: input, o: { system: o.system || '' } });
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


def nid(t):
    """the same id index.html gives a note (djb2 over UTF-16 code units, base 36)"""
    h, data = 5381, t.encode("utf-16-le")
    for i in range(0, len(data), 2):
        h = ((h << 5) + h + int.from_bytes(data[i:i + 2], "little")) & 0xFFFFFFFF
    digits, out = "0123456789abcdefghijklmnopqrstuvwxyz", ""
    while True:
        h, r = divmod(h, 36)
        out = digits[r] + out
        if not h:
            return out


def talk(pairs, t0, step=60000):
    out = []
    for i, (q, a) in enumerate(pairs):
        out.append({"role": "user", "content": q, "t": t0 + i * 2 * step})
        out.append({"role": "assistant", "content": a, "t": t0 + i * 2 * step + 1000})
    return out


def mem(**kw):
    m = {"notes": ["Dirba prie platformos rangovams"], "noteT": {}, "history": [], "_at": NOW - H, "reflectAt": NOW, "sinceReflect": 0}
    m.update(kw)
    return m


def run(pw):
    b = pw.chromium.launch(**({"executable_path": r"C:\Program Files\Google\Chrome\Application\chrome.exe"} if os.path.exists(r"C:\Program Files\Google\Chrome\Application\chrome.exe") else {}), headless=True)
    errors = []

    def go(memdoc, sleep=None, settings=None, clock=None):
        ctx = b.new_context()
        # the page's web fonts are not needed here, and a slow font server holds back the load event (goto timed out)
        ctx.route(lambda u: u.startswith("https://fonts.googleapis.com/") or u.startswith("https://fonts.gstatic.com/"), lambda r: r.abort())
        seed = {MP: memdoc, BASE + "settings": dict(settings or SETTINGS, _at=NOW - H)}
        ctx.add_init_script("window.__SEED = %s; window.__SLEEP = %s;" % (json.dumps(seed, ensure_ascii=False), json.dumps(sleep or [], ensure_ascii=False)))
        ctx.add_init_script(FAKE)
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        if clock:
            page.clock.install(time=clock)
        page.goto("file:///" + SRC.replace("\\", "/"))
        if clock:
            page.clock.run_for(1500)
        else:
            page.wait_for_timeout(1200)
        return ctx, page

    def stored(page):
        return joined(page.evaluate("() => window.__dbStore"), MP)

    def sleep_now(page, wait=1500):
        page.evaluate("() => document.getElementById('sleepNow').click()")
        page.wait_for_timeout(wait)
        return page.evaluate("() => window.__sleeps")

    def notes_said(page):
        return page.evaluate("() => Array.from(document.querySelectorAll('.msg.note')).map(function (x) { return x.textContent; })")

    day = talk([("Labas rytas, šiandien dirbu prie skaičiuoklės", "Sėkmės su skaičiuokle."),
                ("Persikrausčiau gyventi į Vilnių, Kauną palikau", "Vilnius tai Vilnius."),
                ("Kiek kainuoja inverteris?", "Ilga įžanga apie inverterius ir visokias jų rūšis."),
                ("Gerai, ačiū", "Nėr už ką.")], NOW - 3 * H)

    # S1 the morning that the summary took out of the talk is still there at night
    morning = talk([("Rytinė kava ir planas apie lango sąmatą", "Gera pradžia.")], NOW - 10 * H)
    ctx, page = go(mem(history=day, sleepQ=morning))
    p = sleep_now(page)
    check("S1 night sees the summarized morning", p and "lango sąmatą" in p[-1] and "Persikrausčiau" in p[-1], (p[-1][:600] if p else p))
    st = stored(page)
    check("S1 slept-on morning leaves the queue", not st.get("sleepQ") and st.get("sleep", {}).get("upto", 0) >= day[-1]["t"], (st.get("sleepQ"), st.get("sleep")))
    # S2 nothing new since: the button does not go over the same talk again
    p2 = sleep_now(page)
    check("S2 no second look at the same talk", len(p2) == 1, len(p2))
    check("S2 says there is nothing new", any("naujo pokalbio nebuvo" in n for n in notes_said(page)), notes_said(page))
    ctx.close()

    # S3 the summary keeps what is not slept on, and only that
    long_day = talk([("žinutė %d apie darbus" % i, "atsakymas %d" % i) for i in range(18)], NOW - 5 * H)
    ctx, page = go(mem(history=long_day, sleep={"at": NOW - 2 * D, "upto": long_day[3]["t"]}))
    page.fill("#text", "Dar vienas klausimas")
    page.evaluate("() => document.getElementById('form').requestSubmit()")
    page.wait_for_timeout(2500)
    st = stored(page)
    q = st.get("sleepQ") or []
    check("S3 summarized messages wait for the night", len(q) == 10 and q[0]["content"] == "žinutė 2 apie darbus", [m["content"] for m in q])
    ctx.close()

    # S4 a fact retired only for a reason about it, said by him; and said aloud
    notes = ["Dirba prie platformos rangovams", "Gyvena Kaune, Žaliakalnyje", "Turi 8 kW saulės elektrinę"]
    nT = {n: NOW - 3 * H for n in notes}
    weak = "### JUNGTYS\n-\n### PASENO\n- {{Turi 8 kW}} | persikėlė gyventi į Vilnių\n### KLAIDOS\n-\n### PAMOKOS\n-"
    ctx, page = go(mem(history=day, notes=notes, noteT=nT), [weak])
    sleep_now(page)
    st = stored(page)
    check("S4 a reason about another fact retires nothing", "Turi 8 kW saulės elektrinę" in st["notes"] and not st.get("past"), (st["notes"], st.get("past")))
    ctx.close()
    good = "### JUNGTYS\n-\n### PASENO\n- {{Gyvena Kaune}} | persikraustė gyventi į Vilnių, Kauną paliko\n### KLAIDOS\n-\n### PAMOKOS\n-"
    ctx, page = go(mem(history=day, notes=notes, noteT=nT), [good])
    sleep_now(page)
    st = stored(page)
    check("S4 a clear reason retires the fact into the past", "Gyvena Kaune, Žaliakalnyje" not in st["notes"] and any(x["text"] == "Gyvena Kaune, Žaliakalnyje" and x.get("why") for x in st.get("past", [])), (st["notes"], st.get("past")))
    check("S4 and says so in the talk", any("nebeaktualiu" in n and "Gyvena Kaune" in n for n in notes_said(page)), notes_said(page))
    ctx.close()
    guestday = [{"role": "user", "content": "Labas, aš Ona", "t": NOW - 2 * H, "who": "Ona (sesuo)"},
                {"role": "user", "content": "Jis persikraustė gyventi į Vilnių, Kauną paliko", "t": NOW - 2 * H + 5000, "who": "Ona (sesuo)"},
                {"role": "assistant", "content": "Aha.", "t": NOW - 2 * H + 6000}] + talk([("Kiek kainuoja inverteris?", "Daug.")], NOW - H)
    ctx, page = go(mem(history=guestday, notes=notes, noteT=nT), [good])
    sleep_now(page)
    check("S4 a guest's words retire nothing", "Gyvena Kaune, Žaliakalnyje" in stored(page)["notes"], stored(page)["notes"])
    ctx.close()

    # H1 a lesson kept again on the same day does not count twice; on a fifth different day it becomes a habit
    les = "[pamoka] Kai jis klausia kainos, sakyk skaičių iškart"
    today = int(day[-1]["t"] // D)
    four = [today - 20, today - 18, today - 16, today]
    kept = "### JUNGTYS\n-\n### PASENO\n-\n### KLAIDOS\n-\n### PAMOKOS\n- L1 | laikėsi"
    ctx, page = go(mem(history=day, notes=notes + [les], lessonW={nid(les): {"ok": 4, "bad": 0, "okD": four}}), [kept])
    sleep_now(page)
    st = stored(page)
    check("H1 same day twice: still a lesson", les in st["notes"] and not st.get("habits"), (st.get("habits"), st.get("lessonW")))
    ctx.close()
    ctx, page = go(mem(history=day, notes=notes + [les], lessonW={nid(les): {"ok": 4, "bad": 0, "okD": [today - 20, today - 18, today - 16, today - 14]}}), [kept])
    sleep_now(page)
    st = stored(page)
    check("H1 fifth different day: a habit", les not in st["notes"] and any(h["text"].startswith("Kai jis klausia kainos") for h in st.get("habits", [])), (st["notes"], st.get("habits")))
    ctx.close()

    # H2 a habit that slips goes back among the lessons, and the night is asked about habits too
    hab = {"text": "Atsakyk trumpai, kai jis skuba", "t": NOW - 30 * D}
    broke = "### JUNGTYS\n-\n### PASENO\n-\n### KLAIDOS\n-\n### PAMOKOS\n- I1 | pažeidė"
    ctx, page = go(mem(history=day, notes=notes, habits=[hab]), [broke])
    p = sleep_now(page)
    st = stored(page)
    check("H2 the night sees habits", p and "I1. Atsakyk trumpai" in p[-1], p[-1][-700:] if p else p)
    back = "[pamoka] Atsakyk trumpai, kai jis skuba"
    check("H2 slipped habit is a lesson again", not st.get("habits") and back in st["notes"] and st.get("lessonW", {}).get(nid(back), {}).get("bad") == 1, (st.get("habits"), st["notes"], st.get("lessonW")))
    ctx.close()

    # H3 habits and mistakes are listed and can be deleted
    mis = {"q": "Kiek kainuoja inverteris?", "a": "Ilga įžanga", "better": "Apie 1200 eurų.", "lesson": "kainą sakyk iškart", "t": NOW - D}
    ctx, page = go(mem(history=day, notes=notes, habits=[hab], mistakes=[mis]))
    items = page.evaluate("() => Array.from(document.querySelectorAll('#habitList li span')).map(function (x) { return x.textContent; })")
    check("H3 habits and mistakes listed", any("Atsakyk trumpai" in i for i in items) and any("Apie 1200 eurų" in i for i in items), items)
    page.evaluate("() => { var li = Array.from(document.querySelectorAll('#habitList li')).filter(function (x) { return x.textContent.indexOf('Atsakyk trumpai') !== -1; })[0]; li.querySelector('button').click(); }")
    page.wait_for_timeout(400)
    st = stored(page)
    check("H3 a deleted habit is gone, the mistake stays", not st.get("habits") and len(st.get("mistakes", [])) == 1, (st.get("habits"), st.get("mistakes")))
    ctx.close()

    # A1 a hub tied to many notes does not crowd out the one specific association
    filler = ["Užrašas apie temą numeris %d ir kitus dalykus" % i for i in range(24)]
    seed = "Rasa mėgsta orchidėjas"
    specific = "Kovo trečią švenčia gimtadienį"
    # the hub is itself matched by the question (it names Rasa) and is tied to many notes; the seed has one strong tie
    hub = "Su Rasa dažnai kalbame vakarais po darbo"
    links = {}

    def link(a, c, w):
        x, y = nid(a), nid(c)
        links[(x + "|" + y) if x < y else (y + "|" + x)] = [w, int(NOW // D)]
    link(seed, specific, 2)
    for f in filler[:16]:
        link(hub, f, 3)
    allnotes = ["Dirba prie platformos rangovams"] + filler + [seed, specific, hub]
    ctx, page = go(mem(notes=allnotes, links=links, history=talk([("Ką galėčiau padovanoti Rasai?", "Pagalvokim.")], NOW - 60000)))
    page.fill("#text", "Ką padovanoti Rasai, ji mėgsta orchidėjas?")
    page.evaluate("() => document.getElementById('form').requestSubmit()")
    page.wait_for_timeout(2000)
    c = page.evaluate("() => window.__calls")
    lead = (c[-1]["input"][0]["content"] + c[-1]["o"]["system"]) if c else ""
    i = lead.find("Kas tau iškyla mintyse")
    block = lead[i:i + 900] if i != -1 else ""
    check("A1 the specific association comes to mind", specific in block, block or lead[-1200:])
    check("A1 the hub's friends do not flood in", sum(1 for f in filler if f in block) <= 1, block)
    ctx.close()

    # N1 the phone talks: the open window stays quiet; it speaks up only after a real silence
    noon = datetime.datetime.now().replace(hour=12, minute=0, second=0, microsecond=0)
    t0 = int(noon.timestamp() * 1000)
    ctx, page = go(mem(history=talk([("Labas", "Labas.")], t0 - 120000), _at=t0 - 60000), settings=dict(SETTINGS, nudge="5"), clock=noon)
    # a window nobody has touched never speaks up: touch it once, as he did when he used it
    page.evaluate("() => document.body.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }))")

    def nudges():
        return sum(1 for x in page.evaluate("() => window.__calls") if "tyli jau" in json.dumps(x, ensure_ascii=False))
    # fast_forward jumps time and fires each due timer once (run_for would play minutes of animation frames and crash the tab)
    page.clock.fast_forward(4 * 60000)
    page.clock.run_for(1000)
    page.evaluate("""() => { var s = window.__dbStore, b = 'data/users/u_testas/', now = Date.now();
      var talk = s[b + 'mem_talk'] || { history: [] };
      talk.history = talk.history.concat([{ role: 'user', content: 'Rašau iš telefono', t: now }, { role: 'assistant', content: 'Matau.', t: now + 1000 }]);
      talk._at = now + 1000; s[b + 'mem_talk'] = talk; s[b + 'memory']._at = now + 1000; }""")
    page.clock.fast_forward(30000)   # the open window looks at the cloud (it is not yet 5 min of silence)
    page.clock.run_for(1500)
    page.clock.fast_forward(2 * 60000)   # 6.5 min after load, 2.5 min after the phone
    page.clock.run_for(1500)
    hist = page.evaluate("() => Array.from(document.querySelectorAll('.msg')).map(function (x) { return x.textContent; }).join(' | ')")
    check("N1 the phone's talk reached this window", "Rašau iš telefono" in json.dumps(stored(page), ensure_ascii=False), hist[-300:])
    check("N1 no nudge 6 min after load while the phone talked at 4 min", nudges() == 0, nudges())
    page.clock.fast_forward(4 * 60000)   # now 6.5 min after the phone: a real silence
    page.clock.run_for(2000)
    check("N1 a real silence still gets a nudge", nudges() == 1, nudges())
    ctx.close()

    check("no page errors", not errors, errors)
    b.close()


with sync_playwright() as pw:
    run(pw)
fails = [n for n, ok in results if not ok]
print("\n%d/%d passed" % (len(results) - len(fails), len(results)))
sys.exit(1 if fails else 0)
