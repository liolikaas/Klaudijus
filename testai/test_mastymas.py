"""The 5.5 models think before they answer unless told not to, and that thinking is paid out of max_tokens.
With a small limit the answer stopped (stop_reason max_tokens) before its first word. In the live memory this showed as:
the summary never ran after 2026-11-17 (no episodes at all), every reflection ended "nebuvo skyrių AŠ ir JIS (nukirsta)",
and every night's sleep ended "netinkamas atsakymas". Learning had quietly stopped.

The fake API here behaves like the real one: a Haiku 5.5 call that leaves thinking on spends its first 2500 tokens thinking;
a Sonnet 5.5 call at default effort spends its first 6000; `thinking: disabled` on Sonnet 5.5 is a 400 (the API wants
`between_tools` there). Run: python testai/test_mastymas.py [path to index.html]"""
import os, sys, json, time
from playwright.sync_api import sync_playwright

SRC = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "index.html")
URL = "file:///" + SRC.replace("\\", "/")
NOW = lambda: int(time.time() * 1000)
H = 3600 * 1000
results, reqs = [], []


def check(name, ok, info=""):
    results.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  <<" + str(info)[:400] + ">>"))


def kind(body):
    first = body["messages"][0]["content"] if body.get("messages") else ""
    first = first if isinstance(first, str) else json.dumps(first, ensure_ascii=False)
    if body.get("system"): return "answer"
    if "pokalbio skirstytojas" in first: return "router"
    if "Tu tvarkai asmeninio balso asistento ilgalaikę atmintį" in first: return "summary"
    if "ramiai apmąstai" in first: return "reflect"
    if "peržiūri dieną" in first: return "sleep"
    return "other"


TEXT = {
    "router": '{"kisenes": [], "zodziai": [], "nuotaika": "", "skuba": false, "tonas": "dalykiškai", "sunku": false, "reakcija": "neutralu", "pastaba": "", "humoras": "nebuvo", "juokelio": false, "ilgis": "sakinys"}',
    "summary": "### SANTRAUKA\n- Tomas stato namą, mėgsta trumpus atsakymus.\n### EPIZODAI\n- 2026-12-10 | 4 | Tomas nusprendė dengti stogą pavasarį",
    "reflect": "### AŠ\nAš esu Klaudijus, man smagu su juo ginčytis apie stogus ir planus, mokausi kalbėti trumpiau.\n### JIS\nAtrodo, Tomas skuba ir vertina tiesų žodį, nemėgsta ilgų paaiškinimų.\n### KLAUSIMAI\n- Kodėl pasirinko čerpes? | įdomu jo logika\n### SAVIKRITIKA\n-\n### PASAKOJAU\n-",
    "sleep": "### JUNGTYS\n- 1 | 2 | abu apie namą\n### PASENO\n-\n### KLAIDOS\n-\n### PAMOKOS\n-",
    "answer": "[calm] Gerai.",
    "other": "Mhm.",
}


def handle(route):
    body = json.loads(route.request.post_data or "{}")
    k = kind(body)
    reqs.append({"kind": k, "model": body.get("model"), "max_tokens": body.get("max_tokens"), "thinking": body.get("thinking"), "output_config": body.get("output_config")})
    model, th = body.get("model", ""), (body.get("thinking") or {}).get("type")
    if "sonnet-5-5" in model and th == "disabled":
        return route.fulfill(status=400, content_type="application/json",
                             body=json.dumps({"type": "error", "error": {"type": "invalid_request_error", "message": "thinking.type disabled is not supported for this model; use between_tools"}}))
    think = 0
    if "haiku-5-5" in model and th != "disabled": think = 2500
    if "sonnet-5-5" in model and th not in ("disabled", "between_tools"):
        think = 6000 if (body.get("output_config") or {}).get("effort") in (None, "high") else 3000
    if think and body.get("max_tokens", 0) <= think:
        resp = {"content": [{"type": "thinking", "thinking": "", "signature": "x"}], "stop_reason": "max_tokens"}
    else:
        resp = {"content": ([{"type": "thinking", "thinking": "", "signature": "x"}] if think else []) + [{"type": "text", "text": TEXT[k]}], "stop_reason": "end_turn"}
    route.fulfill(status=200, content_type="application/json", body=json.dumps(resp))


def hist(n, t0):
    words = ["stogas", "čerpės", "namas", "pamatai", "langai", "šildymas"]
    return [{"role": "user" if i % 2 == 0 else "assistant", "content": "apie %s ir planus %d" % (words[i % 6], i), "t": t0 + i * 60000} for i in range(n)]


def base_mem(**kw):
    m = {"notes": ["[projektas] Stato namą Panevėžyje", "[projektas] Stogui renkasi čerpes"], "history": [], "summary": "", "summaryAt": 0,
         "lastSeen": 0, "liked": [], "disliked": [], "noteT": {}, "recentOpen": [], "self": "", "them": "", "sinceReflect": 0, "reflectAt": NOW(),
         "speaker": None, "pro": None, "fixes": [], "curious": [], "curDay": None, "sinceCur": 0, "bets": [], "goals": [], "musing": None, "museTry": None, "day": None}
    m.update(kw)
    return m


