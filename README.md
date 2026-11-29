# PDF tudásbázis

Helyben futó alkalmazás, amelybe PDF-eket lehet feltölteni, majd a tartalmukról szövegesen vagy hangon kérdezni. A válasz csak a feltöltött szövegre épül, és mellette látszik, melyik dokumentum melyik oldalának melyik részlete támasztja alá. Ha az anyagban nincs válasz a kérdésre, vagy a kérdés olyan kapcsolatot feltételez a dokumentumok között, amiről a szöveg nem szól, a rendszer ezt megmondja.

A felépítésről és a döntésekről a `docs/architecture.md`, a tesztekről a `docs/test-results.md` szól. A fejlesztéshez használt utasítások és a terv a `CLAUDE.md`-ben és a `docs/ai/` mappában vannak.

## Indítás

Az alkalmazás Anthropic API-kulcsot használ. Másold le a mintát, és írd bele a kulcsot:

```bash
cp .env.example .env
```

A legegyszerűbb a Docker Compose, ehhez a gépen csak Docker kell:

```bash
docker compose up -d --build
```

Az alkalmazás ezután a http://localhost:8000 címen érhető el. Az első indítás pár percig tart, mert az Ollama letölti az embedding modellt. Ha van NVIDIA GPU, a `compose.yaml`-ban kikommentezett résszel az Ollama azt is használhatja.

