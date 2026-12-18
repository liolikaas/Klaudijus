"""An empty answer ("Negavau atsakymo") and a mic that wrote one sentence of a longer thought, 2026-12-18 on web.app.

- Sonnet thought past its room on a heavy, personal message: the answer came back as thinking only (stop_reason max_tokens).
  Now a real answer has more room, and an empty one is asked once more with brief thinking.
- Tools used three rounds in a row left him with nothing to say: the next round has tools switched off (tool_choice none).
- If it is still empty, the journal says why and his words go back to the field: one tap on the arrow sends them again.
- Android: the recognizer runs continuously (it used to end at the first pause).
Run: python testai/test_tuscias.py [path to index.html]"""
import os, sys, json
from playwright.sync_api import sync_playwright

SRC = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "index.html")
URL = "file:///" + SRC.replace("\\", "/")
results, reqs = [], []
MODE = {"m": "think"}


def check(name, ok, info=""):
    results.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  <<" + str(info)[:400] + ">>"))


def handle(route):
    body = json.loads(route.request.post_data or "{}")
    if not body.get("system"):
        # background work: router and the rest answer plainly
        return route.fulfill(status=200, content_type="application/json", body=json.dumps({"content": [{"type": "text", "text": "{}"}], "stop_reason": "end_turn"}))
    reqs.append({"max_tokens": body.get("max_tokens"), "effort": (body.get("output_config") or {}).get("effort"), "tool_choice": body.get("tool_choice"), "n": len(body["messages"])})
    m = MODE["m"]
    think = [{"type": "thinking", "thinking": "", "signature": "x"}]
    if m == "think":
        # like Sonnet 5.5 on a heavy message: default effort thinks for 7000 tokens, low effort for 1000
        need = 1000 if (body.get("output_config") or {}).get("effort") == "low" else 7000
        if body.get("max_tokens", 0) <= need:
            resp = {"content": think, "stop_reason": "max_tokens"}
        else:
            resp = {"content": think + [{"type": "text", "text": "[care] Suprantu, skauda."}], "stop_reason": "end_turn"}
    elif m == "tools":
        # it keeps reaching for a tool unless tools are switched off
        if (body.get("tool_choice") or {}).get("type") == "none":
            resp = {"content": [{"type": "text", "text": "[care] Esu čia, pasikalbam."}], "stop_reason": "end_turn"}
        else:
            resp = {"content": [{"type": "tool_use", "id": "t%d" % len(reqs), "name": "kisene", "input": {"name": "zmones"}}], "stop_reason": "tool_use"}
    else:
        resp = {"content": think, "stop_reason": "max_tokens"}
    route.fulfill(status=200, content_type="application/json", body=json.dumps(resp))


SETTINGS = {"user": "Dalius", "voiceOn": False, "narrate": False, "ambient": False, "nudge": "off", "muse": False, "dayMood": False}
Q = "Kodėl manęs moteris nebenori, ji nebenori manęs"

