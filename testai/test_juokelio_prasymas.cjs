// A request for a joke, and only a request: the fallback pattern JOKE_ASK in index.html (used when the router is late).
// usage: node test_juokelio_prasymas.cjs [index.html]
const fs = require("fs");
const html = fs.readFileSync(process.argv[2] || __dirname + "/../index.html", "utf8");
const m = /var JOKE_ASK = (\/.*\/i);/.exec(html);
if (!m) { console.log("FAIL JOKE_ASK not found"); process.exit(1); }
const JOKE_ASK = eval(m[1]);
const yes = ["Papasakok juokelį", "papasakok kokį nors juokelį", "Gal turi kokį anekdotą?", "Pajuokauk", "pajuokauk truputį", "Juokauk",
  "papasakok ką nors juokingo", "Pasakyk kažką nors juokingo", "prajuokink mane", "Dar vieną juokelį", "Žinai anekdotą apie blondinę?",
  "Sugalvok juokelį apie rangovus", "Pralinksmink", "Papasakok ką nors linksmo", "Mesk juokelį", "Juokelį!"];
const no = ["nejuokinga", "tavo pokštai prasti", "nejuokauk", "nejuokauk dabar", "juokauji?", "ar tu juokauji", "čia ne juokai",
  "buvo juokinga", "tavo juokeliai nuobodūs", "nieko juokingo", "nesijuok"];
let fails = 0;
yes.forEach((x) => { const ok = JOKE_ASK.test(x); if (!ok) fails++; console.log((ok ? "PASS " : "FAIL ") + "asks for a joke: " + x); });
no.forEach((x) => { const ok = !JOKE_ASK.test(x); if (!ok) fails++; console.log((ok ? "PASS " : "FAIL ") + "not a request: " + x); });
console.log(`\n${yes.length + no.length - fails}/${yes.length + no.length} passed`);
process.exit(fails ? 1 : 0);
