"""Cloud sync tests for Klaudijus: a fake Firebase (served instead of the gstatic SDK) backed by a shared in-Python cloud,
so several browser contexts behave like several devices of the same person."""
import os, json, re, sys, time, os, tempfile
from playwright.sync_api import sync_playwright
from atmintis import joined, view, is_mem_path, Cloud

SRC = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "index.html")
NOW = lambda: int(time.time() * 1000)
H = 3600 * 1000

html = open(SRC, encoding="utf-8").read()
assert "var FB_CONFIG = " in html, "no FB_CONFIG line"
test_html = re.sub(r"var FB_CONFIG = [^;]*;", 'var FB_CONFIG = { apiKey: "test", authDomain: "t.firebaseapp.com", projectId: "t" };', html, count=1)
tmpdir = tempfile.mkdtemp()
TEST_FILE = os.path.join(tmpdir, "index.html")
open(TEST_FILE, "w", encoding="utf-8").write(test_html)
URL = "file:///" + TEST_FILE.replace("\\", "/")
OFF_FILE = os.path.join(tmpdir, "off.html")
open(OFF_FILE, "w", encoding="utf-8").write(re.sub(r"var FB_CONFIG = [^;]*;", "var FB_CONFIG = null;", html, count=1))
URL_OFF = "file:///" + OFF_FILE.replace("\\", "/")

FAKE_FB = r"""
window.firebase = (function () {
  function uid() { try { return localStorage.getItem('__fakeUid'); } catch (e) { return null; } }
  function user() { var u = uid(); return u ? { uid: u, email: u + '@test.lt' } : null; }
  var auth = function () { return {
    onAuthStateChanged: function (cb) { setTimeout(function () { cb(user()); }, 5); return function () {}; },
    signInWithPopup: function () { localStorage.setItem('__fakeUid', 'u1'); return Promise.resolve({ user: user() }); },
    signOut: function () { localStorage.removeItem('__fakeUid'); return Promise.resolve(); }
  }; };
  auth.GoogleAuthProvider = function () {};
  return {
    apps: [],
    initializeApp: function (c) { this.apps.push(c); },
    auth: auth,
    firestore: function () { return { doc: function (p) { return {
      get: function () { var d = +(localStorage.getItem('__getDelay') || 0);
        return new Promise(function (r) { setTimeout(r, d); }).then(function () { return fetch('https://fakecloud.test/get?p=' + encodeURIComponent(p)).then(function (r) { return r.json(); })
        .then(function (d) { return { exists: !!d, data: function () { return d; } }; }); }); },
      set: function (b) { return fetch('https://fakecloud.test/set?p=' + encodeURIComponent(p), { method: 'POST', body: JSON.stringify(b) })
        .then(function (r) { if (!r.ok) throw new Error('write failed'); }); }
    }; } }; }
  };
})();
"""

CLOUD = Cloud(["data/users/u1/memory"])
writes = []
reqs = []
st = {"get_delay": 0, "fail_set": False, "fail_sdk": False}
results = []


def check(name, ok, info=""):
    results.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  <<" + str(info)[:400] + ">>"))


def bad_for_firestore(v, path="", parent_list=False):
    """Firestore rejects arrays directly inside arrays, empty keys and __reserved__ keys."""
    if isinstance(v, list):
        if parent_list:
            return path + " (array in array)"
        for i, x in enumerate(v):
            r = bad_for_firestore(x, path + "[%d]" % i, True)
            if r: return r
    elif isinstance(v, dict):
        for k, x in v.items():
            if k == "" or (k.startswith("__") and k.endswith("__")):
                return path + " bad key %r" % k
            r = bad_for_firestore(x, path + "." + k, False)
            if r: return r
    return None


def api(route, request):
    body = json.loads(request.post_data)
    reqs.append(body)
    last = body["messages"][-1]
    if not body.get("system"):
        t = text = "- SANTRAUKA OK" if str(body["messages"][0]["content"]).startswith("Tu tvarkai") else "Gerai"
    else:
        t = "[calm] Gerai, padaryta." if isinstance(last["content"], list) else "[calm] Atsakymas."
    route.fulfill(status=200, content_type="application/json", body=json.dumps({"content": [{"type": "text", "text": t}], "stop_reason": "end_turn"}))


