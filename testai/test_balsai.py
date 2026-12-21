"""ElevenLabs voice list (standalone, no claude.ai): on the free plan the API speaks with ElevenLabs' own voices and with
voices he designed himself (Voice Design), so those are marked usable and his own come first; voices saved from the Voice
Library and clones are marked as needing a paid plan."""
import os, json, sys
from playwright.sync_api import sync_playwright

SRC = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "index.html")
VOICES = {"voices": [
    {"voice_id": "pre1", "name": "Adam", "category": "premade"},
    {"voice_id": "lib1", "name": "Bibliotekos", "category": "generated", "is_owner": False, "sharing": {"original_voice_id": "x"}},
    {"voice_id": "gen1", "name": "Klaudijus", "category": "generated", "is_owner": True},
    {"voice_id": "clo1", "name": "Klonas", "category": "cloned"},
    {"voice_id": "pro1", "name": "Profas", "category": "professional"},
]}
results = []


def check(name, ok, info=""):
    results.append((name, bool(ok)))
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  <<" + str(info)[:300] + ">>"))


with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))

    def route(r):
        u = r.request.url
        if "api.elevenlabs.io/v1/voices" in u:
            return r.fulfill(status=200, content_type="application/json", body=json.dumps(VOICES))
        if u.startswith("file:"):
            return r.continue_()
        return r.abort()
    pg.route("**/*", route)
    pg.add_init_script("localStorage.setItem('klaudijus.cfg', JSON.stringify({elKey:'e', elVoice:'pre1', elVoiceName:'Adam', anKey:''}));")
    pg.goto("file://" + SRC)
    pg.wait_for_timeout(1500)
    pg.evaluate("""() => { var b = [...document.querySelectorAll('button')].find(x => x.textContent.trim() === 'Įkelti mano balsus'); b.click(); }""")
    # wait for the answer, not the clock: under load the fetch takes over 800 ms and the list was read too early (2026-12-21)
    pg.wait_for_function("() => [...document.querySelectorAll('p.hint')].some(x => /Rasta balsų|Nepavyko/.test(x.textContent))", timeout=10000)
    opts = pg.evaluate("() => [...document.querySelectorAll('#kVoice option')].map(o => [o.value, o.textContent])")
    names = dict(opts)
    check("his own designed voice is usable", names.get("gen1", "").startswith("✓") and "tavo sukurtas" in names.get("gen1", ""), opts)
    check("his own designed voice comes first", opts and opts[0][0] == "gen1", opts)
    check("ElevenLabs' own voice is usable", names.get("pre1", "").startswith("✓"), opts)
    check("a Voice Library voice needs a paid plan", "reikia mokamo plano" in names.get("lib1", "") and not names.get("lib1", "").startswith("✓"), opts)
    check("clones and professional voices need a paid plan", all("reikia mokamo plano" in names.get(k, "") for k in ("clo1", "pro1")), opts)
    note = pg.evaluate("() => { var n = [...document.querySelectorAll('p.hint')].find(x => /Rasta balsų/.test(x.textContent)); return n ? n.textContent : ''; }")
    check("the note counts the usable voices", "Rasta balsų: 5" in note and " 2 veikia" in note, note)
    check("no page errors", not errs, errs)
    b.close()

bad = [n for n, ok in results if not ok]
print("\n%d/%d" % (len(results) - len(bad), len(results)))
sys.exit(1 if bad else 0)
