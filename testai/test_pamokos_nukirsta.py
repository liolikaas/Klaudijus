"""A 👍/👎 asks the model for the whole updated lesson list and replaces every lesson with what comes back.
Live on 2026-12-13 the answer was cut (thinking had eaten max_tokens), two lines came back, and 8 of 9 lessons were gone
with no trace (not in `past`, not in `fold`). A cut list must never replace the lessons; a list that drops lessons keeps
them findable as "anksčiau". Run: python testai/test_pamokos_nukirsta.py [path to index.html]"""
import os, sys, json, time
from playwright.sync_api import sync_playwright

SRC = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "index.html")
URL = "file:///" + SRC.replace("\\", "/")
NOW = int(time.time() * 1000)
results = []
LESSONS = ["[pamoka] Kai jis klausia apie techniką, atsakyk su konkrečiais skaičiais",
           "[pamoka] Kai jis pavargęs, nejuokauk apie jo darbą",
           "[pamoka] Kai jis prašo pokšto, papasakok iš karto",
           "[pamoka] Kai jis šmaikštauja, atsakyk žaismingai ir trumpai",
           "[pamoka] Kai klysti, pripažink trumpai ir eik toliau",
           "[pamoka] Kai jis siūlo veiksmą, pradėk nuo pirmo žingsnio"]
MODE = {"learn": "cut"}


def check(name, ok, info=""):
    results.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  <<" + str(info)[:400] + ">>"))


def handle(route):
    body = json.loads(route.request.post_data or "{}")
    first = body["messages"][0]["content"] if body.get("messages") else ""
    first = first if isinstance(first, str) else json.dumps(first, ensure_ascii=False)
    stop, text = "end_turn", "Mhm."
    if body.get("system"): text = "[calm] Gerai."
    elif "pokalbio skirstytojas" in first: text = "{}"
    elif "mokytis iš savo žmogaus įvertinimų" in first:
        if MODE["learn"] == "cut":
            stop, text = "max_tokens", "- Kai jis šmaikštauja, atsakyk žaismingai\n- Kai klysti, paversk tai pokštu apie save"
        else:
            # a whole list that merges two lessons and leaves one out
            text = "\n".join("- " + l.replace("[pamoka] ", "") for l in LESSONS[:4]) + "\n- Kai klysti ar jis siūlo veiksmą, būk trumpas"
    route.fulfill(status=200, content_type="application/json", body=json.dumps({"content": [{"type": "text", "text": text}], "stop_reason": stop}))


SETTINGS = {"user": "Tomas", "voiceOn": False, "narrate": False, "ambient": False, "nudge": "off", "muse": False, "dayMood": False}
MEM = {"notes": ["[projektas] Stato namą"] + LESSONS, "history": [], "summary": "", "summaryAt": NOW, "lastSeen": 0, "liked": [], "disliked": [],
       "noteT": {}, "recentOpen": [], "self": "", "them": "", "sinceReflect": 0, "reflectAt": NOW, "speaker": None, "pro": None, "fixes": [],
       "curious": [], "curDay": None, "sinceCur": 0, "bets": [], "goals": [], "musing": None, "museTry": None, "day": None}

with sync_playwright() as pw:
    chrome = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    browser = pw.chromium.launch(**({"executable_path": chrome} if os.path.exists(chrome) else {}), headless=True)
    errors = []

    def rate_once(mode):
        MODE["learn"] = mode
        ctx = browser.new_context()
        ctx.route(lambda u: u.startswith("https://fonts.googleapis.com/") or u.startswith("https://fonts.gstatic.com/"), lambda r: r.abort())
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.route("https://api.anthropic.com/**", handle)
        page.goto(URL)
        page.evaluate("""([s, m]) => { localStorage.setItem('klaudijus.cfg', JSON.stringify({anKey: 'test', search: 'off'}));
                          localStorage.setItem('asist.v2', JSON.stringify({settings: s, mem: m})); }""", [SETTINGS, MEM])
        page.reload()
        page.wait_for_timeout(600)
        page.fill("#text", "kaip sekasi?")
        page.evaluate("() => document.getElementById('form').requestSubmit()")
        page.wait_for_selector("#talk .fb .thumb", timeout=15000)
        page.wait_for_timeout(500)
        page.evaluate("() => { var t = document.querySelectorAll('#talk .fb .thumb'); t[t.length - 1].click(); }")
        page.wait_for_timeout(300)
        page.evaluate("() => { var b = document.querySelectorAll('#talk .fb button.ok'); b[b.length - 1].click(); }")
        page.wait_for_timeout(2000)
        m = page.evaluate("() => JSON.parse(localStorage.getItem('asist.v2')).mem")
        jr = page.evaluate("() => [...document.querySelectorAll('#journalList li')].map(l => l.textContent).join(' | ')")
        ctx.close()
        return m, jr

    m, jr = rate_once("cut")
    lessons = [n for n in m["notes"] if n.startswith("[pamoka]")]
    check("C1 cut answer: all 6 lessons still there", all(l in m["notes"] for l in LESSONS), lessons)
    check("C1 cut answer: written in the journal", "pamok" in jr and "nukirst" in jr, jr)

    m, jr = rate_once("whole")
    lessons = [n for n in m["notes"] if n.startswith("[pamoka]")]
    check("C2 whole answer: lessons replaced by the new list", "[pamoka] Kai klysti ar jis siūlo veiksmą, būk trumpas" in lessons and len(lessons) == 5, lessons)
    past = json.dumps(m.get("past") or [], ensure_ascii=False)
    check("C2 dropped lessons are kept as 'anksčiau' (past)", "Kai klysti, pripažink trumpai" in past and "pradėk nuo pirmo žingsnio" in past, past[:400])
    check("no page errors", not errors, errors)
    browser.close()

bad = [n for n, ok in results if not ok]
print("\n%d/%d" % (len(results) - len(bad), len(results)))
sys.exit(1 if bad else 0)
