"""Quality check, step 2: let a fast model answer each captured prompt, through Claude Code (the person's own
subscription, no API credits). usage: python eval_answers.py <prompts.json> <answers.json> [model]"""
import sys as _s; _s.stdout.reconfigure(encoding="utf-8")
import json, os, subprocess, sys, tempfile

PROMPTS, OUT = sys.argv[1], sys.argv[2]
MODEL = sys.argv[3] if len(sys.argv) > 3 else "haiku"
SYSTEM = ("Tu esi kalbos modelis balso asistento programoje. Tau pateikiami asistento nurodymai ir pokalbis. "
          "Parašyk TIK kitą asistento atsakymą, tiksliai taip, kaip jį parašytų asistentas pagal nurodymus (su <mintys> ir nuotaikos žyma, jei nurodymai to prašo). "
          "Įrankių neturi: jei nurodymai siūlo įrankį, tiesiog atsakyk be jo.")
env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")}
work = tempfile.mkdtemp()
items = json.load(open(PROMPTS, encoding="utf-8"))
res = []
for it in items:
    turns = it["turns"]
    convo = []
    for i, t in enumerate(turns):
        convo.append(("[Asistento nurodymai ir žmogaus žinutė]\n" if i == 0 else ("[Žmogus]\n" if t["role"] == "user" else "[Asistentas]\n")) + t["content"])
    prompt = "\n\n".join(convo) + "\n\n[Parašyk kitą asistento atsakymą]"
    p = subprocess.run(["claude", "-p", "--model", MODEL, "--max-turns", "1", "--strict-mcp-config", "--system-prompt", SYSTEM,
                        "--disallowedTools", "Bash,PowerShell,WebFetch,WebSearch,Read,Write,Edit,Glob,Grep,Task,TodoWrite,NotebookEdit"],
                       input=prompt, capture_output=True, text=True, encoding="utf-8", env=env, cwd=work, timeout=300, shell=(os.name == "nt"))
    ans = (p.stdout or "").strip()
    res.append({"key": it["key"], "question": it["question"], "answer": ans, "prompt_chars": len(turns[0]["content"]), "err": (p.stderr or "")[-300:] if not ans else ""})
    print(it["key"], len(ans), "chars", ("ERR " + res[-1]["err"][:120]) if not ans else "")
json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
