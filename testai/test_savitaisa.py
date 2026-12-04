"""Self-care tests (phase 0), in a faked claude.ai viewer: restore a wiped memory from backups, respect explicit
clears, keep an error journal, and release a stuck "thinking" state."""
import os, json, sys, time
from playwright.sync_api import sync_playwright
from atmintis import joined, view, is_mem_path, Cloud

SRC = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "index.html")
URL = "file:///" + SRC.replace("\\", "/")
UID = "u_testas"
MP, SP = "data/users/%s/memory" % UID, "data/users/%s/settings" % UID
NOW = int(time.time() * 1000)
H = 3600 * 1000

FAKE = r"""
(function () {
  var store = window.__SEED || {}; window.__dbStore = store; window.__calls = [];
  window.__mode = window.__MODE || 'ok';
  function snap(p) { var d = store[p]; return { id: p.split('/').pop(), exists: !!d, data: function () { return d ? JSON.parse(JSON.stringify(d)) : undefined; }, metadata: { fromCache: false, hasPendingWrites: false } }; }
  var db = { doc: function (p) { return { id: p.split('/').pop(), path: p,
    get: function () { return Promise.resolve(snap(p)); },
    set: function (b) { store[p] = JSON.parse(JSON.stringify(b)); return Promise.resolve(); },
    delete: function () { delete store[p]; return Promise.resolve(); } }; } };
  function sample(input, o) {
    o = o || {}; window.__calls.push({ input: input, tier: o.modelTier });
    if (typeof input === 'string') return Promise.resolve({ text: input.indexOf('Tu tvarkai') === 0 ? '- SANTRAUKA' : 'Mhm.', truncated: false });
    if (window.__mode === 'fail') return Promise.reject({ code: 'upstream_error', message: 'netikra klaida' });
    if (window.__mode === 'hang') return new Promise(function () {});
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


def full_mem(tag, at):
    return {"notes": ["%s fakt %d" % (tag, i) for i in range(12)], "history": [{"role": "user", "content": "%s klausimas" % tag, "t": at},
            {"role": "assistant", "content": "%s ats" % tag, "t": at}], "self": "%s savivoka" % tag, "summary": "- %s" % tag, "_at": at}


def tiny_mem(at, wiped=0):
    m = {"notes": [], "history": [], "self": "", "summary": "", "_at": at}
    if wiped:
        m["wipedAt"] = wiped
    return m


def run(pw):
    b = pw.chromium.launch(**({"executable_path": r"C:\Program Files\Google\Chrome\Application\chrome.exe"} if os.path.exists(r"C:\Program Files\Google\Chrome\Application\chrome.exe") else {}), headless=True)
    errors = []

    def open_page(seed, local=None, sync=None, mode="ok", clock=False):
        ctx = b.new_context()
        # the page's web fonts are not needed here, and a slow font server holds back the load event (goto timed out)
        ctx.route(lambda u: u.startswith("https://fonts.googleapis.com/") or u.startswith("https://fonts.gstatic.com/"), lambda r: r.abort())
        ctx.add_init_script("window.__SEED = %s; window.__MODE = %s;" % (json.dumps(seed, ensure_ascii=False), json.dumps(mode)))
        ctx.add_init_script(FAKE)
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        if clock:
            page.clock.install()
        page.goto(URL)
        page.evaluate("""([s, m, sync]) => { localStorage.clear();
            if (m) localStorage.setItem('asist.v2', JSON.stringify({settings: s, mem: m}));
            if (sync) localStorage.setItem('asist.v2.sync', JSON.stringify(sync)); }""", [SETTINGS, local, sync])
        page.reload()
        if clock:
            page.clock.run_for(1500)
        page.wait_for_timeout(1200)
        return ctx, page

    def cloud(page):
        return view(page.evaluate("() => window.__dbStore"), MP)

    def notes_text(page):
        return page.evaluate("() => Array.from(document.querySelectorAll('.msg.note')).map(n => n.textContent).join(' | ')")

    def ask(page, q, wait=1200):
        page.fill("#text", q)
        page.evaluate("() => document.getElementById('form').requestSubmit()")
        page.wait_for_timeout(wait)

    # R1 the cloud memory was wiped; a fresh browser restores the newest full backup
    seed = {MP: tiny_mem(NOW - H), SP: dict(SETTINGS, _at=NOW - H),
            "data/users/%s/backup_1" % UID: full_mem("SENA", NOW - 30 * H), "data/users/%s/backup_2" % UID: full_mem("NAUJA", NOW - 5 * H)}
    ctx, page = open_page(seed)
    c = cloud(page)
    check("R1 restored newest full backup into the cloud", c[MP]["notes"][0] == "NAUJA fakt 0" and len(c[MP]["notes"]) == 12, c[MP]["notes"][:2])
    check("R1 told in the conversation", "atkūriau" in notes_text(page), notes_text(page))
    check("R1 journal says so", any(j["k"] == "atkūrimas" for j in c[MP].get("journal", [])), c[MP].get("journal"))
    ctx.close()

    # R2 a known device with a full local copy sends it back up instead
    seed = {MP: tiny_mem(NOW - H), SP: dict(SETTINGS, _at=NOW - H), "data/users/%s/backup_1" % UID: full_mem("KOPIJA", NOW - 30 * H)}
    ctx, page = open_page(seed, local=full_mem("VIETINE", NOW - 2 * H), sync={"uid": UID, "lm": NOW - 2 * H, "ls": NOW - 2 * H})
    c = cloud(page)
    check("R2 known device's full memory goes back up", c[MP]["notes"][0] == "VIETINE fakt 0", c[MP]["notes"][:2])
    ctx.close()

    # R3 an explicit clear is respected: no restore
    seed = {MP: tiny_mem(NOW - 60000, wiped=NOW - 60000), SP: dict(SETTINGS, _at=NOW - H), "data/users/%s/backup_1" % UID: full_mem("KOPIJA", NOW - 30 * H)}
    ctx, page = open_page(seed)
    c = cloud(page)
    check("R3 explicit clear is not undone", not c[MP]["notes"] and "atkūriau" not in notes_text(page), (c[MP]["notes"][:2], notes_text(page)))
    ctx.close()

    # R4 the clear buttons still work on a full memory (no false alarm)
    seed = {MP: full_mem("PILNA", NOW - H), SP: dict(SETTINGS, _at=NOW - H)}
    ctx, page = open_page(seed)
    page.evaluate("() => { document.getElementById('clearChat').click(); document.getElementById('clearSelf').click(); document.getElementById('clearSummary').click(); }")
    page.wait_for_timeout(500)
    c = cloud(page)
    check("R4 clears reach the cloud", c[MP]["history"] == [] and c[MP]["self"] == "" and c[MP]["summary"] == "" and c[MP].get("wipedAt"), {k: c[MP].get(k) for k in ["history", "self", "summary", "wipedAt"]})
    check("R4 no false 'apsauga'", not any(j["k"] == "apsauga" for j in c[MP].get("journal", [])))
    ctx.close()

    # R5 the journal: a failed answer and an uncaught error are written down and shown
    seed = {MP: full_mem("PILNA", NOW - H), SP: dict(SETTINGS, _at=NOW - H)}
    ctx, page = open_page(seed, mode="fail")
    ask(page, "ar girdi?")
    page.evaluate("() => { setTimeout(function () { throw new Error('bandomoji klaida'); }, 0); }")
    page.wait_for_timeout(300)
    jl = page.evaluate("() => document.getElementById('journalList').textContent")
    check("R5 failed answer journaled", "atsakymas: upstream_error" in jl, jl)
    check("R5 uncaught error journaled", "bandomoji klaida" in jl, jl)
    page.evaluate("() => { window.__mode = 'ok'; }")
    ask(page, "o dabar?")
    c = cloud(page)
    check("R5 journal travels with the memory", any("upstream_error" in j["m"] for j in c[MP].get("journal", [])), c[MP].get("journal"))
    ctx.close()

    # R6 the watchdog releases a stuck "thinking" and the next question works
    seed = {MP: full_mem("PILNA", NOW - H), SP: dict(SETTINGS, _at=NOW - H)}
    ctx, page = open_page(seed, mode="hang", clock=True)
    page.fill("#text", "kabo?")
    page.evaluate("() => document.getElementById('form').requestSubmit()")
    page.clock.run_for(3000)
    # jump the time (fires each due timer once) instead of playing 215 s of animation frames
    for _ in range(45):
        page.clock.fast_forward(5000)
        page.wait_for_timeout(20)
    page.wait_for_timeout(300)
    check("R6 watchdog released and said so", "atsilaisvinau" in notes_text(page), notes_text(page)[-200:])
    page.evaluate("() => { window.__mode = 'ok'; }")
    page.fill("#text", "o dabar?")
    page.evaluate("() => document.getElementById('form').requestSubmit()")
    for _ in range(20):
        page.clock.run_for(300)
        page.wait_for_timeout(50)
    c = cloud(page)
    check("R6 next question answered", c[MP]["history"][-1]["content"] == "Atsakymas.", c[MP]["history"][-1:])
    ctx.close()

    check("no page errors (besides the test's own)", not [e for e in errors if "bandomoji" not in e], errors)
    b.close()


with sync_playwright() as pw:
    run(pw)
fails = [n for n, ok in results if not ok]
print("\n%d/%d passed" % (len(results) - len(fails), len(results)))
