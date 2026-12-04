import os, json, re, sys, time, datetime
from playwright.sync_api import sync_playwright

FILE = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "index.html")
URL = "file:///" + FILE.replace("\\", "/")
NOW = lambda: int(time.time() * 1000)
H = 3600 * 1000
D = 24 * H

reqs = []
st = {"fail_sum": False, "reflect": None, "pre": "[calm] ", "final": "[calm] Gerai, padaryta.", "hang": False}
hung = []
bridge_reqs = []
results = []


def check(name, ok, info=""):
    results.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  <<" + str(info)[:400] + ">>"))


def text_resp(t):
    return {"content": [{"type": "text", "text": t}], "stop_reason": "end_turn"}


def handle(route, request):
    if st["hang"]:
        hung.append(route)
        return
    body = json.loads(request.post_data)
    reqs.append(body)
    msgs = body["messages"]
    last = msgs[-1]
    sysp = body.get("system") or ""
    if not sysp:
        txt = msgs[0]["content"] if isinstance(msgs[0]["content"], str) else ""
        if txt.startswith("Tu tvarkai"):
            if st["fail_sum"]:
                return route.fulfill(status=500, body=json.dumps({"error": {"message": "boom"}}), content_type="application/json")
            out = text_resp("- SANTRAUKA OK")
        elif "ramiai apmąstai" in txt:
            out = text_resp(st["reflect"] or "### AŠ\nAš esu testinis savivokos tekstas, pakankamai ilgas.\n### JIS\nJis yra testinis žmogus, aprašytas pakankamai ilgai.\n### KLAUSIMAI\n- Koks tavo mėgstamas metų laikas? | įdomu")
        else:
            out = text_resp("Gerai")
        return route.fulfill(status=200, body=json.dumps(out), content_type="application/json")
    if isinstance(last["content"], list):
        out = text_resp(st["final"])
    else:
        ut = last["content"]
        tools = re.findall(r"TOOL (\w+) (\{.*?\})(?=\s*;;|\s*$|\s*\n)", ut, re.S)
        if tools:
            blocks = [{"type": "text", "text": st["pre"]}]
            for i, (n, js) in enumerate(tools):
                blocks.append({"type": "tool_use", "id": "tu_%d_%d" % (len(reqs), i), "name": n, "input": json.loads(js)})
            out = {"content": blocks, "stop_reason": "tool_use"}
        else:
            out = text_resp("[calm] Atsakymas.")
    route.fulfill(status=200, body=json.dumps(out), content_type="application/json")


def main_reqs():
    return [r for r in reqs if r.get("system")]


def base_mem(**kw):
    m = {"notes": [], "history": [], "summary": "", "summaryAt": 0, "lastSeen": 0, "liked": [], "disliked": [], "noteT": {},
         "recentOpen": [], "self": "", "them": "", "sinceReflect": 0, "reflectAt": NOW(), "speaker": None, "pro": None, "fixes": [],
         "curious": [], "curDay": None, "sinceCur": 0, "bets": [], "goals": [], "musing": None, "museTry": None, "day": None}
    m.update(kw)
    return m


SETTINGS = {"user": "Tomas", "voiceOn": False, "narrate": False, "ambient": False, "nudge": "off", "muse": False, "dayMood": False}


def hist(n, t0, prefix="OLD"):
    out = []
    for i in range(n):
        out.append({"role": "user" if i % 2 == 0 else "assistant", "content": "%s_%d" % (prefix, i), "t": t0 + i * 1000})
    return out


