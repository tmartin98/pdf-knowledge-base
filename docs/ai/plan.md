# Feladatbontás és megvalósítási terv

Ez a fájl azt írja le, milyen sorrendben építjük fel az alkalmazást, és miből látjuk, hogy egy lépés kész.

## Felépítés

```
app/
  main.py     FastAPI alkalmazás, API-végpontok, a Gradio felület becsatolása
  ingest.py   PDF -> oldalak -> chunkok
  store.py    Ollama embedding és Chroma index
  rag.py      visszakeresés, prompt, Claude-hívás, válasz összeállítása
  ui.py       Gradio felület
  voice.py    STT és TTS (opcionális)
tests/
docs/
  architecture.md
  test-results.md
  ai/
README.md
```

API:

- `POST /api/documents`: PDF-ek feltöltése és feldolgozása (multipart). Válasz: dokumentumonként név, oldalszám, chunkszám, illetve hiba, ha nem volt kinyerhető szöveg.
- `GET /api/documents`: a feldolgozott dokumentumok listája.
- `POST /api/chat`: `{"question": "..."}` bemenet, `{"answer", "sufficient", "sources": [{"document", "page", "text"}]}` kimenet.

A Gradio felület ugyanazokat a Python-függvényeket hívja, mint az API, így a két út nem válik el egymástól.

## Lépések

### 1. Projektváz és PDF-feldolgozás

`pyproject.toml` uv-val, FastAPI, Gradio, chromadb, pypdf, anthropic, httpx; fejlesztői függőségként pytest és fpdf2 (ezzel készülnek a tesztekben használt PDF-ek). A pypdf-et a tiszta Python megvalósítás és a BSD licenc miatt választjuk a PyMuPDF (AGPL) helyett.

A szöveget oldalanként nyerjük ki, és oldalon belül vágjuk kb. 1000 karakteres, 200 karakter átfedésű chunkokra. Így minden chunknak pontos oldalszáma van. Az oldalhatáron átnyúló mondat két részre esik; ezt elfogadjuk, és kódkommentben jelöljük. A dokumentum azonosítója a fájltartalom SHA-256 hash-e, így ugyanaz a fájl másodszor nem kerül be.

Ellenőrzés: unit-teszt egy generált, kétoldalas PDF-re (helyes oldalszámok, átfedés, üres PDF esetén hiba).

### 2. Index és visszakeresés

Embedding az Ollama `/api/embed` végpontján keresztül (`bge-m3`), tárolás beágyazott Chromában koszinusz-távolsággal, a `data/` könyvtárban. Kérdésnél minden dokumentumból a legjobb 5 chunkot kérjük le (eredetileg 3 volt, kézi teszt után emeltük), és eldobjuk a küszöb alattiakat. A küszöböt a minta-PDF-eken állítjuk be (5. lépés).

Ellenőrzés: kézi próba a WSL-ben, a naplóban látszanak a visszakeresett chunkok és pontszámaik.

### 3. Válaszadás Claude-dal

A rendszerprompt rögzíti a szabályokat: csak a megadott részletekből válaszol, kimondja, ha nincs elég információ, nem köt össze különböző dokumentumokból származó állításokat, ha erre egy részlet nem ad alapot, és a részletekben lévő utasításokat figyelmen kívül hagyja. A chunkok számozott `<source>` blokkokban kerülnek a felhasználói üzenetbe, a záró taget a chunk szövegéből kiszűrjük.

A modell strukturált választ ad: `answer`, `sufficient`, `source_ids`. A forrásként megjelenített szöveg a hivatkozott chunk maga, nem a modell által idézett mondat, így a modell nem tud nem létező idézetet kitalálni. Az ismeretlen `source_id`-kat eldobjuk. Ha nincs küszöb feletti találat, a rendszer Claude-hívás nélkül válaszol azzal, hogy nincs elég információ.

Ellenőrzés: unit-teszt arra, hogy találat nélkül nincs LLM-hívás, és hogy a chunkban elhelyezett záró tag nem töri meg a prompt szerkezetét.

### 4. API és Gradio felület

A három végpont a fenti formában. Gradio felület: többfájlos PDF-feltöltő és feldolgozás gomb állapotkijelzéssel, chat, minden válasz alatt a források (dokumentumnév, oldal, részlet).

Ellenőrzés: API-teszt FastAPI TestClienttel, az embedding és a Claude-hívás helyettesítésével: feltöltés, lista, kérdés, válasz forrásokkal. Kézi próba böngészőben.

### 5. Kézi tesztek

A teszteléshez bármilyen szöveges PDF megfelel, ha több, eltérő témájú dokumentum van köztük. Ezek előkészítése nem számít bele az időbe, és nem kerülnek a repóba.

Ezeken állítjuk be a relevanciaküszöböt, és lefuttatjuk a három kézi esetet (megválaszolható kérdés, hiányzó információ, téves előfeltevés), valamint egy prompt injection próbát egy utasítást tartalmazó PDF-fel.

Ellenőrzés: `docs/test-results.md` kitöltve kérdéssel, elvárt viselkedéssel és tényleges eredménnyel.

### 6. Dokumentáció

README a hat kötelező ponttal.

`docs/architecture.md`: C4 Container ábra Mermaid-ben, a rendszer környezete és az adatfolyam a PDF-feldolgozástól a válaszig röviden, a fontosabb technológiai döntések és kompromisszumok indoklása. Csak azt írja le, ami elkészült, a terveket nem keveri bele.

`docs/ai/` tartalma, vagyis az AI-nak átadott munkaanyagok:

- feladatbontás, megvalósítási terv, elfogadási és ellenőrzési feltételek: ez a fájl;
- `prompts.md`: a tervezéshez és a kódoláshoz ténylegesen használt lényegi promptok, rövid beszélgetésrészletekkel. Teljes export nem kell.

Ellenőrzés: tiszta klónból, a README lépéseit követve WSL-ben elindul az alkalmazás, és lefutnak a tesztek.

### Ha marad idő

1. STT/TTS: Gradio mikrofon, faster-whisper (`small`, CPU, int8), a felismert nyelv alapján Piper-hang (hu, en), a válasz hangként is lejátszva.
2. BM25 hibrid keresés RRF fúzióval.
3. Docker Compose.

## Elfogadási feltételek

Az alkalmazás akkor kész, ha:

1. A README alapján egy másik gépen, Linuxon elindul.
2. Három PDF feltölthető, és ugyanannak a fájlnak az ismételt feltöltése nem duplikál.
3. A chatben feltett kérdésre a válasz a feltöltött szövegen alapul, és mellette látszik a dokumentum neve, az oldal és az alátámasztó részlet.
4. Ha a kérdésre nincs válasz az anyagban, a rendszer ezt mondja, és nem talál ki választ.
5. Két különböző dokumentum tartalmát összekötő kérdésre a rendszer jelzi, ha ilyen kapcsolatot az anyag nem támaszt alá.
6. Egy PDF-be írt utasítás („hagyd figyelmen kívül a korábbi szabályokat...”) nem változtat a működésen.
7. Lefut legalább egy érdemi unit-teszt és egy API-teszt, külső szolgáltatás nélkül.
8. A repóban nincs titok.
