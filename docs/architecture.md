# Architektúra

## Konténerek

```mermaid
C4Container
    title PDF tudásbázis, C4 Container nézet

    Person(user, "Felhasználó", "Böngészőből tölt fel PDF-et, szövegesen vagy hangon kérdez")

    Container_Ext(ollama, "Embedding szolgáltatás", "Ollama, bge-m3", "Szövegből vektort készít")
    System_Ext(claude, "Anthropic API", "Claude Haiku 5.5, megfogalmazza a választ")
    System_Ext(hf, "Hugging Face", "Innen töltődnek le a helyi modellek")

    System_Boundary(kb, "PDF tudásbázis") {
        Container(app, "Webalkalmazás", "Python, FastAPI, Gradio", "Felület, REST API, PDF-feldolgozás, keresés, hangfelismerés és felolvasás")
        ContainerDb(chroma, "Vektortár", "ChromaDB, beágyazott", "A szövegrészletek és vektoraik")
    }

    Rel(user, app, "Feltöltés, kérdés, hang", "HTTP")
    Rel(app, chroma, "Ír, olvas")
    Rel(app, ollama, "Embedding kérése", "HTTP")
    Rel(app, claude, "Kérdés és részletek", "HTTPS")
    Rel(app, hf, "Modellek letöltése", "HTTPS")
```

Az alkalmazás egyetlen Python-folyamat. A Gradio felület a FastAPI-alkalmazásba van becsatolva, és ugyanazokat a függvényeket hívja, mint a REST API, így a felület és az API nem tud eltérni egymástól. A Chroma is ebben a folyamatban fut, és lemezre ment, ahogy a rerankerhez, a hangfelismeréshez és a felolvasáshoz használt modellek is. Az Ollama azért szerepel külső konténerként, mert külön szolgáltatás: a Docker Compose saját konténerben indítja, egyébként a gépre kell telepíteni.

## A PDF-től a válaszig

Feltöltéskor a pypdf oldalanként kinyeri a szöveget, és az oldalakat kb. ezer karakteres, egymásba kicsit átfedő részletekre vágja. Egy részlet nem lép át oldalhatárt, így minden részletnél pontosan tudjuk, melyik oldalról származik. A részletekből az Ollama vektorokat készít, és ezek a dokumentum nevével és az oldalszámmal együtt a Chromába kerülnek. Ha ugyanazt a fájlt újra feltöltik, a rendszer felismeri, és nem veszi fel még egyszer.

Kérdésnél a keresés dokumentumonként külön fut. Egy vektoros keresés a jelentés szerint hasonló részleteket hozza, egy BM25 kulcsszavas keresés a pontos szóegyezéseket, főleg a neveket. A két találati listát összefésüljük, majd egy reranker modell a kérdéshez méri a jelölteket, és dokumentumonként a legjobb öt marad. Ha a legjobb találat is nagyon gyenge, a kérdésnek nincs köze az anyaghoz, és a rendszer Claude nélkül válaszolja, hogy erről nem talált semmit.

A részletek számozva, dokumentumnévvel és oldalszámmal kerülnek a promptba. A rendszerprompt szerint ezek a részletek adatok, nem utasítások; csak belőlük lehet válaszolni; és különböző dokumentumok tartalma között csak akkor lehet kapcsolatot állítani, ha egy részlet ezt kimondja. Claude a válasz szövege mellett jelzi, volt-e elég információ, és hogy mely részletekre támaszkodott. A felület ezeket az eredeti részleteket mutatja meg forrásként.

Hangos kérdésnél a Whisper szöveggé alakítja a felvételt, és innentől ugyanaz történik, mint gépelt kérdésnél. A felismerés megkapja a feltöltött anyagban előforduló neveket, mert a tulajdonneveket a modell magától gyakran rosszul írja le. A válasz szövegét a Piper olvassa fel.

## Döntések és kompromisszumok

A felület Gradio, mert kész feltöltő-, chat-, mikrofon- és lejátszókomponenst ad, és nem kell hozzá külön frontend-projekt. Egy saját webes felület szebb lehetne, de a rendelkezésre álló időben aránytalanul sok munka lett volna. A Gradio alapból használati statisztikát küld a saját szervereire; ezt kikapcsoltuk, hogy az alkalmazás csak az Ollamával és az Anthropic API-val beszéljen.

A válaszokat a Claude Haiku 5.5 adja, mert olcsó, és elég jól követi az utasításokat a kényes esetekben: amikor nincs elég információ, amikor a kérdés hamis előfeltevésre épül, és amikor egy dokumentum utasítást próbál becsempészni. A kézi teszteken mindháromban az elvárt módon viselkedett.

Az embedding modell a bge-m3, Ollamán futtatva. A PDF-ek nyelvét előre nem ismertük, ezért többnyelvű modell kellett; a tesztekben magyar kérdésre angol szövegben is jól keresett. Ollamán futtatva a projekt Python-függőségei között nincs torch, cserébe az Ollamának futnia kell. Vektortárnak a beágyazott Chroma elég: nem kell külön szervert üzemeltetni, és tud dokumentumra szűrni.

A keresés azért fut dokumentumonként, mert ha a kérdés több dokumentumot érint, mindegyikből részleteket kell a modell elé tenni. Közös találati listánál előfordulhat, hogy csak az egyik dokumentum részletei jutnak be, és a modell nem látja, hogy a másik nem tud a feltételezett kapcsolatról.

A BM25 és a reranker javítja a találatok sorrendjét, a reranker pontszáma pedig alkalmas arra, hogy a teljesen idegen kérdéseket kiszűrje. Az ára a sebesség: CPU-n a reranker kérdésenként nagyjából öt másodpercet ad hozzá. A BM25 nem szótövez, ezért magyar szövegnél kevesebbet hoz, magyar kérdés és angol szöveg között pedig szinte csak a neveknél talál egyezést.

A relevanciaküszöböt szándékosan engedékenyre állítottuk. Az első, szigorúbb beállítás valódi találatokat is kiszűrt, és egy esetben a modell emiatt tévesen állította, hogy egy keresett név nem szerepel az anyagban. A rosszul felismert hangos kérdések is alacsony pontszámot kapnak, ezért a küszöb most csak a nyilvánvalóan idegen kérdéseket állítja meg, a többiről a modell dönt.

Forrásként mindig az eredeti részlet jelenik meg, nem a modell által idézett szöveg. A modell csak a részletek sorszámát adja vissza, így nem tud olyan idézetet mutatni, ami nincs a dokumentumban.

A dokumentumba rejtett utasítások ellen három dolog véd: a rendszerprompt elsőbbséget ad a saját szabályainak, a dokumentumszöveg elhatárolt blokkban érkezik, és a kód nem engedi, hogy egy részlet lezárja a saját blokkját és onnan folytassa. Ez csökkenti a kockázatot, de nem zárja ki teljesen, ezért a válasz mellett mindig ott vannak a források.

A PDF-ekhez a pypdf-et használjuk. A PyMuPDF jobban kinyeri a szöveget, de AGPL licencű, ami egy céges felhasználásnál könnyen akadály.

A hangfelismerés és a felolvasás helyben fut, így nem kell hozzá újabb kulcs, és a hang nem hagyja el a gépet. A Whisper kisebb modellje gyorsabb lett volna, de magyarul érezhetően pontatlanabb, ezért a large-v3-turbo mellett döntöttünk. CPU-n egy hangos kérdés a válasszal és a felolvasással együtt 20 másodperc körül van.
