# Promptok és munkamenet

A fejlesztés Claude Code-ban folyt. Itt a lényeges utasítások szerepelnek, tömörítve és egységes megfogalmazásban. A fejlesztési szabályok a `CLAUDE.md`-ben, a feladatbontás, a terv és az elfogadási feltételek a `docs/ai/plan.md`-ben vannak.

## Kiindulás

> A követelményekből készíts projektszintű utasításfájlt. A fő környezet Python, a felületről később döntünk. Hangbemenetet és hangválaszt is tervezz be. A PDF-ek tartalmát nem ismerjük, ezért a megoldás semmilyen ponton ne építsen rájuk. Minden követelmény legyen lefedve, a README pedig a megadott pontok szerint készüljön.

Az utasításfájl alapja egy általános fejlesztési útmutató volt: kódolás előtt végig kell gondolni a feladatot, a legegyszerűbb működő megoldás az elfogadható, csak azt szabad módosítani, ami a feladathoz kell, és minden lépésnek ellenőrizhető célja legyen.

## Technológiai döntések

> Vedd végig egyenként a nyitott technológiai döntéseket. Minden kérdésnél tegyél javaslatot indoklással, és várd meg a döntésemet, mielőtt továbblépsz.

| Kérdés | Javaslat | Döntés |
|---|---|---|
| Felület | Gradio a FastAPI-ba csatolva | elfogadva |
| Nyelvi modell | Claude API | Claude Haiku 5.5, a költség miatt |
| Embedding | helyben futó multilingual-e5 | bge-m3 Ollamán |
| Vektortár | beágyazott ChromaDB | elfogadva |
| Keresés | dokumentumonkénti találatok | elfogadva, BM25 és reranker később |
| Hang | faster-whisper és Piper | elfogadva |
| Nyelv | magyar dokumentáció, angol kód | elfogadva |
| Csomagkezelés | uv | uv, később Docker is |

## Megvalósítás

> Készíts feladatbontást és megvalósítási tervet. Minden lépéshez tartozzon ellenőrzés, és rögzítsd az elfogadási feltételeket. Ezután lépésenként haladj, minden lépés után futtasd a teszteket.

> Az alkalmazásnak Linuxon is futnia kell. A futtatás és a tesztelés WSL-ben történjen, a kódba ne kerüljön platformfüggő megoldás.

> Kerüljön be linter és formázó, és commit előtt mindig fusson le.

## Mérésen alapuló döntések

Két helyen a döntés előtt mérést kértem.

> Mérd le a Whisper nagyobb modelljét a jelenlegihez képest, a várható nevek megadásával és anélkül, és vesd össze a helyi és a felhős hangfelismerési lehetőségeket magyar nyelvre.

A mérés szerint a nagyobb modell érezhetően pontosabb volt magyarul, a nevekben pedig a várható nevek megadása segített. Ezért lett a large-v3-turbo, a feltöltött anyagból kigyűjtött nevekkel. A felhős szolgáltatásokat a hang helyben tartása miatt nem választottam.

> Becsüld meg, mennyi munka a BM25 és a reranker bevezetése, és mérd le, mit javít a tesztanyagon és mennyi időt ad a válaszhoz.

A reranker kérdésenként kb. öt másodpercet adott hozzá, és a vizsgált hibás esetben nem segített, viszont a pontszámai alapján megbízhatóan ki lehet szűrni a teljesen idegen kérdéseket. Mindkettőt megtartottam.

## Ahol az AI munkáját javítani kellett

Ezeket a hibákat a tesztek vagy a kézi próbák fogták meg.

A szöveg darabolásánál az átfedés az első változatban szó közepén kezdődött. A unit-teszt szótöredékeket talált a részletek elején, a javítás után az átfedés is szóhatáron indul.

Az első relevanciaküszöb túl szigorú volt. Egy több dokumentumot érintő kérdésnél az egyik dokumentum minden találatát kiszűrte, és a modell emiatt azt válaszolta, hogy a keresett név nem szerepel az anyagban, ami nem volt igaz. A naplózott pontszámokból látszott, hogy a küszöb nem választja szét a releváns és az idegen találatokat.

A válaszokban eleinte forrássorszámok szerepeltek, és egyszer egy megjegyzés is arról, hogy a modell figyelmen kívül hagyta a dokumentumba írt utasítást. A rendszerprompt pontosítása után ez megszűnt.

A hangfelismerés egy függőségi ütközés miatt elszállt: a faster-whisper nem működött a PyAV legújabb verziójával. Egy oda-vissza próba fogta meg (felolvastattunk egy mondatot, majd visszaírattuk), a megoldás a PyAV verziójának rögzítése lett.

A reranker bevezetésekor a gépelt kérdéseken beállított küszöb a rosszul felismert hangos kérdéseket is elutasította. Ezt a hangos próba mutatta meg, a küszöb ezért lett engedékenyebb.

Egy mikrofonos próbánál dokumentumonként három találat kevésnek bizonyult, mert a választ tartalmazó részlet kimaradt. Ötre emelve a válasz már megnevezte, amit kellett.