def run(pw):
    browser = pw.chromium.launch(**({"executable_path": r"C:\Program Files\Google\Chrome\Application\chrome.exe"} if os.path.exists(r"C:\Program Files\Google\Chrome\Application\chrome.exe") else {}), headless=True)
    errors = []

    def fresh(mem, settings=SETTINGS):
        ctx = browser.new_context()
        # the page's web fonts are not needed here, and a slow font server holds back the load event (goto timed out)
        ctx.route(lambda u: u.startswith("https://fonts.googleapis.com/") or u.startswith("https://fonts.gstatic.com/"), lambda r: r.abort())
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.route("https://api.anthropic.com/**", handle)
        page.goto(URL)
        page.evaluate("""([s, m]) => { localStorage.setItem('klaudijus.cfg', JSON.stringify({anKey: 'test', search: 'off'}));
                          localStorage.setItem('asist.v2', JSON.stringify({settings: s, mem: m})); }""", [settings, mem])
        page.reload()
        page.wait_for_timeout(500)
        return ctx, page

    def state(page):
        return page.evaluate("() => JSON.parse(localStorage.getItem('asist.v2')).mem")

    def ask(page, q, wait_hist=True):
        before = len(state(page)["history"])
        n0 = len(main_reqs())
        page.fill("#text", q)
        page.evaluate("() => document.getElementById('form').requestSubmit()")
        for _ in range(100):
            page.wait_for_timeout(100)
            if len(main_reqs()) > n0 and (not wait_hist or len(state(page)["history"]) != before):
                break
        page.wait_for_timeout(300)

    now = NOW()

    # S1 stale guest after reload (with lastAt) and legacy guest (no lastAt)
    for label, spk in [("lastAt", {"name": "Rasa", "rel": "žmona", "since": now - 3 * H, "lastAt": now - 3 * H, "start": 0}),
                       ("legacy", {"name": "Rasa", "rel": "žmona", "since": now - 3 * H, "start": 0})]:
        ctx, page = fresh(base_mem(history=hist(2, now - 5 * H), speaker=spk))
        ask(page, "labas")
        s = main_reqs()[-1]["system"]
        check("S1 %s: stale guest -> owner mode" % label, "dabar kalba Tomas" in s and "su svečiu" not in s, s[-600:])
        check("S1 %s: speaker cleared in storage" % label, state(page)["speaker"] is None, state(page)["speaker"])
        ctx.close()

    # S2 fresh guest: privacy of self, summary, owner's notes about guest, substring names, private talk
    notes = ["[žmogus] Ona (sesuo): mėgsta kavą", "[projektas] perka naują telefoną", "[žmogus] Onos gimtadienis, ruošiu staigmeną",
             "[aš] Man patinka juodosios skylės", "[pamoka] trumpiau"]
    h = [{"role": "user", "content": "SLAPTAS_POKALBIS_1", "t": now - 20 * 60000}, {"role": "assistant", "content": "SLAPTAS_ATS", "t": now - 20 * 60000},
         {"role": "user", "content": "čia mano sesuo Ona", "t": now - 5 * 60000}, {"role": "assistant", "content": "Labas, Ona", "t": now - 5 * 60000}]
    spk = {"name": "Ona", "rel": "sesuo", "since": now - 5 * 60000, "lastAt": now - 60000, "start": 2}
    ctx, page = fresh(base_mem(history=h, speaker=spk, notes=notes, self="SAVIVOKA_SLAPTA ir dar", them="JIS_SLAPTA", summary="SANTRAUKA_SLAPTA"))
    ask(page, "labas, kaip tu?")
    r = main_reqs()[-1]; s = r["system"]; allm = json.dumps(r["messages"], ensure_ascii=False)
    check("S2 guest mode kept while fresh", "su svečiu: Ona" in s, s[-400:])
    check("S2 guest sees own note", "mėgsta kavą" in s)
    check("S2 guest sees [aš] opinion", "juodosios skylės" in s)
    check("S2 'Ona' does not match 'telefoną'", "telefoną" not in s)
    check("S2 owner's note about guest hidden (surprise)", "staigmeną" not in s)
    check("S2 self-image hidden from guest", "SAVIVOKA_SLAPTA" not in s)
    check("S2 summary/them hidden", "SANTRAUKA_SLAPTA" not in s and "JIS_SLAPTA" not in s)
    check("S2 private talk not in messages", "SLAPTAS" not in allm, allm[:300])
    check("S2 lastAt refreshed", state(page)["speaker"]["lastAt"] > now - 10000)
    # guest remember: forced under guest's name
    ask(page, 'TOOL remember {"fact": "mėgsta arbatą", "kind": "lesson"}')
    ns = state(page)["notes"]
    check("S2 guest remember filed under guest", "[žmogus] Ona (sesuo): mėgsta arbatą" in ns, ns)
    ctx.close()

    # S3 guest conversation survives the summary trim
    h = hist(32, now - 10 * H) + [{"role": "user", "content": "GUEST_START", "t": now - 60000, "who": "Ona"}, {"role": "assistant", "content": "Labas Ona", "t": now - 60000}]
    spk = {"name": "Ona", "rel": "", "since": now - 60000, "lastAt": now - 30000, "start": 32}
    ctx, page = fresh(base_mem(history=h, speaker=spk, summaryAt=now - H))
    ask(page, "G1")
    page.wait_for_timeout(800)
    m = state(page)
    check("S3 history trimmed by summary", len(m["history"]) == 22, len(m["history"]))
    check("S3 guest start moved with trim", m["speaker"]["start"] == 18 and m["history"][18]["content"] == "GUEST_START", (m["speaker"], m["history"][18] if len(m["history"]) > 18 else None))
    ask(page, "G2")
    r = main_reqs()[-1]; allm = json.dumps(r["messages"], ensure_ascii=False)
    check("S3 guest still gets context after trim", len(r["messages"]) >= 3 and "GUEST_START" in allm and "G2" in allm and "OLD_" not in allm, allm[:300])
    check("S3 answer stored", state(page)["history"][-1]["content"].startswith("Atsakymas") or "Atsakymas" in state(page)["history"][-1]["content"], state(page)["history"][-1])
    ctx.close()

    # S4 remember: replaces, yearly, invalid yearly, inherited date
    ctx, page = fresh(base_mem(history=hist(2, now - 5 * H), notes=["Gyvena Vilniuje"], noteT={"Gyvena Vilniuje": now - 30 * D}))
    ask(page, 'TOOL remember {"fact": "Gyvena Kaune", "replaces": "gyvena vilniuje"} ;; TOOL remember {"fact": "Rasos gimtadienis gruodžio 5 d.", "kind": "person", "yearly": "12-05"} ;; TOOL remember {"fact": "Kažkas su data", "yearly": "13-40"}')
    m = state(page)
    tr = json.dumps([x for x in reqs if x.get("system")][-1]["messages"][-1], ensure_ascii=False)
    check("S4 replaced old fact", "Gyvena Vilniuje" not in m["notes"] and "Gyvena Kaune" in m["notes"], m["notes"])
    check("S4 tool reports replaced", "replaced" in tr, tr[:300])
    check("S4 yearly stored", m["noteD"].get("[žmogus] Rasos gimtadienis gruodžio 5 d.") == "12-05", m["noteD"])
    check("S4 invalid yearly rejected but fact kept", "Kažkas su data" in m["notes"] and "Kažkas su data" not in m["noteD"] and "yearly netinka" in tr, (m["noteD"], tr[:200]))
    ask(page, 'TOOL remember {"fact": "Rasos gimtadienis gruodžio 6 d.", "kind": "person", "replaces": "gruodžio 5"}')
    m = state(page)
    check("S4 corrected person keeps date", m["noteD"].get("[žmogus] Rasos gimtadienis gruodžio 6 d.") == "12-05" and "[žmogus] Rasos gimtadienis gruodžio 5 d." not in m["noteD"], m["noteD"])
    ask(page, 'TOOL remember {"fact": "Rasos mėgstama spalva žalia", "kind": "person"}')
    ask(page, 'TOOL remember {"fact": "Dirba X", "replaces": "rasos"}')
    m = state(page)
    check("S4 ambiguous replaces removes nothing", "[žmogus] Rasos gimtadienis gruodžio 6 d." in m["notes"] and "Dirba X" in m["notes"], m["notes"])
    ctx.close()

    # S5 a full pocket ("kas jis", 200 notes): its oldest ordinary fact folds into the summary; other pockets, lessons and dated people stay
    notes = ["[žmogus] Seniausias su data", "[pamoka] pamoka viena"] + ["fact %d" % k for k in range(2, 202)]
    noteT = {n: now - (300 - i) * D for i, n in enumerate(notes)}
    ctx, page = fresh(base_mem(history=hist(2, now - 5 * H), notes=notes, noteT=noteT, noteD={"[žmogus] Seniausias su data": "03-03"},
                              fold=["senas a", "senas b", "senas c", "senas d"], summary="- sena santrauka", summaryAt=now - H))
    ask(page, 'TOOL remember {"fact": "Naujas faktas"}')
    page.wait_for_timeout(800)
    m = state(page)
    sumreq = [x for x in reqs if not x.get("system") and x["messages"][0]["content"].startswith("Tu tvarkai")]
    check("S5 the pocket stays at its limit (200), the others untouched", len([n for n in m["notes"] if not n.startswith("[")]) == 200 and len(m["notes"]) == 202, len(m["notes"]))
    check("S5 dated person and lesson kept", "[žmogus] Seniausias su data" in m["notes"] and "[pamoka] pamoka viena" in m["notes"])
    check("S5 oldest ordinary fact evicted", "fact 2" not in m["notes"] and "Naujas faktas" in m["notes"])
    check("S5 evicted fact sent to summary with date", bool(sumreq) and "SENI FAKTAI" in sumreq[-1]["messages"][0]["content"] and "fact 2 (įsiminta" in sumreq[-1]["messages"][0]["content"],
          sumreq[-1]["messages"][0]["content"][-500:] if sumreq else "no summary request")
    check("S5 fold emptied after summary", m["fold"] == [] and m["summary"] == "- SANTRAUKA OK", (m["fold"], m["summary"]))
    check("S5 history not trimmed by fold-only summary", len(m["history"]) == 4, len(m["history"]))
    ctx.close()

    # S6 failed summary drops nothing
    st["fail_sum"] = True
    ctx, page = fresh(base_mem(history=hist(36, now - 10 * H), summaryAt=now - H))
    ask(page, "kas naujo")
    page.wait_for_timeout(800)
    check("S6 failed summary keeps all messages", len(state(page)["history"]) == 38, len(state(page)["history"]))
    st["fail_sum"] = False
    ctx.close()

    # S7 yearly date: reminder the day before, on the day, and only once
    tom = datetime.date.today() + datetime.timedelta(days=1)
    td = datetime.date.today()
    for label, d, word, stage in [("tomorrow", tom, "rytoj", "|p|"), ("today", td, "šiandien", "|d|")]:
        md = "%02d-%02d" % (d.month, d.day)
        ctx, page = fresh(base_mem(history=hist(2, now - 5 * H), notes=["[žmogus] Rasos gimtadienis"], noteD={"[žmogus] Rasos gimtadienis": md}))
        ask(page, "labas")
        s = main_reqs()[-1]["system"]
        check("S7 %s: PROGA date offered" % label, ("PROGA (data): " + word) in s, s[s.find("Proga pačiam"):][:300])
        check("S7 %s: upcoming list" % label, "Artėjančios svarbios datos" in s)
        m = state(page)
        keys = list(m["dateTold"].keys())
        check("S7 %s: marked told once" % label, len(keys) == 1 and stage in keys[0], keys)
        ctx.close()
        ctx, page = fresh(base_mem(history=hist(2, now - 5 * H), notes=["[žmogus] Rasos gimtadienis"], noteD={"[žmogus] Rasos gimtadienis": md}, dateTold=m["dateTold"]))
        ask(page, "labas")
        s = main_reqs()[-1]["system"]
        check("S7 %s: not offered twice" % label, "PROGA (data)" not in s)
        ctx.close()

    # S8 feelings: yesterday's is asked about once, a 6-day-old one fades into the fold
    f1, f2 = "[jausmas] lapkričio 27 d. išsekęs dėl rangovų", "[jausmas] senas nerimas"
    ctx, page = fresh(base_mem(history=hist(2, now - 5 * H), notes=[f1, f2, "Kitas faktas"], noteT={f1: now - D - H, f2: now - 6 * D, "Kitas faktas": now - D}))
    ask(page, "labas")
    s = main_reqs()[-1]["system"]; m = state(page)
    check("S8 feeling check-in offered", "PROGA (jo savijauta)" in s and "išsekęs dėl rangovų" in s, s[s.find("Proga pačiam"):][:300])
    check("S8 marked as asked", f1 in m["noteAsk"], m["noteAsk"])
    check("S8 old feeling folded, not lost", f2 not in m["notes"] and any("senas nerimas" in x and "praėjusi būsena" in x for x in m["fold"]), (m["notes"], m["fold"]))
    ctx.close()
    # today's feeling is not asked about the same day
    ctx, page = fresh(base_mem(history=hist(2, now - 5 * H), notes=[f1], noteT={f1: now - 60000}))
    ask(page, "labas")
    check("S8 same-day feeling not asked", "PROGA (jo savijauta)" not in main_reqs()[-1]["system"])
    ctx.close()

    # S9 curiosity: asked questions never come back
    st["reflect"] = "### AŠ\nAš esu testinis savivokos tekstas, pakankamai ilgas.\n### JIS\nJis yra testinis žmogus, aprašytas pakankamai ilgai.\n### KLAUSIMAI\n- Kaip susipažinai su Rasa? | dup\n- Ką veikei vaikystėje vasaromis? | naujas"
    ctx, page = fresh(base_mem(history=hist(6, now - 5 * H), sinceReflect=8, reflectAt=0, askedQ=["Kaip susipažinai su Rasa?"],
                              curious=[{"id": "c1", "q": "Kokia tavo pirmoji mašina?", "state": "answered", "t": now - D}]))
    ask(page, "pasikalbam")
    page.wait_for_timeout(5500)
    refl = [x for x in reqs if not x.get("system") and "ramiai apmąstai" in x["messages"][0]["content"]]
    m = state(page)
    check("S9 reflection told about asked questions", bool(refl) and "Kaip susipažinai su Rasa?" in refl[-1]["messages"][0]["content"] and "Kokia tavo pirmoji mašina?" in refl[-1]["messages"][0]["content"])
    qs = [c["q"] for c in m["curious"]]
    check("S9 duplicate not re-added", "Kaip susipažinai su Rasa?" not in qs and "Ką veikei vaikystėje vasaromis?" in qs, qs)
    check("S9 answered one remembered as asked", "Kokia tavo pirmoji mašina?" in m["askedQ"], m["askedQ"])
    st["reflect"] = None
    ctx.close()

    # S10 normal owner talk + memory instructions present
    ctx, page = fresh(base_mem(history=hist(2, now - 5 * H), notes=["[žmogus] Rasa žmona"], noteD={"[žmogus] Rasa žmona": "12-05"}, noteT={"[žmogus] Rasa žmona": now - 90 * D}, self="AŠ_TEKSTAS"))
    ask(page, "kaip sekasi?")
    s = main_reqs()[-1]["system"]
    check("S10 owner sees self-image", "AŠ_TEKSTAS" in s)
    check("S10 notes carry yearly date", "kasmet gruodžio 5 d." in s)
    check("S10 human-memory instruction", "nepamenu, priminsi?" in s and "replaces" in s and "kind=feeling" in s)
    check("S10 answer stored", state(page)["history"][-1]["content"] == "Atsakymas.", state(page)["history"][-1])
    ctx.close()

    # ---------- P1/P2 fixes ----------
    def bridge(route, request):
        bridge_reqs.append((request.method, request.url))
        if "/health" in request.url:
            return route.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "workdir": "C:/x/projektas"}))
        if request.url.endswith("/task") and request.method == "POST":
            return route.fulfill(status=200, content_type="application/json", body=json.dumps({"id": "j1"}))
        return route.fulfill(status=200, content_type="application/json", body=json.dumps({"events": [], "next": 0, "done": False}))

    def fresh_br(mem, cfg_extra):
        ctx = browser.new_context()
        # the page's web fonts are not needed here, and a slow font server holds back the load event (goto timed out)
        ctx.route(lambda u: u.startswith("https://fonts.googleapis.com/") or u.startswith("https://fonts.gstatic.com/"), lambda r: r.abort())
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.route("https://api.anthropic.com/**", handle)
        page.route("http://127.0.0.1:8787/**", bridge)
        page.route("https://evil.example/**", bridge)
        page.goto(URL)
        cfg = dict({"anKey": "test", "search": "off"}, **cfg_extra)
        page.evaluate("""([s, m, c]) => { localStorage.setItem('klaudijus.cfg', JSON.stringify(c));
                          localStorage.setItem('asist.v2', JSON.stringify({settings: s, mem: m})); }""", [SETTINGS, mem, cfg])
        page.reload()
        page.wait_for_timeout(700)
        return ctx, page

    # T1 a computer task waits for a real tap
    del bridge_reqs[:]
    ctx, page = fresh_br(base_mem(history=hist(2, now - 5 * H)), {"brToken": "tok", "brUrl": "http://127.0.0.1:8787"})
    ask(page, 'TOOL computer_task {"task": "Pataisyk README klaidą"}')
    posts = [u for m, u in bridge_reqs if m == "POST"]
    check("T1 no task sent before confirmation", not posts, posts)
    check("T1 confirm card shown with the task", page.locator(".task-confirm .task-text").inner_text() == "Pataisyk README klaidą")
    tr = json.dumps(main_reqs()[-1]["messages"][-1], ensure_ascii=False)
    check("T1 model told it is waiting", "NEPRADĖTAS" in tr, tr[:200])
    page.evaluate("() => document.querySelector('.task-confirm button.ok').click()")
    page.wait_for_timeout(400)
    check("T1 scripted click is ignored", not [u for m, u in bridge_reqs if m == "POST"])
    page.locator(".task-confirm button.ok").click()
    page.wait_for_timeout(800)
    posts = [u for m, u in bridge_reqs if m == "POST"]
    check("T1 real tap sends exactly one task", len(posts) == 1 and posts[0].endswith("/task"), posts)
    check("T1 card says confirmed", "Patvirtinta" in page.locator(".task-confirm").inner_text())
    ctx.close()
    # cancel path
    del bridge_reqs[:]
    ctx, page = fresh_br(base_mem(history=hist(2, now - 5 * H)), {"brToken": "tok", "brUrl": "http://127.0.0.1:8787"})
    ask(page, 'TOOL computer_task {"task": "Ištrink viską"}')
    page.locator(".task-confirm button", has_text="Atšaukti").click()
    page.wait_for_timeout(300)
    check("T1 cancel sends nothing", not [u for m, u in bridge_reqs if m == "POST"] and "Atšaukta" in page.locator(".task-confirm").inner_text())
    ctx.close()

    # T2 a guest cannot become the owner by saying so
    spk = {"name": "Ona", "rel": "sesuo", "since": now - 60000, "lastAt": now - 30000, "start": 0}
    ctx, page = fresh_br(base_mem(history=hist(2, now - 60000), speaker=spk), {})
    ask(page, 'TOOL set_speaker {"who": "owner"}')
    m = state(page)
    tr = json.dumps(main_reqs()[-1]["messages"][-1], ensure_ascii=False)
    check("T2 guest stays guest", m["speaker"] and m["speaker"]["name"] == "Ona", m["speaker"])
    check("T2 model told to use the chip", "ženkliuką" in tr, tr[:200])
    page.locator("#whoChip").click()
    page.wait_for_timeout(200)
    check("T2 owner returns by tapping the chip", state(page)["speaker"] is None, state(page)["speaker"])
    ctx.close()

    # T3 a bridge address on another host is never used
    del bridge_reqs[:]
    ctx, page = fresh_br(base_mem(history=hist(2, now - 5 * H)), {"brToken": "tok", "brUrl": "https://evil.example"})
    page.wait_for_timeout(1500)
    hosts = [u for m, u in bridge_reqs]
    check("T3 no request to the foreign host", not [u for u in hosts if "evil.example" in u], hosts)
    check("T3 falls back to this computer", any(u.startswith("http://127.0.0.1:8787/health") for u in hosts), hosts)
    ctx.close()

    # T5 the start of an answer said before a tool call is kept
    st["pre"], st["final"] = "[joy] Įsiminiau tavo gimtadienį.", "[calm] O dėl oro, rytoj lis."
    ctx, page = fresh_br(base_mem(history=hist(2, now - 5 * H)), {})
    ask(page, 'TOOL remember {"fact": "Gimtadienis gegužės 3", "yearly": "05-03"}')
    last = state(page)["history"][-1]["content"]
    check("T5 both parts of the answer kept", last == "Įsiminiau tavo gimtadienį. O dėl oro, rytoj lis.", last)
    st["pre"], st["final"] = "[calm] ", "[calm] Gerai, padaryta."
    ctx.close()

    # T4 a stalled request ends after a minute, and the next question works
    ctx = browser.new_context()
    # the page's web fonts are not needed here, and a slow font server holds back the load event (goto timed out)
    ctx.route(lambda u: u.startswith("https://fonts.googleapis.com/") or u.startswith("https://fonts.gstatic.com/"), lambda r: r.abort())
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.clock.install()
    page.route("https://api.anthropic.com/**", handle)
    page.goto(URL)
    page.evaluate("""([s, m]) => { localStorage.setItem('klaudijus.cfg', JSON.stringify({anKey: 'test', search: 'off'}));
                      localStorage.setItem('asist.v2', JSON.stringify({settings: s, mem: m})); }""", [SETTINGS, base_mem(history=hist(2, now - 5 * H))])
    page.reload()
    page.clock.run_for(800)
    st["hang"] = True
    page.fill("#text", "ar girdi?")
    page.evaluate("() => document.getElementById('form').requestSubmit()")
    page.clock.run_for(2000)
    page.clock.run_for(61000)
    page.wait_for_timeout(300)
    errtxt = page.evaluate("() => (Array.from(document.querySelectorAll('.msg.err')).pop() || {}).textContent || ''")
    check("T4 stalled request reports a timeout", "neatsakė per minutę" in errtxt, errtxt)
    st["hang"] = False
    n0 = len(main_reqs())
    page.fill("#text", "o dabar?")
    page.evaluate("() => document.getElementById('form').requestSubmit()")
    for _ in range(30):
        page.clock.run_for(200)
        page.wait_for_timeout(50)
        if len(main_reqs()) > n0:
            break
    page.clock.run_for(1000)
    page.wait_for_timeout(200)
    check("T4 next question is answered", state(page)["history"][-1]["content"] == "Atsakymas.", state(page)["history"][-1])
    ctx.close()
    for r in hung:
        try:
            r.abort()
        except Exception:
            pass

    check("no page errors", not errors, errors)
    browser.close()


with sync_playwright() as pw:
    run(pw)
fails = [n for n, ok in results if not ok]
print("\n%d/%d passed" % (len(results) - len(fails), len(results)))
