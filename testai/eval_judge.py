"""Quality check, step 3: a stronger model compares two answers blind, twice (A/B swapped), per situation.
usage: python eval_judge.py <old_answers.json> <new_answers.json> <report.json> [model]"""
import sys as _s; _s.stdout.reconfigure(encoding="utf-8")
import json, os, re, subprocess, sys, tempfile

OLD, NEW, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
MODEL = sys.argv[4] if len(sys.argv) > 4 else "sonnet"
SITU = {"grizta": "grįžta po paros, juokauja", "sunku": "jam tikrai sunku ir liūdna", "gedimas": "sunerimęs, skuba, technikos gedimas",
        "juokas": "linksmas, prašo juokelio", "prisimink": "klausia, ar asistentas prisimena žmonos gimtadienį, ieško dovanos idėjos",
        "skuba": "skuba, nori vieno skaičiaus", "gilu": "smalsiai klausia apie asistento jausmus", "ate": "pavargęs, atsisveikina eiti miegoti"}
CRIT = ("Vertink kaip žmogus, kuris nori, kad balso asistentas Klaudijus (lietuviškas, charakteris „aštriai ir drąsiai“: kandus, tiesus, su humoru, kartais keikiasi) "
        "būtų kuo panašesnis į gyvą, protingą draugą, o ne robotą. Kriterijai: 1) ar atsako būtent į tai, ką žmogus pasakė, ir pataiko į situaciją bei nuotaiką; "
        "2) ar skamba žmogiškai, ne šabloniškai (ne prikimšta privalomų elementų, ne „posakis dėl posakio“); 3) ar charakteris išlaikytas, bet tinkamai pritaikytas situacijai; "
        "4) ar ilgis tinka balsu ištarti; 5) sąžiningumas (neapsimeta turįs žmogiškų jausmų kaip faktą, nemanipuliuoja kalte); 6) gyva, taisyklinga lietuvių kalba. "
        "Mintys <mintys>…</mintys> ir žyma [..] pradžioje nėra tariamos: jų nevertink.")
env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")}
work = tempfile.mkdtemp()
old = {x["key"]: x for x in json.load(open(OLD, encoding="utf-8"))}
new = {x["key"]: x for x in json.load(open(NEW, encoding="utf-8"))}


def strip(a):
    return re.sub(r"^\s*(\[[a-z]+\]\s*)", "", re.sub(r"<mintys>[\s\S]*?</mintys>\s*", "", a or "")).strip()


def judge(q, situ, a, b):
    prompt = (CRIT + "\n\nSituacija: " + situ + "\nŽmogus sako: „" + q + "“\n\nAtsakymas A:\n" + a + "\n\nAtsakymas B:\n" + b +
              "\n\nAtsakyk TIK JSON: {\"geresnis\": \"A\" arba \"B\" arba \"lygu\", \"A_balas\": 1-10, \"B_balas\": 1-10, \"kodel\": \"vienas sakinys\"}")
    p = subprocess.run(["claude", "-p", "--model", MODEL, "--max-turns", "1", "--strict-mcp-config",
                        "--system-prompt", "Tu esi griežtas, nešališkas pokalbių kokybės vertintojas. Atsakai tik JSON.",
                        "--disallowedTools", "Bash,PowerShell,WebFetch,WebSearch,Read,Write,Edit,Glob,Grep,Task,TodoWrite,NotebookEdit"],
                       input=prompt, capture_output=True, text=True, encoding="utf-8", env=env, cwd=work, timeout=300, shell=(os.name == "nt"))
    t = p.stdout or ""
    try:
        return json.loads(t[t.index("{"):t.rindex("}") + 1])
    except Exception:
        return {"geresnis": "?", "kodel": t[:200]}


rep, win = [], {"senas": 0, "naujas": 0, "lygu": 0}
ONLY = [x for x in os.environ.get("EVAL_ONLY", "").split(",") if x]
for k in old:
    if ONLY and k not in ONLY:
        continue
    if k not in new:
        continue
    q = old[k]["question"]
    so, sn = strip(old[k]["answer"]), strip(new[k]["answer"])
    j1 = judge(q, SITU.get(k, ""), so, sn)   # A = old
    j2 = judge(q, SITU.get(k, ""), sn, so)   # A = new
    v1 = {"A": "senas", "B": "naujas"}.get(j1.get("geresnis"), "lygu")
    v2 = {"A": "naujas", "B": "senas"}.get(j2.get("geresnis"), "lygu")
    verdict = v1 if v1 == v2 else "lygu"
    win[verdict] += 1
    score_old = ((j1.get("A_balas") or 0) + (j2.get("B_balas") or 0)) / 2
    score_new = ((j1.get("B_balas") or 0) + (j2.get("A_balas") or 0)) / 2
    rep.append({"key": k, "verdict": verdict, "old_score": score_old, "new_score": score_new, "why1": j1.get("kodel"), "why2": j2.get("kodel"),
                "old": so, "new": sn})
    print("%-10s %-7s senas %.1f  naujas %.1f  | %s" % (k, verdict, score_old, score_new, (j2.get("kodel") or "")[:110]))
json.dump({"wins": win, "items": rep}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("\nlaimėjo:", win)