Docker nélkül Python 3.12, [uv](https://docs.astral.sh/uv/) és [Ollama](https://ollama.com/) kell (Windowson WSL alatt):

```bash
ollama pull bge-m3
uv sync
uv run uvicorn app.main:create_app --factory --port 8000
```

Ha az Ollama nem a gépen fut, az `OLLAMA_URL` változóval adható meg a `.env`-ben.

A tesztek és a lint így futtathatók, külső szolgáltatás és kulcs nélkül:

```bash
uv run pytest
uv run ruff check
```

A reranker, a hangfelismerés és a felolvasás modelljei az első használatkor töltődnek le, ezért az első kérdés, és főleg az első hangos kérdés lassabb.

A felület mellett REST API is van: a `POST /api/documents` fogadja a PDF-eket, a `GET /api/documents` listázza a feldolgozottakat, a `POST /api/chat` pedig egy `{"question": "..."}` kérdésre adja vissza a választ a forrásokkal.

## Modellek, szolgáltatások, eszközök

| Feladat | Modell vagy eszköz | Hol fut |
|---|---|---|
| Válasz megfogalmazása | Claude Haiku 5.5 | Anthropic API |
| Embedding | bge-m3 | Ollama, helyben |
| Találatok újrarangsorolása | bge-reranker-v2-m3 (fastembed) | helyben |
| Kulcsszavas keresés | BM25 | helyben |
| Vektortár | ChromaDB | helyben |
| Hangfelismerés | Whisper large-v3-turbo (faster-whisper) | helyben |
| Felolvasás | Piper, magyar és angol hang | helyben |
| Felület és API | Gradio, FastAPI | helyben |

A fejlesztés Claude Code-dal (Claude Opus 5.5) készült. A tervet, a kódot és a teszteket az AI írta, a döntéseket és az ellenőrzést én végeztem; hogy ez hogyan zajlott, a `docs/ai/prompts.md`-ben látszik.

## Ismert korlátok

Csak szöveges PDF-eket kezel, szkennelt dokumentumhoz OCR kellene.

A keresés nem talál meg minden fontos részletet. A tesztanyagban arra a kérdésre, hogy ki kérte fel Sherlock Holmest, a válasz hiányos lett, mert a döntő részlet be sem került a jelöltek közé. A rendszer ilyenkor nem talál ki semmit, de a válasz kevesebbet mond, mint amit az anyag alapján lehetne.

Processzoron futtatva lassú. Egy gépelt kérdésre 6-9 másodperc alatt jön válasz, ennek nagyobb részét a reranker viszi el, egy hangos kérdésre pedig 20 másodperc körül.

A relevanciaküszöböt és a keresés beállításait három mintakönyvön hangoltuk. Más jellegű anyagnál érdemes újra megnézni őket.

A felolvasás csak magyar és angol hangot ismer. A külföldi nevek felismerése magyar kiejtéssel bizonytalan.

Hogy a modell jól kezeli-e a hiányzó információt, a hamis előfeltevést és a dokumentumba rejtett utasítást, azt kézi próbák mutatják, nem ismételhető mérés. A dokumentumba rejtett utasítások ellen több védelem is van, de teljes biztonságot egyik sem ad.

Ez egyfelhasználós prototípus, nincs bejelentkezés, és a felületről nem lehet dokumentumot törölni. Az index a `data/` könyvtár törlésével üríthető.

## Következő lépések

Elsőként egy ismételhető értékelő készletet építenék valódi modellel, mert most minden prompt- vagy beállításmódosítás hatását kézzel kell ellenőrizni. Utána a keresést javítanám: több jelöltet adnék a rerankernek GPU-n, és a BM25 magyar szövegnél szótövezést kapna. GPU-n a reranker és a hangfelismerés is a mostani idő töredéke alatt futna.

## Ráfordított idő

Nagyjából 4 óra. Ebből háromnegyed óra a tervezés és a technológiai döntések, egy óra az alapfunkciók a kézi tesztekkel, háromnegyed óra a hang a modellek összemérésével, háromnegyed óra a Docker, a BM25 és a reranker, a maradék háromnegyed óra pedig a dokumentáció és az átnézés.

Minden kötelező funkció elkészült, és az opcionális hangos kérdés és válasz is. A hatórás keretből megmaradt időt az értékelő készletre és a keresés javítására fordítanám, mert ezek tennék a válaszokat leginkább megbízhatóvá.

## Hangbemenet és hangválasz

Ez elkészült. A felületen a kérdés alatt van egy mikrofon és egy lejátszó. A felvételből a Whisper szöveget készít, és ez ugyanúgy megy végig a rendszeren, mint egy gépelt kérdés. A válasz szövegét a Piper felolvassa azon a nyelven, amelyen a kérdés elhangzott; a források csak a chatben jelennek meg. A hang a keresésre és a válaszadásra épülő külön réteg, ezért bármelyik része cserélhető.

Ha a nevek pontos felismerése fontosabb, mint hogy a hang a gépen maradjon, érdemes felhős szolgáltatásra váltani, amelynek meg lehet adni a várható neveket (ilyen például a Deepgram, magyarul is). Folyamatos beszélgetéshez pedig az kellene, hogy a felismerés és a felolvasás menet közben induljon, ne a teljes kérdés és válasz után.

## Vállalati bevezetés

A legfontosabb az adatvédelem. Jelenleg a kérdés és a hozzá talált részletek az Anthropic API-hoz kerülnek, ehhez adatfeldolgozási szerződés és megfelelő adatmegőrzési beállítás kell.

Ha az adatbiztonság az első szempont, a válaszadás is mehet helyben futó nyílt modellel. A rendszer többi része, vagyis az embedding, a keresés, a reranker és a hangfeldolgozás már most is a gépen fut, így a nyelvi modell az egyetlen pont, ahol adat elhagyja a céges környezetet. Mivel az Ollama már része a rendszernek, egy helyi modell bekötése a válaszadó függvény cseréjét jelenti, a többi rész változatlan maradhat. Az ára a GPU-s hardver, és az, hogy egy kisebb nyílt modell a kényes esetekben (hiányzó információ, hamis előfeltevés, rejtett utasítás) kevésbé megbízható lehet, ezért a váltás előtt az értékelő készlettel le kell mérni.

Kell bejelentkezés, lehetőleg a céges SSO-val, és dokumentumszintű jogosultság, hogy mindenki csak azokban a dokumentumokban keressen, amelyekhez hozzáfér.

Üzemeltetési oldalon a feldolgozást érdemes háttérfolyamatba tenni, a vektortárat egy kezelt adatbázisba (például PostgreSQL pgvectorral), a modelleket GPU-s gépre. Kell naplózás és monitorozás, a kulcsok pedig titkosított tárolóba kerülnek.

A minőség fenntartásához az értékelő készlet és visszajelzés kell a felhasználóktól, hogy egy modell- vagy promptcsere ne rontson észrevétlenül. A céges dokumentumok miatt valószínűleg OCR és táblázatkezelés is kell majd.

Végül jogi oldalról át kell nézni a függőségek és a modellek licencét, és a modelleket érdemes belső forrásból letölteni a nyilvános Hugging Face helyett.