def fake_cloud(route, request):
    p = re.search(r"[?&]p=([^&]+)", request.url).group(1)
    from urllib.parse import unquote
    p = unquote(p)
    if "/get" in request.url:
        return route.fulfill(status=200, content_type="application/json", body=json.dumps(CLOUD.raw_get(p)))
    if st["fail_set"]:
        return route.fulfill(status=500, body="no")
    b = json.loads(request.post_data)
    CLOUD.raw_set(p, b)
    writes.append((p, b, NOW()))
    route.fulfill(status=200, body="{}", content_type="application/json")


def sdk(route, request):
    if st["fail_sdk"]:
        return route.abort()
    body = FAKE_FB if "firebase-app-compat" in request.url else "/* ok */"
    route.fulfill(status=200, content_type="application/javascript", body=body)


SETTINGS = {"user": "Tomas", "voiceOn": False, "narrate": False, "ambient": False, "nudge": "off", "muse": False, "dayMood": False}


def mem(**kw):
    m = {"notes": [], "history": [], "summary": "", "noteT": {}, "reflectAt": NOW(), "sinceReflect": 0}
    m.update(kw)
    return m


MP, SP = "data/users/u1/memory", "data/users/u1/settings"


def run(pw):
    browser = pw.chromium.launch(**({"executable_path": r"C:\Program Files\Google\Chrome\Application\chrome.exe"} if os.path.exists(r"C:\Program Files\Google\Chrome\Application\chrome.exe") else {}), headless=True)
    errors = []

    def device(url=URL, uid="u1", local=None, sync=None, settings=SETTINGS, wait=True, delay=0):
        ctx = browser.new_context()
        # the page's web fonts are not needed here, and a slow font server holds back the load event (goto timed out)
        ctx.route(lambda u: u.startswith("https://fonts.googleapis.com/") or u.startswith("https://fonts.gstatic.com/"), lambda r: r.abort())
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.route("https://api.anthropic.com/**", api)
        page.route("https://fakecloud.test/**", fake_cloud)
        page.route("https://www.gstatic.com/firebasejs/**", sdk)
        page.goto(url)
        page.evaluate("""([s, m, sync, uid, delay]) => {
            localStorage.clear();
            if (delay) localStorage.setItem('__getDelay', String(delay));
            localStorage.setItem('klaudijus.cfg', JSON.stringify({anKey: 'test', search: 'off'}));
            if (m) localStorage.setItem('asist.v2', JSON.stringify({settings: s, mem: m}));
            if (sync) localStorage.setItem('asist.v2.sync', JSON.stringify(sync));
            if (uid) localStorage.setItem('__fakeUid', uid); }""", [settings, local, sync, uid, delay])
        page.reload()
        if wait:
            page.wait_for_timeout(900)
        return ctx, page

    def local(page):
        return page.evaluate("() => JSON.parse(localStorage.getItem('asist.v2') || 'null')")

    def status(page):
        return page.evaluate("() => (document.getElementById('stStore') || {}).textContent || ''")

    def ask(page, q):
        n0 = len([r for r in reqs if r.get("system")])
        page.fill("#text", q)
        page.evaluate("() => document.getElementById('form').requestSubmit()")
        for _ in range(60):
            page.wait_for_timeout(100)
            if len([r for r in reqs if r.get("system")]) > n0:
                break
        page.wait_for_timeout(600)

    now = NOW()

    # C1 cloud switched off (FB_CONFIG null): nothing changes, no cloud box, no SDK loaded
    ctx, page = device(url=URL_OFF, uid=None, local=mem(notes=["A"]))
    check("C1 off: no cloud box", page.evaluate("() => !document.getElementById('cloudBox')"))
    check("C1 off: status says this device", "tik šiame įrenginyje" in status(page), status(page))
    ask(page, "labas")
    check("C1 off: talk works", (local(page)["mem"]["history"] or [{}])[-1].get("content") == "Atsakymas.")
    ctx.close()

    # C2 signed out: box with sign-in button, memory stays local
    ctx, page = device(uid=None, local=mem(notes=["A"]))
    vis = page.evaluate("() => { var b = document.getElementById('cloudBox'); return b && !b.hidden && !b.querySelector('.cloud-in').hidden && b.querySelector('.cloud-out').hidden; }")
    check("C2 signed out: sign-in button shown", vis)
    check("C2 signed out: local status", "tik šiame" in status(page), status(page))
    check("C2 signed out: nothing written to cloud", not writes)
    # sign in through the button -> reload -> first sync uploads the local memory
    page.evaluate("() => document.querySelector('#cloudBox .cloud-in').click()")
    page.wait_for_timeout(1500)
    check("C2 sign-in uploads local memory", CLOUD.get(MP, {}).get("notes") == ["A"] and CLOUD[MP].get("_at"), CLOUD.get(MP))
    check("C2 sign-in uploads settings", CLOUD.get(SP, {}).get("user") == "Tomas", CLOUD.get(SP))
    check("C2 status synced", "debesyje" in status(page), status(page))
    si = page.evaluate("() => JSON.parse(localStorage.getItem('asist.v2.sync'))")
    check("C2 device remembers account", si.get("uid") == "u1", si)
    ask(page, "kaip sekasi")
    check("C2 talk reaches cloud", CLOUD[MP]["history"][-1]["content"] == "Atsakymas.", CLOUD[MP]["history"][-1:])
    ctx.close()

    # C3 a second device with its own never-synced memory: the cloud wins, the local copy is kept as a backup
    nw = len(writes)
    ctx, page = device(local=mem(notes=["B_vietinis"]))
    lm = local(page)["mem"]
    check("C3 new device takes cloud memory", lm["notes"] == ["A"], lm["notes"])
    check("C3 cloud not overwritten by the new device", CLOUD[MP]["notes"] == ["A"] and not any("B_vietinis" in json.dumps(w[1], ensure_ascii=False) for w in writes[nw:]))
    bk = page.evaluate("() => localStorage.getItem('asist.v2.backup') || ''")
    check("C3 local copy kept as backup", "B_vietinis" in bk)
    check("C3 shows the cloud talk", page.evaluate("() => document.getElementById('talk').textContent.indexOf('Atsakymas.') !== -1"))
    ctx.close()

    # C4 a known device changed things offline (newer than the cloud): its copy goes up
    CLOUD[MP] = dict(mem(notes=["SENAS_DEBESIS"]), _at=now - 2 * H)
    ctx, page = device(local=mem(notes=["NAUJAS_VIETINIS"]), sync={"uid": "u1", "lm": now - 60000, "ls": now - 3 * H})
    check("C4 newer local memory uploaded", CLOUD[MP]["notes"] == ["NAUJAS_VIETINIS"], CLOUD[MP]["notes"])
    check("C4 local kept", local(page)["mem"]["notes"] == ["NAUJAS_VIETINIS"])
    ctx.close()

    # C5 a known device that is behind: the cloud wins, nothing written back
    CLOUD[MP] = dict(mem(notes=["NAUJAS_DEBESIS"]), _at=now - 60000)
    nw = len(writes)
    ctx, page = device(local=mem(notes=["SENAS_VIETINIS"]), sync={"uid": "u1", "lm": now - 2 * H, "ls": now - 2 * H})
    check("C5 newer cloud memory taken", local(page)["mem"]["notes"] == ["NAUJAS_DEBESIS"], local(page)["mem"]["notes"])
    check("C5 no memory write on load", not [w for w in writes[nw:] if is_mem_path(w[0], MP)])
    ctx.close()
    # and after reload it stays consistent (the taken copy is not mistaken for a newer local one)
    nw = len(writes)
    ctx, page = device(local=None, sync=None)  # fresh profile, cloud only
    check("C5 fresh profile gets cloud", local(page)["mem"]["notes"] == ["NAUJAS_DEBESIS"])
    ctx.close()

    # C6 talking before the cloud answers: nothing reaches the cloud until the decision, and the cloud copy is not lost
    CLOUD[MP] = dict(mem(notes=["DEBESIES_FAKTAS"], history=[{"role": "user", "content": "senas", "t": now - H}, {"role": "assistant", "content": "senas ats", "t": now - H}]), _at=now - H)
    nw = len(writes)
    ctx, page = device(local=mem(notes=["VIETINIS"]), wait=False, delay=2500)
    page.wait_for_timeout(400)
    ask(page, "greitas klausimas")
    early = [w for w in writes[nw:]]
    check("C6 no cloud write before the decision", not early, early[:1])
    page.wait_for_timeout(3500)
    check("C6 cloud fact survives", "DEBESIES_FAKTAS" in CLOUD[MP]["notes"] and "DEBESIES_FAKTAS" in local(page)["mem"]["notes"], (CLOUD[MP]["notes"], local(page)["mem"]["notes"]))
    ctx.close()

    # C7 the SDK cannot load (offline): he keeps working from this device
    st["fail_sdk"] = True
    ctx, page = device(local=mem(notes=["A"]))
    txt = page.evaluate("() => document.querySelector('#cloudBox p').textContent")
    check("C7 offline explained", "nepasiekiamas" in txt, txt)
    ask(page, "labas")
    check("C7 offline talk works and is stored locally", local(page)["mem"]["history"][-1]["content"] == "Atsakymas.")
    st["fail_sdk"] = False
    ctx.close()

    # C8 a failed write is reported, and the next good write clears it
    ctx, page = device(local=mem(notes=["A"]), sync={"uid": "u1", "lm": now - 5 * H, "ls": now - 5 * H})
    st["fail_set"] = True
    ask(page, "pirmas")
    check("C8 failed write shown", "nepasiekiamas" in status(page), status(page))
    st["fail_set"] = False
    ask(page, "antras")
    check("C8 recovered after next write", "sinchronizuota" in status(page) and CLOUD[MP]["history"][-1]["content"] == "Atsakymas.", status(page))
    ctx.close()

    # C9 everything written is valid for Firestore (no arrays in arrays, no bad keys)
    bad = [(p, bad_for_firestore(b)) for p, b, _ in writes if bad_for_firestore(b)]
    check("C9 all writes Firestore-valid", not bad, bad[:3])
    # a rich memory (bets, goals with logs, musing sources, dated notes) is valid too
    rich = mem(notes=["[žmogus] Rasa"], noteD={"[žmogus] Rasa": "12-05"}, bets=[{"id": "b1", "kind": "bet", "text": "x", "status": "open"}],
               goals=[{"id": "t1", "text": "y", "status": "active", "log": [{"t": now, "note": "z"}]}], musing={"d": "x", "topic": "t", "text": "tt", "sources": ["a | b"]},
               fixes=[{"q": "a", "old": "b", "better": "c"}], liked=[{"q": "a", "a": "b", "why": "c"}])
    nw = len(writes)
    ctx, page = device(local=rich, sync={"uid": "u1", "lm": NOW() + 60000, "ls": now - 5 * H})
    w = [x for x in writes[nw:] if x[0] == MP]
    check("C9 rich memory uploaded and valid", bool(w) and not bad_for_firestore(w[-1][1]), w[-1][1] if w else None)
    ctx.close()


    # C10 daily backup: the first change of the day saves the memory as it was BEFORE it, once a day
    import datetime as _dt
    slot = (_dt.date.today().isoweekday()) % 7  # JS getDay(): Sunday = 0
    BP = "data/users/u1/backup_%d" % slot
    CLOUD.pop(BP, None)
    CLOUD[MP] = dict(mem(notes=["VAKAR_BUVO"]), _at=now - 5 * H)
    ctx, page = device(local=mem(notes=["VAKAR_BUVO"]), sync={"uid": "u1", "lm": now - 6 * H, "ls": now - 6 * H})
    ask(page, "pirmas šiandien")
    check("C10 backup holds the memory before today's change", CLOUD.get(BP, {}).get("notes") == ["VAKAR_BUVO"] and not any(
        h.get("content") == "pirmas šiandien" for h in CLOUD.get(BP, {}).get("history", [])), CLOUD.get(BP))
    check("C10 main memory has today's talk", CLOUD[MP]["history"][-1]["content"] == "Atsakymas.")
    nb = len([w for w in writes if w[0] == BP])
    ask(page, "antras šiandien")
    check("C10 only one backup per day", len([w for w in writes if w[0] == BP]) == nb)
    ctx.close()
    # a reload the same day does not overwrite the morning backup
    ctx, page = device(local=None, sync={"uid": "u1", "lm": 0, "ls": 0, "bk": _dt.date.today().strftime("%a %b %d %Y")})
    ask(page, "trečias")
    check("C10 reload same day keeps the backup", CLOUD.get(BP, {}).get("notes") == ["VAKAR_BUVO"], CLOUD.get(BP, {}).get("notes"))
    ctx.close()

    check("no page errors", not errors, errors)
    browser.close()


with sync_playwright() as pw:
    run(pw)
fails = [n for n, ok in results if not ok]
print("\n%d/%d passed" % (len(results) - len(fails), len(results)))