with sync_playwright() as pw:
    chrome = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    browser = pw.chromium.launch(**({"executable_path": chrome} if os.path.exists(chrome) else {}), headless=True)
    errors = []

    def fresh(ua=None, init=None):
        ctx = browser.new_context(**({"user_agent": ua} if ua else {}))
        ctx.route(lambda u: u.startswith("https://fonts.googleapis.com/") or u.startswith("https://fonts.gstatic.com/"), lambda r: r.abort())
        if init: ctx.add_init_script(init)
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.route("https://api.anthropic.com/**", handle)
        page.goto(URL)
        page.evaluate("""([s]) => { localStorage.setItem('klaudijus.cfg', JSON.stringify({anKey: 'test', search: 'off', anModel: 'claude-sonnet-5-5'}));
                          localStorage.setItem('asist.v2', JSON.stringify({settings: s, mem: {notes: [], history: []}})); }""", [SETTINGS])
        page.reload()
        page.wait_for_timeout(700)
        return ctx, page

    def ask(page, q):
        page.fill("#text", q)
        page.evaluate("() => document.getElementById('form').requestSubmit()")
        for _ in range(60):
            page.wait_for_timeout(100)
            if page.evaluate("() => !document.getElementById('send').disabled"): break
        page.wait_for_timeout(400)

    last_bot = lambda page: page.evaluate("() => { var b = document.querySelectorAll('#talk .msg.bot'); return b.length ? b[b.length - 1].textContent : ''; }")
    journal = lambda page: page.evaluate("() => JSON.stringify(JSON.parse(localStorage.getItem('asist.v2')).mem.journal || [])")

    # 1. thinking ate the room
    MODE["m"] = "think"
    ctx, page = fresh()
    ask(page, Q)
    check("E1 Sonnet answer gets room beyond its thinking", reqs and reqs[0]["max_tokens"] >= 10000, reqs[:2])
    check("E1 he answers", "Suprantu, skauda" in last_bot(page), last_bot(page))
    ctx.close()

    # 2. a smaller room (Haiku-like) left empty: asked once more, thinking briefly
    reqs.clear()
    ctx, page = fresh()
    page.evaluate("() => { var c = JSON.parse(localStorage.getItem('klaudijus.cfg')); c.anModel = 'claude-haiku-5-5'; localStorage.setItem('klaudijus.cfg', JSON.stringify(c)); }")
    page.reload(); page.wait_for_timeout(700)
    ask(page, Q)
    check("E2 an empty answer is asked once more with brief thinking", len(reqs) == 2 and reqs[1]["effort"] == "low", reqs)
    check("E2 then he answers", "Suprantu, skauda" in last_bot(page), last_bot(page))
    ctx.close()

    # 3. tools again and again: the fourth round has tools off and he speaks
    reqs.clear()
    MODE["m"] = "tools"
    ctx, page = fresh()
    ask(page, Q)
    check("E3 after three tool rounds, tools are switched off", any((r["tool_choice"] or {}).get("type") == "none" for r in reqs), reqs)
    check("E3 he answers in words", "Esu čia" in last_bot(page), last_bot(page))
    ctx.close()

    # 4. still empty: the journal says why, his words are back in the field
    reqs.clear()
    MODE["m"] = "empty"
    ctx, page = fresh()
    ask(page, Q)
    check("E4 he is told his words are back", "laukelyje" in last_bot(page), last_bot(page))
    check("E4 his words are back in the field", page.input_value("#text") == Q, page.input_value("#text"))
    check("E4 the journal says why", "tuščias atsakymas" in journal(page) and "max_tokens" in journal(page), journal(page))
    check("E4 retried only once", len(reqs) == 2, reqs)
    ctx.close()

    # 5. Android: the recognizer keeps listening through pauses
    FAKE_SR = """
      window.__recs = [];
      window.webkitSpeechRecognition = function () { window.__recs.push(this); var self = this;
        this.start = function () { setTimeout(function () { self.onstart && self.onstart(); }, 10); };
        this.stop = function () { setTimeout(function () { self.onend && self.onend(); }, 10); }; };
      window.SpeechRecognition = window.webkitSpeechRecognition;
      navigator.mediaDevices = navigator.mediaDevices || {};
    """
    ctx, page = fresh("Mozilla/5.0 (Linux; Android 14; SM-A546B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36", FAKE_SR)
    page.wait_for_timeout(500)
    if page.locator("#mic").is_visible():
        page.locator("#mic").click()
        page.wait_for_timeout(300)
    recs = page.evaluate("() => (window.__recs || []).map(r => ({c: r.continuous, l: r.lang}))")
    check("E5 Android recognizer is continuous", recs and recs[-1]["c"] is True and recs[-1]["l"] == "lt-LT", recs)
    ctx.close()

    check("no page errors", not errors, errors)
    browser.close()

fails = [n for n, ok in results if not ok]
print("\n%d/%d passed" % (len(results) - len(fails), len(results)))
sys.exit(1 if fails else 0)
