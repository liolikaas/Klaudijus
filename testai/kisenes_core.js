/* Klaudijus pockets: the pure part (stems, keys, matching, scoring). The same code is pasted into index.html;
   this file exists so it can be tested in node on its own. Keep the two identical (test_kisenes_unit checks). */
/* KISENES-CORE-BEGIN */
var LT_ENDINGS = ["iuose", "uose", "ėmis", "omis", "imis", "iais", "iams", "iaus", "ėse", "ėje", "oje", "yje", "ose", "ams", "ais", "ius", "ies", "iai", "ias", "iui", "ių", "ią", "io",
  "as", "is", "ys", "us", "ai", "ei", "ui", "os", "ės", "ų", "ą", "ę", "į", "ė", "a", "e", "i", "o", "u", "y"];
var LT_STOP = ("kaip kad tai yra buvo bus mano tavo savo jis ji jie jos jo jų aš tu mes jūs bet arba dėl apie kur kas ką kodėl labai dabar šiandien vakar rytoj " +
  "nori noriu norėjau gali galiu galėtum reikia man tau mums ar ir su be per prie nuo iki po už kai kuris kuri šis ši tas ta dar jau tik net gal nu ok gerai ačiū " +
  "labas sveikas sveiki čia ten taip ne nėra būti turi turiu daryti darau padaryk sakyk pasakyk žinai manau galvoji dabartinis viskas nieko kažką kažkas visai " +
  "kokia koks kiek kada vis tada todėl nes jeigu jei tegul vėl irgi taip pat kitas kita kiti visi visa labiau mažiau daug mažai ka kas kaip").split(/\s+/);
var LT_STOP_SET = {};
LT_STOP.forEach(function (w) { LT_STOP_SET[w] = true; });
/* one word to its stem: lower case, the longest Lithuanian ending removed while at least 3 letters stay */
function ltStem(w) {
  w = String(w || "").toLowerCase().replace(/[^a-ząčęėįšųūž0-9]/g, "");
  if (w.length < 3) return "";
  for (var i = 0; i < LT_ENDINGS.length; i++) {
    var e = LT_ENDINGS[i];
    if (w.length - e.length >= 3 && w.slice(-e.length) === e) return w.slice(0, -e.length);
  }
  return w;
}
/* the stems worth matching on in a piece of text: content words of 4+ letters, and names (capitalised words of 3+) */
function ltKeys(text, max) {
  var out = [], seen = {};
  String(text || "").replace(/^\[[^\]]+\]\s*/, "").split(/[^A-Za-zĄČĘĖĮŠŲŪŽąčęėįšųūž0-9]+/).forEach(function (w) {
    if (!w) return;
    var low = w.toLowerCase();
    if (LT_STOP_SET[low]) return;
    var name = /^[A-ZĄČĘĖĮŠŲŪŽ]/.test(w) && w.length >= 3;
    if (low.length < 4 && !name) return;
    if (/^\d+$/.test(low)) return;
    var st = ltStem(low);
    if (st && !seen[st]) { seen[st] = true; out.push(st); }
  });
  return out.slice(0, max || 12);
}
/* how many stems two key lists share; a stem also matches when one is the start of the other and both have 4+ letters */
function keyHits(a, b) {
  var hits = 0;
  for (var i = 0; i < a.length; i++) {
    for (var j = 0; j < b.length; j++) {
      var x = a[i], y = b[j];
      if (x === y || (x.length >= 4 && y.length >= 4 && (x.indexOf(y) === 0 || y.indexOf(x) === 0))) { hits++; break; }
    }
  }
  return hits;
}
/* which pocket a note lives in, from its tag */
var POCKETS = {
  jis: { name: "kas jis", tags: ["", "[pomėgis]", "[projektas]"] },
  zmones: { name: "žmonės", tags: ["[žmogus]"] },
  reikalai: { name: "reikalai", tags: ["[neužbaigta]"] },
  savastis: { name: "tavo savastis", tags: ["[aš]"] },
  jausmai: { name: "jo jausmai", tags: ["[jausmas]"] },
  pamokos: { name: "kaip su juo kalbėti", tags: ["[pamoka]"] }
};
function pocketOf(note) {
  var m = /^(\[[^\]]+\])/.exec(String(note || "")), tag = m ? m[1] : "";
  for (var k in POCKETS) if (POCKETS[k].tags.indexOf(tag) !== -1) return k;
  return "jis";
}
/* rank notes against what is being talked about: shared stems first, then importance, then freshness */
function rankNotes(notes, talkKeys, meta, now) {
  meta = meta || {};
  return notes.map(function (n) {
    var keys = (meta.keys && meta.keys[n]) || ltKeys(n);
    var hits = keyHits(talkKeys, keys);
    var t = (meta.t && meta.t[n]) || 0, ageDays = t ? (now - t) / 864e5 : 365;
    var imp = (meta.imp && meta.imp[n]) || 2;
    return { n: n, hits: hits, score: hits * 10 + imp + Math.max(0, 3 - ageDays / 30) };
  }).sort(function (a, b) { return b.score - a.score; });
}
/* KISENES-CORE-END */
if (typeof module !== "undefined") module.exports = { ltStem: ltStem, ltKeys: ltKeys, keyHits: keyHits, pocketOf: pocketOf, rankNotes: rankNotes, POCKETS: POCKETS };
