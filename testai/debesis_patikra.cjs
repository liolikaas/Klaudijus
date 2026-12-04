const { configstore } = require("C:/Users/dirba/AppData/Roaming/npm/node_modules/firebase-tools/lib/configstore");
const auth = require("C:/Users/dirba/AppData/Roaming/npm/node_modules/firebase-tools/lib/auth");
(async () => {
  const tokens = configstore.get("tokens");
  const t = await auth.getAccessToken(tokens.refresh_token, []);
  const uid = process.argv[2];
  for (const d of ["memory", "settings"]) {
    const r = await fetch("https://firestore.googleapis.com/v1/projects/klaudijus-20bdd/databases/(default)/documents/data/users/" + uid + "/" + d,
      { headers: { Authorization: "Bearer " + t.access_token } });
    const j = await r.json();
    if (!r.ok) { console.log(d, "KLAIDA", r.status, j.error && j.error.message); continue; }
    const f = j.fields || {}, len = k => (f[k] && f[k].arrayValue && f[k].arrayValue.values || []).length;
    const str = k => (f[k] && f[k].stringValue || "").length;
    if (d === "memory") console.log("memory: uzrasu", len("notes"), "| pokalbio zinuciu", len("history"), "| santrauka", str("summary"), "simb. | savivoka", str("self"), "| jis", str("them"), "| lazybu", len("bets"), "| tikslu", len("goals"), "| klausimu", len("curious"), "| irasyta", j.updateTime);
    else console.log("settings: lauku", Object.keys(f).length, "| vardas nustatytas", !!(f.user && f.user.stringValue), "| irasyta", j.updateTime);
  }
})().catch(e => console.log("ERR", e.message));
