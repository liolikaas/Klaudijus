"""Every cloud document the app reads or writes must be allowed by firestore.rules.
The fake clouds in the other tests accept any path, so a new memory part that the rules do not list passes them
all and then breaks saving in the real cloud (the parts are written one after another; a refused one stops the
chain before the pockets and the core). This test reads both files and compares.
usage: python test_taisykles.py [index.html] [firestore.rules]"""
import os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(HERE, "..", "index.html")
RULES = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "..", "firebase", "firestore.rules")
html = open(SRC, encoding="utf-8").read()
rules = open(RULES, encoding="utf-8").read()
fails = 0


def check(name, ok, info=""):
    global fails
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  <<" + str(info)[:300] + ">>"))
    if not ok:
        fails += 1


m = re.search(r"var PART_FIELDS = \{(.*?)\};", html)
parts = re.findall(r"(mem_[a-z_]+)\s*:", m.group(1)) if m else []
pm = re.search(r"var POCKETS = \{(.*?)\n  \};", html, re.S)
pockets = re.findall(r"^\s*([a-z]+)\s*:", pm.group(1), re.M) if pm else []
check("found the memory parts in index.html", len(parts) >= 4, parts)
check("found the pockets in index.html", len(pockets) >= 6, pockets)

lm = re.search(r"doc in \[([^\]]*)\]", rules)
listed = re.findall(r"'([^']+)'", lm.group(1)) if lm else []
pats = re.findall(r"doc\.matches\('([^']+)'\)", rules)
check("found the allowed documents in the rules", "memory" in listed and pats, (listed, pats))


def allowed(doc):
    # Firestore's matches() must match the whole string
    return doc in listed or any(re.fullmatch(p, doc) for p in pats)


docs = ["settings", "memory"] + parts + ["mem_p_" + k for k in pockets] + ["backup_%d" % n for n in range(7)]
for d in docs:
    check("rules allow " + d, allowed(d))
check("rules refuse anything else", not allowed("mem_evil") and not allowed("backup_7") and not allowed("users"))

print("\n%d/%d passed" % (len(docs) + 4 - fails, len(docs) + 4))
sys.exit(1 if fails else 0)