SETTINGS = {"user": "Tomas", "voiceOn": False, "narrate": False, "ambient": False, "nudge": "off", "muse": False, "dayMood": False}


with sync_playwright() as pw:
    chrome = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    browser = pw.chromium.launch(**({"executable_path": chrome} if os.path.exists(chrome) else {}), headless=True)
    errors = []

    def fresh(mem):
        ctx = browser.new_context()
        ctx.route(lambda u: u.startswith("https://fonts.googleapis.com/") or u.startswith("https://fonts.gstatic.com/"), lambda r: r.abort())
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.route("https://api.anthropic.com/**", handle)
        page.goto(URL)
        page.evaluate("""([s, m]) => { localStorage.setItem('klaudijus.cfg', JSON.stringify({anKey: 'test', search: 'off'}));
                          localStorage.setItem('asist.v2', JSON.stringify({settings: s, mem: m})); }""", [SETTINGS, mem])
        page.reload()
        page.wait_for_timeout(600)
        return ctx, page

    state = lambda page: page.evaluate("() => JSON.parse(localStorage.getItem('asist.v2')).mem")
    journal = lambda page: page.evaluate("() => [...document.querySelectorAll('#journalList li')].map(l => l.textContent).join(' | ')")

    def ask(page, q):
        n0 = len([r for r in reqs if r["kind"] == "answer"])
        page.fill("#text", q)
        page.evaluate("() => document.getElementById('form').requestSubmit()")
        for _ in range(80):
            page.wait_for_timeout(100)
            if len([r for r in reqs if r["kind"] == "answer"]) > n0: break
        page.wait_for_timeout(1500)

    now = NOW()

    # T1 summary: 40 messages (> 34) make him fold the oldest into the summary and write episodes
    ctx, page = fresh(base_mem(history=hist(40, now - 30 * H), summaryAt=now - 2 * 864e5))
    ask(page, "kaip ten mūsų stogas?")
    m = state(page)
    check("T1 summary actually written", "Tomas stato namą" in (m.get("summary") or ""), (m.get("summary"), [r for r in reqs if r["kind"] == "summary"]))
    check("T1 episodes written", any("stogą" in json.dumps(e, ensure_ascii=False) for e in (m.get("episodes") or [])), m.get("episodes"))
    check("T1 history folded (fewer than 40 + 2)", len(m["history"]) < 40, len(m["history"]))
    ctx.close()

    # T2 reflection by the button: self and them get rewritten, nothing about a cut answer in the journal
    ctx, page = fresh(base_mem(history=hist(12, now - 2 * H)))
    page.evaluate("() => document.getElementById('reflectNow').click()")
    page.wait_for_timeout(2500)
    m = state(page)
    check("T2 reflection rewrote 'self'", "man smagu su juo ginčytis" in (m.get("self") or ""), (m.get("self"), journal(page)))
    check("T2 reflection rewrote 'them'", "vertina tiesų žodį" in (m.get("them") or ""), m.get("them"))
    check("T2 journal has no 'nebuvo skyrių'", "nebuvo skyrių" not in journal(page), journal(page))
    ctx.close()

    # T3 the nightly sleep (Sonnet): must not send `disabled` (400) and must leave room for its thinking
    ctx, page = fresh(base_mem(history=hist(12, now - 2 * H)))
    page.evaluate("() => document.getElementById('sleepNow').click()")
    page.wait_for_timeout(3000)
    jr = journal(page)
    sl = [r for r in reqs if r["kind"] == "sleep"]
    check("T3 sleep request was sent", len(sl) >= 1, reqs[-5:])
    check("T3 sleep not 'netinkamas atsakymas' / api_error", "netinkamas" not in jr and "api_error" not in jr and "invalid_request" not in jr, jr)
    check("T3 sleep wrote its outcome to the journal", "miegas" in jr and "sąsajos" in jr, jr)
    ctx.close()

    # T4 request shape: every Haiku background call answers straight; the main answer keeps room for thinking
    bg = [r for r in reqs if r["kind"] in ("router", "summary", "reflect") and "haiku" in (r["model"] or "")]
    check("T4 background Haiku calls have thinking disabled", bg and all((r["thinking"] or {}).get("type") == "disabled" for r in bg), bg)
    ans = [r for r in reqs if r["kind"] == "answer"]
    check("T4 main answer has room for thinking (max_tokens >= 4000)", ans and all(r["max_tokens"] >= 4000 for r in ans), ans)
    check("T4 no request sends thinking disabled to Sonnet 5.5", not [r for r in reqs if "sonnet-5-5" in (r["model"] or "") and (r["thinking"] or {}).get("type") == "disabled"], "")
    check("no page errors", not errors, errors)
    browser.close()

bad = [n for n, ok in results if not ok]
print("\n%d/%d" % (len(results) - len(bad), len(results)))
sys.exit(1 if bad else 0)
