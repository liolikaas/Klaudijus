/* Unit tests for the pure pocket code: Lithuanian stems, keys, matching, ranking. node test_kisenes_unit.cjs */
const fs = require("fs");
const K = require("./kisenes_core.js");
let pass = 0, fail = 0;
function check(name, ok, info) { if (ok) pass++; else fail++; console.log((ok ? "PASS " : "FAIL ") + name + (ok ? "" : "  <<" + JSON.stringify(info) + ">>")); }

// one stem for every case form of a word
const forms = {
  "Milda/Mildos/Mildai/Mildą/Mildoje": ["Milda", "Mildos", "Mildai", "Mildą", "Mildoje"],
  "inverteris/io/iui/į/iai": ["inverteris", "inverterio", "inverteriui", "inverterį", "inverteriai"],
  "rangovai/ų/ams": ["rangovai", "rangovų", "rangovams", "rangovas"],
  "namas/namo/namuose": ["namas", "namo", "namuose", "namui"],
  "Rasa/Rasos/Rasai": ["Rasa", "Rasos", "Rasai", "Rasą"],
  "šiltinimas/šiltinimo": ["šiltinimas", "šiltinimo", "šiltinimui"],
  "Kaunas/Kaune/Kauno": ["Kaunas", "Kauno", "Kaunui", "Kauną"],
};
for (const [label, ws] of Object.entries(forms)) {
  const stems = new Set(ws.map(K.ltStem));
  check("one stem: " + label, stems.size === 1, [...stems]);
}
// Kaune (locative -e) may differ, but must still match by prefix
check("Kaune matches Kaunas", K.keyHits(K.ltKeys("Kaune"), K.ltKeys("Gyvena Kaunas")) === 1, [K.ltKeys("Kaune"), K.ltKeys("Gyvena Kaunas")]);

// keys skip filler words and keep names
const k1 = K.ltKeys("[žmogus] Rasa — žmona, kuri labai mėgsta džiazą ir dirba mokykloje");
check("keys keep content words and names", k1.includes("ras") || k1.includes("rasa"), k1);
check("keys drop filler words", !k1.includes("labai") && !k1.includes("kuri"), k1);
check("tag is not a key", !k1.includes("žmog"), k1);

// matching a spoken question to the right note
const notes = [
  "[žmogus] Rasa — žmona, mėgsta džiazą",
  "[projektas] Kuria MeistrųTurgus.lt platformą rangovams",
  "Turi 8 kW saulės elektrinę su Growatt inverteriu",
  "[neužbaigta] lapkričio 18 d. turi skambinti dėl inverterio garantijos",
  "[aš] Man patinka juodosios skylės",
  "[jausmas] lapkričio 27 d. išsekęs dėl rangovų",
];
const talk = K.ltKeys("Klausyk, inverteris vėl rodo klaidą, ką daryti?");
const ranked = K.rankNotes(notes, talk, {}, Date.now());
check("inverter question ranks inverter notes first", ranked[0].n.includes("inverter") && ranked[1].n.includes("inverter"), ranked.slice(0, 3).map(r => r.n));
check("unrelated note gets no hits", ranked.find(r => r.n.includes("džiaz")).hits === 0);
const talk2 = K.ltKeys("Ką dovanoti Rasai gimtadienio proga?");
check("Rasai finds Rasa", K.rankNotes(notes, talk2, {}, Date.now())[0].n.includes("Rasa"));
const talk3 = K.ltKeys("ar rangovams patiks nauja platforma");
const r3 = K.rankNotes(notes, talk3, {}, Date.now());
check("rangovams + platforma finds the project", r3[0].n.includes("MeistrųTurgus"), r3.slice(0, 2).map(r => r.n));

// pockets from tags
check("pockets by tag", K.pocketOf(notes[0]) === "zmones" && K.pocketOf(notes[1]) === "jis" && K.pocketOf(notes[2]) === "jis" &&
  K.pocketOf(notes[3]) === "reikalai" && K.pocketOf(notes[4]) === "savastis" && K.pocketOf(notes[5]) === "jausmai" && K.pocketOf("[pamoka] x") === "pamokos");

// the copy inside index.html is the same code
const html = fs.readFileSync(process.argv[2] || __dirname + "/../index.html", "utf8");
const core = fs.readFileSync(__dirname + "/kisenes_core.js", "utf8");
const pick = s => { const a = s.indexOf("/* KISENES-CORE-BEGIN */"), b = s.indexOf("/* KISENES-CORE-END */"); return a < 0 || b < 0 ? null : s.slice(a, b).replace(/\r/g, "").replace(/^[ \t]+/gm, ""); };
check("index.html carries the same pocket core", pick(html) !== null && pick(html) === pick(core), pick(html) === null ? "missing in index.html" : "differs");

console.log("\n" + pass + "/" + (pass + fail) + " passed");
