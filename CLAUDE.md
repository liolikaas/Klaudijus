# Klaudijus — ką žinoti prieš keičiant

Vieno failo balso asistentas (`index.html`). Kodo komentarai ir commit'ai — angliškai, vartotojui matomi tekstai — lietuviškai.

## Kur jis gyvas

- **Gyva versija: https://klaudijus-20bdd.web.app** (Firebase hosting, projektas `klaudijus-20bdd`). Atmintis — Firestore, `data/users/<uid>/…`.
- `https://liolikaas.github.io/Klaudijus/` — **tik nukreipimas** į web.app (`gh-pages` šaka). **Niekada nedaryk `push main:gh-pages`** — grąžintų seną dvigubą svetainę.
- Push į `main` gyvai svetainei įtakos neturi; gyva tampa tik po Firebase deploy.
- Push ir deploy — **tik savininkui aiškiai pasakius**.

## Deploy tvarka (iš `firebase/` aplanko)

```bash
cp index.html firebase/public/index.html
cd firebase && firebase deploy --only firestore:rules,hosting --project klaudijus-20bdd
```

**Taisyklės (`firestore.rules`) eina PRIEŠ hosting arba kartu.** Jei naujas kodas rašo dokumentą, kurio taisyklės neleidžia, įrašymo grandinė nutrūksta ties juo ir kišenės bei pagrindinis dokumentas nebeišsaugomi debesyje (taip nutiko su `mem_links`).

## Atminties dalys — keičiant, keisk visur

- Naujas laukas atmintyje → `mem` numatytosios reikšmės, `takeMem` (įkėlimas), jei didelis — `PART_FIELDS` ir `fitPart` karpymo sąrašas.
- Nauja dalis `PART_FIELDS` → `firebase/firestore.rules` **ir** `testai/atmintis.py` (`PARTS`). `testai/test_taisykles.py` tai tikrina.
- Ribos (`NOTES_MAX`, `PAST_MAX`, …): keičiant — grep'ink **visus** skaičius, ne tik konstantą (`takeMem` turi savo `.slice(-N)`; taip kartą buvo tyliai kerpama atmintis).
- `KISENES-CORE` blokas `index.html` = `testai/kisenes_core.js` (unit testas tikrina sutapimą). `joinMem` = `testai/atmintis.py::joined`.

## Testai

```bash
cd testai
python test_taisykles.py          # statinis: taisyklės leidžia visus dokumentus
node test_kisenes_unit.cjs        # kišenių branduolys
node test_juokelio_prasymas.cjs   # juokelio prašymo atpažinimas
python test_miegas.py             # miegas, įpročiai, sąsajos, du įrenginiai
python test_mokymasis.py          # ir t. t.: test_vieta, test_router, test_juokai, test_trumpai,
                                  # test_kisenes, test_savitaisa, test_cloud, test_claudeai, test_klaudijus (lėtas, ~10 min)
```

- Playwright + Chrome; netikras `window.claude` ir netikras debesis. **Netikras debesis priima bet kokį kelią** — todėl taisyklių testas atskiras.
- Leisk **po vieną** (kompiuteris 8 GB; lygiagrečiai — nulūžta). Windows'e: `PYTHONIOENCODING=utf-8`, kitaip FAIL eilutė su lietuviška raide nuverčia testą.
- Kiekvienas naujas taisymas — su testu, kuris **krenta be taisymo** (patikrink su sena versija: `python test_x.py <senas index.html>`).
- `eval_prompts.py` → `eval_answers.py` → `eval_judge.py` — atsakymų kokybės matavimas (be API kreditų, per `claude -p`). Elgesio pakeitimus (promptai, mokymasis) matuok prieš/po, ne „atrodo geriau".

## Principai, kurių nelaužyti

- Svečias niekada nemato šeimininko privačių dalykų (epizodų, jausmų, savasties apie jį).
- Atmintis — vidinis reikalas: jis niekada nemini kišenių, užrašų, įrankių.
- Mokymasis: pamoka tik iš **dviejų atskirų** atvejų; įprotis tik po 5 skirtingų dienų ir grįžta į pamokas, kai pažeidžiamas; faktą „nebeaktualu" jis pasako garsiai.
- Niekas netrinama tyliai: kas pašalinama — į `past`/`fold`/žurnalą.
