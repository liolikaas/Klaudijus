"""The memory as the app stores it: a core document plus parts (talk, episodes, archive, one per pocket).
joined() mirrors joinMem() in index.html, so tests can read the whole memory from a fake store."""
POCKETS = ["jis", "zmones", "reikalai", "savastis", "jausmai", "pamokos"]
PARTS = {"mem_talk": ["history"], "mem_epi": ["episodes"], "mem_arch": ["past", "fold", "journal", "told", "signals", "cand", "sleepQ"], "mem_links": ["links", "use"]}
MAPS = ["noteT", "noteD", "noteAsk"]
PART_IDS = list(PARTS) + ["mem_p_" + k for k in POCKETS]


def joined(store, mp, get=None):
    get = get or (lambda d, k: dict.get(d, k))
    base = mp[: -len("memory")]
    core = get(store, mp)
    parts = {i: get(store, base + i) for i in PART_IDS}
    if core is None and not any(parts.values()):
        return None
    out = dict(core or {})
    cat = (core or {}).get("_at", 0)
    for i, fs in PARTS.items():
        p = parts[i]
        if not p:
            continue
        inline = core and any(f in core for f in fs)
        if inline and cat > p.get("_at", 0):
            continue
        for f in fs:
            if f in p:
                out[f] = p[f]
    pk = [parts["mem_p_" + k] for k in POCKETS if parts["mem_p_" + k]]
    if pk:
        pat = max(p.get("_at", 0) for p in pk)
        if not (core and isinstance(core.get("notes"), list) and cat > pat):
            allv = []
            for p in pk:
                idx = p.get("idx") or []
                for j, n in enumerate(p.get("notes") or []):
                    allv.append((idx[j] if j < len(idx) else 1e9, n))
            allv.sort(key=lambda x: x[0])
            out["notes"] = [n for _, n in allv]
            for m in MAPS:
                o = {}
                for p in pk:
                    o.update(p.get(m) or {})
                out[m] = o
    out.pop("_split", None)
    return out


def is_mem_path(path, mp):
    base = mp[: -len("memory")]
    return path == mp or any(path == base + i for i in PART_IDS)


class Cloud(dict):
    """A fake cloud store: reading the memory path gives the joined memory; a test that sets the memory
    path directly (an old-format, all-in-one document) also clears the parts, as if only that document existed.
    The fake server itself must use raw_get / raw_set."""

    def __init__(self, mps):
        super().__init__()
        self.mps = set(mps)

    def raw_get(self, k):
        return dict.get(self, k)

    def raw_set(self, k, v):
        dict.__setitem__(self, k, v)

    def __getitem__(self, k):
        if k in self.mps:
            v = joined(self, k)
            if v is None:
                raise KeyError(k)
            return v
        return dict.__getitem__(self, k)

    def get(self, k, d=None):
        try:
            return self[k]
        except KeyError:
            return d

    def __setitem__(self, k, v):
        if k in self.mps:
            base = k[: -len("memory")]
            for i in PART_IDS:
                dict.pop(self, base + i, None)
        dict.__setitem__(self, k, v)


def view(store, *mps):
    """A plain copy of a fake store in which each memory path reads as the joined memory."""
    d = dict(store)
    for mp in mps:
        j = joined(store, mp)
        if j is not None:
            d[mp] = j
    return d
