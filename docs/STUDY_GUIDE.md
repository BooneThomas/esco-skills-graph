# Studiegids — ESCO Skills Graph (interview TechWolf, vrijdag 27 november 2026)

> Alles hieronder komt uit de repo: code, ADR-001 t/m ADR-015, `docs/BUILD_LOG.md`, `docs/BENCHMARK.md`.
> Waar iets **niet** uit de repo te halen is, staat **[NIET IN DE REPO]**. Bereid dat zelf voor of zeg het eerlijk.
> Stand: alle fases (0–12) klaar, CI groen. Backend fases 1–7; frontend met drie tabs: Graph Explorer (Phase 8), Skill Gap & Learning Path (Phase 9) en Benchmark Results (Phase 10). Phase 11 (afwerking): één commando om alles te starten (`python scripts/demo_setup.py`), een test vanaf nul geslaagd, screenshots in `docs/screenshots/`. Phase 12: deze gids nagekeken tegen de repo en aangevuld (§9 Cypher, §10 Docker en CI, §11 spiekbriefje).

---

## 1. Pitches

### 30 seconden
Ik heb de Europese ESCO-dataset, met 3.039 beroepen en 13.939 skills, in een graph database (Neo4j) gezet en er een API rond gebouwd. Die beantwoordt drie vragen: welke skills horen bij elkaar, welke skills mis je voor een beroep, en in welke volgorde leer je die het best. Daarnaast heb ik gemeten of een graph database hier echt sneller is dan PostgreSQL. Het eerlijke antwoord: alleen voor de zwaarste query.

### 2 minuten
- **Data.** ESCO is de Europese classificatie van beroepen en skills. Ik heb versie 1.2.1 geïmporteerd: 18.237 knopen en 156.336 relaties. De belangrijkste relatie is "beroep vereist skill" (126.051 keer).
- **Eerste ontdekking.** De directe skill-skill-relaties van ESCO zijn dun: maar 40,5% van de skills heeft er één, en die relaties hebben een richting ("skill A heeft kennis B nodig"). Het oorspronkelijke plan ging uit van symmetrische relaties. Dat klopte niet, dus ik heb het model aangepast.
- **Oplossing.** Een tweede bron van verwantschap: co-occurrence. Twee skills zijn verwant als dezelfde beroepen ze vragen. Ik reken dat uit op het moment van de query, met Jaccard. Om generieke skills zoals "manage staff" eruit te filteren, moet een paar minstens 2 beroepen delen en een Jaccard van minstens 0,2 hebben. Die drempel heb ik uit de echte verdeling gekozen. Daarmee heeft 71% van de skills verwante skills, in plaats van 40,5%.
- **API.** FastAPI met:
  - zoeken naar skills en beroepen;
  - verwante skills (`source=esco|cooccurrence|both`);
  - skill gap (wat heb je, wat mis je voor een beroep);
  - leerpad (eerst essential; daarbinnen eerst wat via ESCO ≤ 2 hops dicht bij je kennis ligt, dan co-occurrence, dan de rest);
  - een graph-neighbourhood voor de frontend.
- **Benchmark.** Neo4j tegenover PostgreSQL op dezelfde data, met gecontroleerd identieke resultaten. PostgreSQL wint de dunne RELATED_TO-traversals; Neo4j wint co-occurrence voor grote skills. Mijn conclusie is dus niet "graph is altijd sneller", maar: Neo4j wint waar het werk groeit met de buurt van een knoop, en de queries zijn veel korter en minder fragiel.
- **Frontend.** Een kleine React-app met drie tabs:
  - Graph Explorer: een skill zoeken, de graaf eromheen zien met Cytoscape.js, klikken om te hercentreren, en verwante skills per bron;
  - Skill Gap & Learning Path: een beroep kiezen en je skills toevoegen, dan zie je wat ontbreekt en in welke volgorde je het best leert;
  - Benchmark Results: de metingen, rechtstreeks uit de resultaatbestanden, met de conclusie en de beperkingen.
- **Kwaliteit.**
  - 141 backendtests in vier lagen, waaronder end-to-end tests op een kleine testgraaf die ook in CI draaien;
  - 97% coverage;
  - 42 frontend-unittests;
  - elke keuze vastgelegd in een ADR (15 in totaal).

---

## 2. Architectuur en dataflow (eenvoudig)

```
ESCO CSV's (manueel gedownload, v1.2.1, Engels)
   │  scripts/download_esco.py   controleert alleen bestanden + kolommen (downloadt niets, ondanks de naam)
   │  scripts/inspect_esco.py    datakwaliteit (16 checks)
   ▼
scripts/import_neo4j.py   (Python-driver, batches van 1.000, MERGE → idempotent)
   ▼
Neo4j 5.26.33  ── knopen: Occupation, Skill, ISCOGroup, SkillGroup
               ── relaties: REQUIRES_SKILL, RELATED_TO, BROADER_THAN, PART_OF
   ▼
FastAPI (backend/app)
   routers/   HTTP: validatie (422), statuscodes, foutformaat
   services/  logica + Cypher (geen HTTP)
   database.read()   één leesfunctie, session.run (ADR-011)
   ▼
JSON via http://localhost:8000/api/v1/...  (Swagger op /docs)
   ▲
   │  /api/... op dezelfde origin: in Docker geeft nginx het door, in dev de Vite-proxy
   │
React-frontend (http://localhost:3000)
   tab Graph Explorer:   SearchBox → GraphExplorer (Cytoscape.js) + RelatedSkills
   tab Skill Gap:        SkillGapTab → SkillGapResult + LearningPathResult (POST /skill-gap, /learning-path)
   tab Benchmark:        BenchmarkResults ← benchmark/results/*.json|csv, mee ingebouwd bij `npm run build` (geen API-call)
   ▲
Eindgebruiker in de browser

Apart: PostgreSQL 16 met dezelfde data, alleen voor de benchmark (scripts/import_postgres.py, run_benchmark.py)
Starten: python scripts/demo_setup.py = docker compose up -d --build → wachten op Neo4j en de API → importeren als Neo4j leeg is → controleren → browser openen
```

**Eén request, stap voor stap** (bijvoorbeeld de skill gap):
1. **Validatie:** FastAPI controleert de body (geldige ESCO-URI's, maximaal 500 skills). Fout → 422.
2. **Driver:** `Depends(get_driver)` geeft de ene Neo4j-driver die bij het opstarten (in de lifespan) is gemaakt.
3. **Service:** de service kijkt of het beroep en de skills bestaan (404 als dat niet zo is), haalt de vereiste skills op met Cypher, en rekent de doorsnede en het verschil uit in Python.
4. **Antwoord:** de router geeft een Pydantic-model terug, dat als JSON in camelCase verstuurd wordt.

---

## 3. De ADR's in het kort

| ADR | Probleem | Gekozen | Afgewezen | Anders kiezen als… |
|---|---|---|---|---|
| 001 Neo4j | Database voor graafqueries | Neo4j Community 5.x | PostgreSQL (wordt de baseline), ArangoDB, Memgraph | Miljoenen knopen + schaal → AuraDB/Neptune. Alleen ondiepe queries + SQL-team → PostgreSQL. **Let op:** de oorspronkelijke tekst zei "CTE's traag vanaf diepte 3" en "TechWolf gebruikt het". Het eerste is weerlegd door mijn benchmark, het tweede is niet onderbouwd (zie de update in de ADR). |
| 002 FastAPI | Python-webframework | FastAPI (validatie, Swagger, type hints) | Flask (geen validatie/docs), Django REST (te zwaar) | Groot Django-team → DRF. 1–2 endpoints → Flask. |
| 003 ESCO-versie | Welke snapshot | v1.2.1, Engels, CSV | Oudere versie, RDF/TTL | Meertalig of linked data nodig → RDF met een RDF-library. |
| 004 Co-occurrence | ESCO-relaties te dun (40,5%) | Co-occurrence bij de query berekenen, Jaccard ≥ 0,2 én ≥ 2 gedeelde beroepen | Ruwe telling (generieke skills winnen), alleen een minimum, alleen Jaccard (zeldzame paren krijgen 1,0), PMI/cosine, opgeslagen edges, hiërarchie | Gedragsdata beschikbaar → gewichten leren of embeddings. Latency-probleem → edges vooraf berekenen. |
| 005 Richting | ESCO-relatie blijkt gericht | Opslaan zoals in ESCO; zonder richting bevragen | Beide richtingen opslaan (verzint data), twee relatietypes | Voorkennis respecteren → richting gebruiken + topologische sortering. |
| 006 Import | ~170k rijen idempotent laden | Python-driver, `UNWIND`-batches van 1.000, `MERGE`, stoppen bij een fout | `LOAD CSV` (bestanden moeten in de container), `neo4j-admin import` (alleen in een lege database) | Tientallen miljoenen rijen → `neo4j-admin import`. |
| 007 Skill gap | Waar vergelijken, hoe valideren | Cypher haalt op, Python vergelijkt; onbekende URI → 404; 0 van 0 → `null` | Eén grote Cypher-query, onbekende stil negeren, 0% of 100% | Gap voor alle 3.039 beroepen tegelijk → één Cypher-aggregatie. |
| 008 Leerpad | Twee bronnen, verschillende eenheden | Tiers: ESCO ≤ 2 hops → co-occurrence → none; twee gebundelde queries | Alleen ESCO (te dun), één gecombineerde score (arbitrair gewicht), topologische sortering | Leerdata beschikbaar → ranking leren. Dichte voorkennisgraaf → topologische sortering. |
| 009 Benchmark | Eerlijk Neo4j vs PostgreSQL | Wall-clock aan de clientkant, skills per grootteklasse, identieke resultaten gecontroleerd, query plans nagekeken | Interne timings, willekeurige skills, ongecontroleerde SQL | Productiebeslissing → doelhardware, gelijktijdige clients, getunede configuratie. |
| 010 Tests | Ook de Cypher testen, zonder ESCO-data in CI | 4 lagen: unit (fake driver), API (monkeypatch), echte Neo4j met een testgraaf (ook in CI), ESCO-data lokaal | Alleen mocks, Testcontainers (nieuwe library), alleen de dev-database | Veel services tegelijk → Testcontainers. |
| 011 `session.run` | Vaste kost per query | Auto-commit `session.run` | `execute_query` (retries, maar duurder), `execute_read` | Cluster of schrijfqueries → managed transacties met retries. |
| 012 Cytoscape.js | Een graaf van ≤ 100 knopen tonen en erop klikken | Cytoscape.js rechtstreeks (React-ref), layout `circle` → `cose` | `react-cytoscapejs`-wrapper (extra laag, loopt achter), react-force-graph (simulatie), D3 (te laag niveau), vis-network | Duizenden knopen → WebGL (bijv. Sigma.js). |
| 013 React/Vite/TS | Een kleine, uitlegbare frontend | React 18.3.1, Vite 6.4.6, TypeScript strict, ESLint 9 + Prettier, Vitest; versies exact; geen router en geen lege tabs | `npm create vite` (nieuwste versies met `^`), React 19 / Vite 7+ (Vite 7+ vraagt Node ≥ 20.19), Vue/Svelte, gewone JS | Team of meer schermen → router, TanStack Query, componenttests. |
| 014 Frontend-state | Tabs, state en fouten voor de tab Skill Gap | Tabs met gewone state; de tab Skill Gap blijft gemount (verborgen); één generieke `SearchBox`; per call één toestand (idle/loading/success/error); invoer wijzigen wist de resultaten; één `describeError` voor 0/404/422/5xx | react-router, alles unmounten (invoer kwijt), alles gemount laten (Cytoscape in 0×0), losse booleans | Meer schermen of deep links → router + TanStack Query, componenttests. |
| 015 Results-tab | De benchmark tonen zonder backendwijziging en zonder ingetypte cijfers | De resultaatbestanden bij de build importeren (alleen `metadata` en `summary`; de ruwe metingen blijven buiten de bundle); tabellen + CSS-balken; conclusie en beperkingen erbij | Nieuw endpoint `/benchmark/results` (backendwijziging), cijfers overtypen, Recharts (extra dependency), secties Decisions/Test Results | Regelmatige of meerdere runs → opslaan in een database, een API-endpoint en grafieken over tijd. |

---

## 4. Waarschijnlijke vragen met een model-antwoord

**Waarom een graph database?**
> Mijn data is een netwerk: beroepen vereisen skills, skills verwijzen naar skills. Mijn queries volgen paden: "skills via gedeelde beroepen", "binnen 2 hops". In Cypher is dat 6 tot 11 regels; dezelfde resultaten in SQL waren 24 tot 29 regels, en mijn eerste SQL-versie was door een foute schatting van de planner 2,6 tot 4,6 keer te traag. Maar ik zeg erbij: op snelheid wint Neo4j bij mij alleen de zware co-occurrence-query. Op de dunne RELATED_TO-graaf was PostgreSQL sneller.

**Wat is Jaccard, en waarom die drempel?**
> Jaccard = overlap gedeeld door unie: gedeelde beroepen / (beroepen van A + beroepen van B − gedeelde). Een generieke skill zoals "manage staff" (334 beroepen) heeft een grote unie met alles, dus een lage score. Ik heb een raster van drempels doorgerekend op de echte data. Met minstens 2 gedeelde beroepen en Jaccard ≥ 0,2 heeft 71% van de skills resultaten, met een mediaan van 13 en een maximum van 87. Waarom 2? 62% van de paren deelt maar 1 beroep, en dat is toeval. Waarom 0,2 en niet 0,1? 0,1 geeft maar 2,1 procentpunt meer dekking, maar dubbel zo lange lijsten. Het blijft een keuze, geen absolute waarheid.

**Waarom bereken je co-occurrence op het moment van de query?**
> Dan blijft de database 100% ESCO-data, en hoef ik geen afgeleide relaties synchroon te houden. Het is snel genoeg: een paar tot een paar tientallen milliseconden. Als het te traag zou worden, zou ik de relaties vooraf berekenen bij de import.

**Hoe werkt de prioriteit in het leerpad?**
> Eerst essential, dan optional. Daarbinnen drie niveaus: een ESCO-pad van hoogstens 2 hops naar iets wat je kent, dan co-occurrence met iets wat je kent, dan "none". Binnen een niveau sorteer ik op minder hops of een hogere Jaccard, en dan op naam, zodat het resultaat altijd hetzelfde is. Hops en Jaccard vergelijk ik nooit rechtstreeks, want het zijn andere eenheden. Eerlijk punt: voor het profiel Python + JavaScript + SQL + computer programming had geen enkele essential skill een ESCO-pad. Zonder co-occurrence zou het leerpad daar niets kunnen zeggen.

**Waarom de skill gap in Python en niet in Cypher?**
> Cypher haalt de vereiste skills op (maximaal 178 per beroep). Python doet de doorsnede en het verschil van twee sets, in ongeveer 20 regels, en die test ik zonder database. Eén grote Cypher-query zou één round trip besparen, maar is moeilijker te lezen en alleen met een database te testen. Als ik de gap voor alle beroepen tegelijk moest berekenen, zou ik het wel in Cypher doen.

**Vertel over je benchmark.**
> Twee queries: co-occurrence (de hoofdbenchmark) en de RELATED_TO-traversal op diepte 1 tot 4. Per grootteklasse 3 skills met een vaste seed, telkens 10 opwarmruns en 100 metingen, plus 3 koude rondes na een herstart van de containers. Ik rapporteer mediaan en p95. Vóór elke meting controleer ik dat beide databases exact dezelfde rijen teruggeven.
>
> Resultaat in Phase 6: Neo4j is 1,24× sneller voor co-occurrence bij grote skills (18,9 tegenover 23,5 ms). PostgreSQL is 1,5 tot 2× sneller bij RELATED_TO, vooral door de vaste kost per query (4,45 tegenover 1,12 ms). Een koude start van Neo4j kost 0,2 tot 1,7 seconde.

**Wat zijn de beperkingen van je benchmark?**
> Eén laptop met Docker Desktop, één client zonder gelijktijdige requests, 9 skills per benchmark, een kleine dataset en standaardinstellingen. PostgreSQL gebruikt tekst-URI's als sleutel; met gehele getallen zou het waarschijnlijk sneller zijn. "Koud" is niet volledig koud, want de cache van de VM blijft bewaard. En tussen twee sessies was de hele machine sneller: in Phase 7 werd ook PostgreSQL sneller zonder dat er iets veranderde. Daarom vergelijk ik alleen runs die direct na elkaar gedraaid zijn.

**Hoe test je?**
> Vier lagen:
> - unit-tests zonder database, met een nep-driver waar een query nodig is (50);
> - API-tests waarbij de services vervangen zijn (63);
> - end-to-end tests op een echte Neo4j met een zelfgemaakte graaf van 7 skills en 4 beroepen, waarvan elke verwachte waarde met de hand te berekenen is (12, ook in CI);
> - tests op de echte ESCO-data, alleen lokaal (16).
>
> Coverage 97%, en CI faalt onder 80%. De testgraaf weigert een database met echte data leeg te maken.

**Wat zou je anders doen?**
> - De frontend en de studiegids eerder plannen.
> - De benchmark op aparte hardware draaien, met gelijktijdige clients en gehele getallen als sleutels.
> - Co-occurrence valideren met echte gebruikers, of vergelijken met embeddings.
> - De PostgreSQL-image ook vastzetten.
> - De aannames in ADR-001 meteen als hypothese labelen in plaats van als feit.

**Waarom slaan generieke skills geen co-occurrence op?**
> Dat doen ze niet slecht, dat is bewust. "use different communication channels" zit in 340 beroepen; elke Jaccard ermee blijft onder 0,2. Het gevolg: een vraag naar skills die verwant zijn aan zo'n skill geeft 0 co-occurrence-resultaten. Dat staat gedocumenteerd.

**Hoe ga je om met slechte input?**
> Een verkeerd URI-formaat, een te grote lijst of `depth=9` geven een 422 met de foute velden. Een geldig maar onbestaand ID geeft 404, Neo4j onbereikbaar geeft 503, en een onverwachte fout geeft 500 zonder interne details (wel gelogd met traceback). Alle fouten hebben hetzelfde formaat: `{"detail", "status_code"}`.

**Wat is idempotent aan je import?**
> `MERGE` op de unieke uri, `MERGE` voor relaties, `IF NOT EXISTS` voor het schema. Een tweede run gaf exact dezelfde aantallen en 24/24 checks.

**Hoe praat de frontend met de API?**
> De browser roept alleen relatieve URL's aan, `/api/v1/...`, op dezelfde origin als de app. In ontwikkeling stuurt de Vite-proxy ze door naar `localhost:8000`; in Docker doet nginx dat naar de `api`-container. Daardoor hoef ik geen CORS te regelen en zijn de URL's overal dezelfde. Een ESCO-URI codeer ik met `encodeURIComponent` tot één padsegment. nginx geeft het pad onveranderd door, omdat er in `proxy_pass` geen pad achter de host staat.

**Hoe beheer je de state in de tab Skill Gap?**
> Eén component, `SkillGapTab`, houdt alles bij: het beroep, de lijst "my skills", en per API-call één toestand: idle, loading, success of error. Dat is in TypeScript een discriminated union, dus "laden en mislukt tegelijk" kan niet. De lijst pas ik aan met pure functies die een nieuwe array teruggeven, zodat React de wijziging ziet. Wijzig je de invoer, dan verdwijnen de resultaten, en een teller zorgt dat een laat antwoord op een oude vraag genegeerd wordt.

**Wat gebeurt er als iemand de repo kloont en `docker compose up` doet?**
> 1. Compose bouwt twee eigen images: de API (Python + FastAPI) en de frontend (Node bouwt de app, nginx serveert ze). Daarnaast haalt het de vastgezette Neo4j- en PostgreSQL-images op.
> 2. Neo4j en PostgreSQL starten met lege volumes. De API wacht alleen op de health check van Neo4j: ze gebruikt PostgreSQL niet (dat is voor de benchmark).
> 3. De database is dan nog leeg: de ESCO-CSV's staan niet in git. Je downloadt ze manueel en importeert ze met `scripts/import_neo4j.py`. `scripts/demo_setup.py` doet het starten, wachten, importeren en controleren in één keer, maar alleen als Neo4j leeg is.
>
> Getest in een schone kopie: alles klaar in 63 s, met de Docker-cache.

**Hoe los je het probleem van de opstartvolgorde op (de API heeft Neo4j nodig)?**
> Op drie niveaus:
> - Compose: `depends_on` met `condition: service_healthy`, dus de API start pas als Neo4j's health check slaagt.
> - De API: de driver verbindt pas bij de eerste query, en als Neo4j toch weg is, geeft de API een 503 in plaats van te crashen.
> - `demo_setup.py`: dat wacht op een echte Neo4j-verbinding en op `/api/v1/health` voor het importeert.
>
> Een health check alleen is niet genoeg: de web-poort van Neo4j kan open zijn terwijl de Bolt-poort nog niet klaar is.

**Waar staan je dependencies, en hoe weet je dat de image dezelfde versies heeft als CI?**
> Op één plek: `backend/pyproject.toml`, met exacte versies.
> - CI installeert met `pip install -e ".[dev]"`, dus runtime plus pytest en ruff.
> - De Dockerfile leest met Pythons standaardbibliotheek (`tomllib`) alleen de runtime-lijst uit `pyproject.toml`, en installeert die. Er komen dus geen testtools in de image.
>
> Vroeger stond dezelfde lijst ook letterlijk in de Dockerfile en in CI: drie kopieën die uit elkaar konden lopen. Bij die opruiming ging ook `psycopg2` uit de API-image, omdat de API PostgreSQL niet gebruikt; de image werd 11 MB kleiner.

**Waarom haalt de tab Benchmark Results zijn cijfers niet uit de API?**
> De resultaten veranderen niet terwijl de app draait. Daarom importeer ik de resultaatbestanden bij de build: dan is er geen backendwijziging nodig, en elk getal komt rechtstreeks uit `benchmark/results/`. Uit het JSON-bestand haal ik alleen `metadata` en `summary`, zodat Vite de grote lijst ruwe metingen weglaat (tree-shaking). De samenvattende zinnen ("Neo4j sneller in 1 van de 15") worden berekend door geteste functies. Het nadeel: na een nieuwe benchmarkrun moet de frontend opnieuw gebouwd worden.

**Waarom toon je ook de beperkingen in de tab?**
> Een tabel zonder context zou misleiden: wie alleen "PostgreSQL wint 14 van 15" ziet, vergeet dat het om één laptop, één client en een kleine, dunne graaf gaat. De tab toont daarom ook de conclusie uit ADR-009, de beperkingen, en hoeveel de tijden tussen twee sessies verschillen (PostgreSQL 52–66% van zijn eerdere tijd). Zo vergelijkt niemand een getal uit de ene sessie met een getal uit de andere.

**Hoe toon je fouten in de frontend?**
> Eén functie, `describeError`, zet elke fout om naar een titel, een uitleg en "retry ja/nee":
> - 404: niet gevonden;
> - 422: ongeldige invoer, met de foute velden;
> - 503: database onbereikbaar;
> - 502/504 of geen antwoord: API onbereikbaar.
>
> Eén component, `ErrorMessage`, toont dat, met "Try again" waar het zin heeft. Gemeten: met Neo4j gestopt antwoordt de API 503. Met de API-container gestopt antwoordde nginx eerst 504; sinds de resolver-wijziging (zie de volgende vraag) is dat 502 na ~4 s. Beide worden "API not reachable".

**Wat gebeurt er als je alleen de API-container herbouwt?**
> Docker kan de nieuwe container een ander IP-adres geven. nginx zocht de naam `api` vroeger maar één keer op, bij het starten, en bleef dan het oude adres gebruiken: 502 tot je de frontend herstartte. Ik heb dat gereproduceerd (172.18.0.2 → 172.18.0.7).
>
> De oplossing staat in `nginx.conf`:
> - `resolver 127.0.0.11 valid=10s`: de DNS-server die Docker in elk netwerk aanbiedt;
> - het adres in een variabele: `set $api_upstream http://api:8000; proxy_pass $api_upstream;`. Daardoor zoekt nginx de naam per request opnieuw op, met een cache van hoogstens 10 s.
>
> Na de wijziging heb ik hetzelfde gedaan: de frontend gaf meteen 200, zonder herstart. Er staat nog steeds geen pad achter de host in `proxy_pass`, dus gecodeerde ESCO-URI's komen ongewijzigd door. De vijf testantwoorden waren byte-identiek vóór en na de wijziging.

**Waarom zie je niet alle labels in de graaf?**
> Bij 30 tot 55 knopen lagen de labels over elkaar. Daarom:
> - zijn alleen de namen van skills altijd zichtbaar, afgekort met "…" als ze lang zijn;
> - verschijnen de namen van beroepen en de labels op de pijlen bij hover (pijlen ook als je ze selecteert);
> - is de layout ruimer: `cose` met een afstoting van 50000 (standaard 2048), een ideale randlengte van 140 (standaard 32), een zwakkere zwaartekracht (0,1 in plaats van 1) en een grotere overlap-straf (40 in plaats van 4).
>
> Ik heb dat gemeten met Cytoscape zonder browser, op de echte buurt van Python bij 1/2 hops en 30/50/100 knopen: het aantal knopenparen dichter dan 40 px daalde van 62–216 naar 13–17. Een test controleert ook dat dezelfde data altijd dezelfde posities geeft.

**Waarom Cytoscape.js, en waarom zonder wrapper?**
> Een graaf van hoogstens 100 knopen moet leesbaar zijn en klikbaar. Cytoscape heeft daar layouts, stijlen en events voor. Ik gebruik het rechtstreeks: React geeft een lege `div`, en een `useEffect` maakt Cytoscape één keer aan en ruimt het weer op. De wrapper zou een extra dependency zijn die volgens het plan zelf achterloopt. De omzetting van API-data naar Cytoscape-elementen is een pure functie met unittests.

**Hoe voorkom je Cypher-injectie?**
> Gebruikersinvoer komt nooit in de querytekst, altijd als parameter: `{uri: $uri}`, `LIMIT $limit`. De driver stuurt de waarden apart van de tekst. Eén uitzondering: de diepte in `[:RELATED_TO*1..4]`, want de grenzen van een pad met variabele lengte kunnen in Cypher geen parameter zijn. Die zet ik dus in de tekst, maar pas nadat de code gecontroleerd heeft dat het een geheel getal van 1 tot 4 is (en de API weigert al alles daarbuiten met een 422).

**Waarom gewone `def`-endpoints en geen `async def`?**
> De Neo4j-driver die ik gebruik is synchroon. FastAPI voert gewone `def`-endpoints uit in een threadpool, dus een query die wacht, blokkeert de andere requests niet. Een `async def` met een synchrone driver zou juist de event loop blokkeren. Async zou pas zin hebben met de async-driver én veel gelijktijdige requests, en dat heb ik niet gemeten.

**Wat is het verschil tussen `MERGE` en `CREATE` in je import?**
> `CREATE` maakt altijd iets nieuws: twee keer importeren geeft dubbele knopen. `MERGE` zoekt eerst en maakt alleen aan wat ontbreekt; dankzij de uniqueness constraint op `uri` gebruikt dat zoeken een index. Bij relaties doe ik eerst `MATCH` van beide uiteinden en dan `MERGE (a)-[r:REQUIRES_SKILL]->(b)` *zonder* de eigenschap `relationType`, en die zet ik daarna met `SET`. Zo heeft een paar altijd precies één relatie, ook als het type in ESCO zou veranderen.

**Vertel over een fout die je zelf gevonden hebt.**
> Drie korte voorbeelden, kies er één:
> - **CI rood door een omgevingsvariabele.** Een test controleerde dat de API `.env.example` kan lezen. Lokaal groen, in CI rood: CI zet `NEO4J_AUTH` voor zijn test-Neo4j, en een echte omgevingsvariabele wint (bewust) van het `.env`-bestand. Oplossing in de test, niet in de app: de variabelen eerst weghalen. Les: CI nabootsen met zijn omgevingsvariabelen, niet alleen met zijn installatiecommando.
> - **nginx bleef het oude IP van de API gebruiken.** Na het herbouwen van alleen de API gaf de frontend 502. Gereproduceerd, dan opgelost met Docker's DNS-resolver en een variabele in `proxy_pass` (zie de vraag hierboven).
> - **Een map verdween uit git.** De Python-regel `lib/` in `.gitignore` negeerde ook `frontend/src/lib/`. Gevonden met `git status -uall` vóór de commit; nu staat er `/lib/`, alleen voor de root.

**Wat doet je CI precies, en wat test het niet?**
> Bij elke push en pull request naar `main` draaien twee jobs naast elkaar (zie §10):
> - backend: ruff (lint en opmaak), dan pytest met coverage ≥ 80%, met een echte Neo4j als service container voor de testgraaf;
> - frontend: `npm ci`, ESLint, Prettier, TypeScript, Vitest en een productiebuild.
>
> Niet in CI: de tests op de echte ESCO-data (die staat niet in git, dus 16 skipped), de Docker-images bouwen, en de UI in een browser. Die drie heb ik lokaal gedaan.

**Wat zou je doen om dit naar productie te brengen?**
> Alles wat ik nu bewust heb weggelaten, uit mijn ADR's en de lijst met zwakke punten:
> - authenticatie, rate limiting en caching; CORS voor het echte domein;
> - managed transacties met retries als Neo4j een cluster wordt (ADR-011);
> - alle images vastzetten, ook PostgreSQL, en de images in CI bouwen;
> - de import in een container, en `neo4j-admin import` bij veel grotere data (ADR-006);
> - co-occurrence vooraf berekenen als de latency een probleem wordt (ADR-004);
> - de drempels en het leerpad valideren met echte gebruikers.
>
> En opnieuw meten op de doelhardware, met gelijktijdige clients (ADR-009).

**Hoe hangt dit samen met wat TechWolf doet?**
> **[NIET IN DE REPO]** Zoek zelf op wat TechWolf publiek vertelt over hun product en hun gebruik van ESCO of skills-graphs. Beweer niet dat ze Neo4j gebruiken: dat is nergens onderbouwd.

---

## 5. Beperkingen en zwakke punten (en hoe ik ze zelf benoem)

| Zwak punt | Zo zeg ik het |
|---|---|
| ESCO skill-skill-graaf is dun: 40,5% dekking, 631 losse componenten | "Dat was mijn grootste ontdekking in fase 1. Daarom kwam co-occurrence erbij." |
| Generieke skills krijgen geen co-occurrence-resultaten | "Bewust gevolg van Jaccard; ik toon dan alleen de ESCO-relaties." |
| Co-occurrence = "samen gevraagd", niet "inhoudelijk gelijk" (Python ↔ SAP R3) | "Het is een statistisch signaal, geen semantiek; daarom staan ESCO-resultaten eerst." |
| Drempels 2 / 0,2 zijn een keuze, niet gevalideerd met gebruikers | "Gekozen uit de verdeling, niet getest met echte gebruikers." |
| Leerpad is een heuristiek, een vlakke lijst, geen voorkennisvolgorde | "Het zegt waar je best begint, niet wat je eerst móét kennen." |
| Een essential skill zonder verbinding komt vóór een optional ESCO-skill | "Bewust: essential weegt zwaarder; het is gedocumenteerd in ADR-008." |
| Benchmark: één laptop, één client, 9 skills, kleine dataset, standaardinstellingen | "Het zijn indicaties voor déze data, geen algemene uitspraak." |
| Neo4j wint alleen de grote co-occurrence | "Ik verkoop Neo4j op expressiviteit en op die workload, niet op snelheid in het algemeen." |
| Neo4j koude start 0,2–1,7 s | "Relevant voor serverless; daar zou PostgreSQL beter passen." |
| `session.run` zonder automatische retry | "Bewuste afweging (ADR-011); de client krijgt een 503 en kan opnieuw proberen." |
| Geen authenticatie, rate limiting of caching; CORS alleen voor localhost | "Bewust buiten scope; nodig vóór productie." |
| Alleen Engels | "ADR-003: meertalig zou de RDF-download vragen." |
| De tab Benchmark Results is statisch: na een nieuwe run moet de frontend opnieuw gebouwd worden | "Bewust: geen backendwijziging, en elk cijfer komt rechtstreeks uit de resultaatbestanden." |
| De import draait op de host: je hebt Python 3.12 en de Neo4j-driver nodig, niet alleen Docker | "Bewust: de CSV's staan op je schijf, niet in een image. Een import-container zou de volgende stap zijn." |
| De versies voor de scripts op de host (`neo4j`, `psycopg2-binary`) staan als `pip install`-regel in de README, niet in `pyproject.toml` | "Bewust: de API-image en CI lezen alleen `pyproject.toml`; de hostscripts zijn een aparte, kleine installatie." |
| Geen echte grafieken (Recharts), alleen tabellen met balken | "De exacte cijfers staan ernaast; een grafiekbibliotheek zou de bundle nog groter maken." |
| Geen URL per tab; "my skills" alleen via zoeken toe te voegen, niet bewaard bij herladen | "Klein gehouden; een router en localStorage zouden de volgende stap zijn." |
| Een 422 kan de UI zelf niet veroorzaken; de afhandeling is alleen unit-getest | "Elke URI komt uit een zoekresultaat; in Swagger toon ik de 422." |
| Frontend: geen componenttests, alleen unittests (client, graafomzetting) | "De UI test ik manueel; met meer schermen zou ik Testing Library toevoegen." |
| De JavaScript-bundle is ongeveer 640 kB (geminificeerd), vooral door Cytoscape | "Bekend en aanvaardbaar voor een demo; code-splitting zou het verkleinen." |
| CI bouwt de Docker-images niet; er is geen deploy | "De images heb ik lokaal en in een schone kopie gebouwd en getest. Een `docker compose build`-stap in CI zou de volgende stap zijn." |
| De knoopdetails tonen geen beschrijving; een beroep hercentreert niet | "Dat zit niet in het neighbourhood-endpoint, en ik heb de backend niet aangepast voor de frontend." |
| PostgreSQL-image niet vastgezet | "De tag 16.16-alpine was een andere build dan de gemeten image." |
| ESCO-datatests niet in CI | "Die data staat niet in git; in CI test ik met de testgraaf." |
| Zoeken op alleen "software" zet "software tester" vóór "software developer" | "Gelijke score bij één woord; dan wint de kortste naam." |
| ESCO-data heeft kleine fouten: 25 dubbele URI's, 5 skills zonder type | "Gevonden in fase 1 en bij de import opgeschoond." |
| ADR-001 bevatte aannames die de benchmark weerlegde | "Ik heb de ADR achteraf aangevuld met de gemeten realiteit." |

---

## 6. Cijfers om te kennen

**Data (ESCO v1.2.1)**

| Wat | Aantal |
|---|---|
| Beroepen / skills | 3.039 / 13.939 |
| ISCO-groepen / skill-groepen | 619 / 640 |
| Knopen in Neo4j | 18.237 |
| Relaties | 156.336 |
| REQUIRES_SKILL | 126.051 (67.600 essential, 58.451 optional) |
| RELATED_TO | 5.818 (5.629 optional, 189 essential) |
| BROADER_THAN / PART_OF | 20.819 / 3.648 |
| Skills met ≥ 1 ESCO-relatie | 5.650 (40,5%) |
| Grootste component | 2.724 skills; 631 componenten |
| Skills met ≥ 1 co-occurrence (2 / 0,2) | 9.890 (71,0%); mediaan 13, max 87 |
| Skillparen met ≥ 1 gedeeld beroep | 1.369.202 (62% deelt er maar 1) |
| Skills per beroep | mediaan 37, max 178 |
| Beroepen per skill | mediaan 4, max 340 |
| Beroepen zonder optional skills | 182 |
| "software developer" | 24 essential + 84 optional |

**Import**
- Eerste run 22,7 s, tweede run 11,6 s met identieke aantallen.
- PostgreSQL-import ~15 s, aantallen gelijk aan Neo4j.

**Benchmark Phase 6 (warm, mediaan)**

| Query | Neo4j | PostgreSQL | Sneller |
|---|---|---|---|
| Co-occurrence groot | 18,9 ms | 23,5 ms | Neo4j, 1,24× |
| Co-occurrence middel | 8,7 ms | 6,8 ms | PostgreSQL |
| Co-occurrence klein | 6,7 ms | 3,4 ms | PostgreSQL |
| RELATED_TO, diepte 1–4 | 5,0–9,0 ms | 2,8–5,6 ms | PostgreSQL, 1,5–2× |

- Vaste kost per lege query: Neo4j `execute_query` 4,45 ms, `session.run` 2,68 ms, PostgreSQL 1,12 ms.
- Koude start Neo4j: 0,2–1,7 s; PostgreSQL koud: mediaan ≤ 46 ms.
- Na ADR-011 (A/B-runs direct na elkaar): RELATED_TO 1,0–1,3× in het voordeel van PostgreSQL, co-occurrence middel gelijkspel, co-occurrence groot 1,48× in het voordeel van Neo4j.

**Leerpad**
- 104 ontbrekende skills in 229 ms.
- Grootste beroep (178 skills) in 228 ms.

**Tests**
- Backend: 141 tests: 50 unit, 63 API, 12 testgraaf, 16 ESCO.
- Frontend: 42 Vitest-tests (API-client 6, graafomzetting 5, fouten/profiel/opmaak 12, benchmarkdata 9, layout/hover 5, fullscreen 5); ESLint, Prettier en TypeScript zonder fouten.
- Frontend-image: 74,5 MB; JavaScript-bundle ongeveer 640 kB (geminificeerd; 641.541 bytes bij de laatste build).
- Coverage 97%; CI faalt onder 80%.
- CI: 125 passed, 16 skipped (de ESCO-tests), lokaal nagebootst met de omgevingsvariabelen van CI.

**Systeem (gemeten in Phase 11)**
- Start vanaf nul (schone kopie, lege volumes) met `demo_setup.py`: 63 s, inclusief een import van 20,9 s en 24/24 checks. Docker had de image-lagen al in zijn cache; op een nieuwe machine komen de downloads erbij.
- RAM in rust: Neo4j 862 MiB, API 73 MiB, PostgreSQL 42 MiB, frontend 9 MiB.
- Schijf:
  - volumes: Neo4j-data 566 MB, PostgreSQL-data 324 MB;
  - eigen images: API 240 MB (was 251 MB vóór de opruiming: geen psycopg2 meer), frontend 74,5 MB;
  - basis-images: Neo4j 930 MB, PostgreSQL 420 MB.
- Persistentie: na `docker compose down` + `up` waren alle 13.939 skills en 126.051 PostgreSQL-rijen er nog.

**Wat de tab Benchmark Results berekent** (uit de bestanden van de Phase 6-run)
- Warm: Neo4j sneller in 1 van de 15 vergelijkingen (co-occurrence groot, 1,24×), PostgreSQL in 14.
- RELATED_TO: PostgreSQL 1,50–1,95× sneller.
- Koud: PostgreSQL sneller in 15 van de 15.
- In de A/B-sessie (Phase 7) had PostgreSQL maar 52–66% van zijn Phase 6-tijd nodig. Daarom vergelijk ik absolute tijden alleen binnen één sessie.

---

## 7. Demo-script

De hele demo loopt via de **frontend** op http://localhost:3000. **Swagger UI** (http://localhost:8000/docs) is deel B: kort, om te tonen wat de UI zelf niet kan veroorzaken (een 422) en dat de API ook zonder frontend werkt.

**Vooraf (thuis, de dag ervoor):**
- `python scripts/demo_setup.py` draaien: dat start alles, importeert alleen als Neo4j leeg is, en opent de frontend. Controleer daarna de data met `python scripts/verify_import.py` (24/24).
- De hele demo één keer doorlopen: zo is Neo4j warm (de eerste query na een herstart kostte 759 ms) en weet je zeker dat alles werkt.
- **Wat getest is:**
  - stappen 1–9 heb jij in de browser getest (Phase 8);
  - stappen 10–15 (de tab Skill Gap) heb jij in de browser getest (Phase 9);
  - stap 16 (de tab Benchmark Results) heb jij in de browser getest (Phase 10), en de screenshots 04–06 komen daarvan;
  - deel B (Swagger, stappen 17–18) is alleen met curl getest. **[NIET GETEST IN EEN BROWSER]** Doe dat zelf vóór het gesprek.

URI's voor Swagger (deel B):
- Python: `http://data.europa.eu/esco/skill/ccd0a1d9-afda-43d9-b901-96344886e14d`
- software developer: `http://data.europa.eu/esco/occupation/f2b15a0e-e65a-438a-affb-29b9d50b77d1`

**Deel A — frontend (http://localhost:3000)**

*Tab "Graph Explorer"*

| # | Actie | Verwacht (gemeten via de API) | Wat ik zeg |
|---|---|---|---|
| 1 | Typ `python` in het zoekveld | "Python (computer programming)" in de lijst | "Zoeken terwijl je typt: 250 ms debounce, en de full-text index in Neo4j." |
| 2 | Kies Python | De graaf: Python in het midden, blauwe skills met hun naam, oranje beroepen zonder naam. Hover over een beroep of pijl toont de naam of "requires (optional)". Rechts: verwante skills (bron "both") | "React haalt het neighbourhood-endpoint op; Cytoscape.js tekent het op een canvas." |
| 3 | Rechts bron = "ESCO relations", hops = 1 | 1 resultaat: "use scripting programming" | "Dit is hoe dun ESCO is: 40,5% van de skills heeft minstens één ESCO-relatie." |
| 4 | Hops = 4 | 23 resultaten | "Zoeken in beide richtingen; de pijlen in de graaf tonen de opgeslagen richting." |
| 5 | Bron = "co-occurrence" | Bovenaan C++, Jaccard 0,920 (46 gedeelde beroepen); de lijst toont de eerste 50 van 78 | "Berekend bij de query over 126.051 relaties, met Jaccard ≥ 0,2 en ≥ 2 gedeelde beroepen." |
| 6 | Bron = "both", hops = 2 | JavaScript met paars label `both` (Jaccard 0,746) | "ESCO eerst, want dat is gecureerd; daarna co-occurrence." |
| 7 | Klik in de graaf op een blauwe skill, dan op "← Back" | De graaf hercentreert, Back gaat terug | "Elke klik is een nieuwe API-call; de geschiedenis staat in de React-state van App." |
| 8 | Graaf: hops 2, max nodes 100 | Meer knopen, nooit meer dan 100 | "De API begrenst het aantal knopen; een graaf met 14.000 knopen is onleesbaar en traag." |
| 8b | Klik "Fullscreen" bij de graaf; klik een blauwe skill; druk Esc | Het graafvak (met hops en max nodes) vult het scherm; hercentreren werkt; Esc keert terug | "Fullscreen API van de browser: Esc werkt vanzelf. Bij in- en uitgaan meet Cytoscape het vak opnieuw en past het de zoom aan; de layout draait niet opnieuw, dus de posities blijven gelijk." |
| 9 | (optioneel) Zoek "use different communication channels", bron co-occurrence | 0 resultaten, met een uitleg eronder | "Bewust: Jaccard filtert generieke skills weg." |

Screenshot van deze tab: [01-graph-explorer.png](screenshots/01-graph-explorer.png) (stap 2, met een hover-label op een beroep; rechts de verwante skills, bron both).

*Tab "Skill Gap & Learning Path"*

| # | Actie | Verwacht (gemeten via de API) | Wat ik zeg |
|---|---|---|---|
| 10 | Zoek bij 1 het beroep `software developer` en kies het | "Selected: software developer (ISCO 2512)" | "Hetzelfde zoekcomponent als bij skills, nu op de full-text index van de beroepen." |
| 11 | Voeg bij 2 de skill `python` toe | Een chip "Python (computer programming) ×" | "De lijst staat in de React-state en wordt telkens vervangen, nooit aangepast." |
| 12 | Klik "Analyse skill gap" | Essential 0 / 24 (0.0%), optional 1 / 84 (1.2%); "Covered optional (1)" (openklikken toont Python) | "Cypher haalt de skills op, Python doet het setwerk (ADR-007)." |
| 13 | Klik "Generate learning path" | 107 items. #1 "computer programming", ESCO 2 hops, closest: Python. #2 "use an application-specific interface" en #3 "analyse software specifications" via co-occurrence | "Essential eerst, dan de tiers; elke rij toont de proximity, de dichtstbijzijnde skill die je al hebt, en de reden. De frontend sorteert niet zelf." |
| 14 | Verwijder Python (×) | Beide resultaten verdwijnen | "Een resultaat hoort bij zijn invoer; een oud antwoord wordt genegeerd." |
| 15 | (foutdemo) Terminal: `docker compose stop neo4j`, klik "Analyse"; daarna `docker compose start neo4j`, wacht ~15 s, klik "Try again" | Eerst een rood vak "Database unavailable" met "Try again", daarna weer het resultaat | "De API zet het verbindingsprobleem om in een 503; de UI toont het netjes en laat opnieuw proberen." |

Screenshots van deze tab: [02-skill-gap-input.png](screenshots/02-skill-gap-input.png) (stappen 10–11) en [03-skill-gap-learning-path-output.png](screenshots/03-skill-gap-learning-path-output.png) (stappen 12–13).

*Tab "Benchmark Results"*

| # | Actie | Verwacht (uit de resultaatbestanden) | Wat ik zeg |
|---|---|---|---|
| 16 | Open de tab "Benchmark Results" en scroll van boven naar onder | "Key results": Neo4j sneller in 1, PostgreSQL in 14 (warm, 15 vergelijkingen). De warme tabel: co-occurrence groot "Neo4j 1.24× faster". Koud: PostgreSQL overal. A/B-tabel met de opmerking "PostgreSQL took 52–66% of its Phase 6 time". Onderaan de beperkingen | "Elk cijfer komt uit de bestanden in `benchmark/results/`, niets is ingetypt. Ik toon bewust ook de beperkingen en het verschil tussen sessies; zo is de tab niet misleidend." |

Screenshots van deze tab (stap 16): [04-benchmark-warm.png](screenshots/04-benchmark-warm.png) (wat er gemeten is, belangrijkste resultaten, warme tabel), [05-benchmark-cold.png](screenshots/05-benchmark-cold.png) (koude tabel), [06-benchmark-ab-limitations.png](screenshots/06-benchmark-ab-limitations.png) (A/B-runs en beperkingen).

**Deel B — Swagger (http://localhost:8000/docs), kort**

| # | Endpoint en invoer | Verwacht (gemeten) | Wat ik zeg |
|---|---|---|---|
| 17 | `GET /skills/{Python}/related?depth=9` | 422 met `"field": "query.depth"` | "In de UI kan dit niet, want elke URI komt uit een zoekresultaat. De frontend toont zo'n fout als 'Invalid input' met het veld (unit-getest)." |
| 18 | `POST /skill-gap` met `{"occupationUri": "http://data.europa.eu/esco/occupation/does-not-exist"}` | 404 "Occupation with URI … not found" | "Een geldig formaat dat niet bestaat geeft 404; een fout formaat geeft 422." |

**Afsluiter:** blijf op de tab Benchmark Results (stap 16) en zeg in één zin: "Neo4j wint alleen waar het werk groeit; op de dunne traversals wint PostgreSQL. Zo heb ik het ook opgeschreven." Voor wie meer detail wil: `docs/BENCHMARK.md`.

---

## 8. Zinnen om ruimte te nemen

- "Goede vraag. Mag ik even nadenken over hoe ik dat in mijn project heb aangepakt?"
- "Dat heb ik niet gemeten. Wat ik wel gemeten heb, is …"
- "Ik weet het niet zeker. Mijn verwachting is …, en zo zou ik het testen: …"
- "Dat valt buiten wat ik gebouwd heb, maar in mijn ADR staat waarom ik het niet deed: …"
- "Mag ik de vraag herhalen, om zeker te zijn dat ik ze goed begrijp?"
- "Daar heb ik bewust een afweging gemaakt; het nadeel is …"
- "Dat is een zwak punt van mijn project, en zo zou ik het oplossen: …"
- "Ik toon het liever even dan dat ik het uitleg." (Swagger of het ADR openen.)

---

## 9. Cypher-basis, met voorbeelden uit dit project

Cypher beschrijft het **patroon** dat je in de graaf zoekt, bijna als een tekening: `(knoop)` is een knoop, `-[:TYPE]->` een relatie met een richting. Neo4j zoekt alle plekken in de graaf waar dat patroon past.

**De bouwstenen die ik gebruik**

| Bouwsteen | Betekenis | Waar in het project |
|---|---|---|
| `(s:Skill {uri: $uri})` | Een knoop met label `Skill` en eigenschap `uri` gelijk aan de parameter `$uri` | Een skill opzoeken (`skill_service.py`) |
| `-[:REQUIRES_SKILL]->` / `<-[:REQUIRES_SKILL]-` | Een relatie van een bepaald type, in een richting | Beroep → skill |
| `-[:RELATED_TO*1..2]-` | Een pad van 1 tot 2 relaties; **zonder pijl** = beide richtingen | ESCO-verwante skills (ADR-005) |
| `WHERE` | Filteren | `WHERE related <> start` |
| `WITH` | Een tussenresultaat doorgeven, zoals een pijplijn. Na een aggregatie werkt `WITH … WHERE` zoals `HAVING` in SQL | Co-occurrence: eerst tellen, dan filteren |
| `count(*)`, `min(...)` | Aggregatie. Er is geen `GROUP BY`: Cypher groepeert op de andere kolommen in dezelfde `WITH`/`RETURN` | `min(length(path)) AS distance` |
| `COUNT { patroon }` | Hoeveel keer een patroon voorkomt (een kleine subquery) | Het aantal beroepen van een skill |
| `UNWIND $lijst AS x` | Een lijst omzetten in rijen: één query voor veel waarden | De skill gap, de import in batches van 1.000 |
| `MERGE` | Zoeken, en aanmaken als het niet bestaat: idempotent | `scripts/import_neo4j.py` |
| `CREATE CONSTRAINT … IF NOT EXISTS` | Een unieke eigenschap, met een index erbij | `uri` per label |
| `CALL db.index.fulltext.queryNodes(...)` | Zoeken in de full-text index | Zoeken terwijl je typt |
| `ORDER BY … LIMIT` | Sorteren en begrenzen, net als in SQL | Overal |
| `EXPLAIN` / `PROFILE` | Het queryplan tonen (`PROFILE` voert de query ook uit en telt de rijen) | Niet gebruikt voor de metingen (ADR-009 meet aan de clientkant). Bij PostgreSQL heb ik de plannen met `EXPLAIN ANALYZE` nagekeken |

**Voorbeeld 1: ESCO-verwante skills** (`ESCO_RELATED_QUERY`, de diepte is hier 2)

```cypher
MATCH path = (start:Skill {uri: $uri})-[:RELATED_TO*1..2]-(related:Skill)
WHERE related <> start
WITH related, min(length(path)) AS distance
RETURN related.uri AS uri, related.preferredLabel AS preferredLabel, distance
ORDER BY distance, preferredLabel
LIMIT $limit
```

In woorden: zoek alle paden van 1 tot 2 RELATED_TO-stappen vanaf de startskill, in beide richtingen. Een skill kan via meerdere paden bereikbaar zijn, dus per skill hou ik de kortste afstand. Dan de dichtste eerst, en bij gelijke afstand op naam (zodat het resultaat altijd hetzelfde is). Dezelfde vraag in SQL is een recursieve CTE: 24 regels tegenover 6 in Cypher (BENCHMARK.md).

**Voorbeeld 2: co-occurrence** (`COOCCURRENCE_QUERY`; het commentaar is toegevoegd voor deze gids)

```cypher
// van skill s terug naar elk beroep dat s vraagt, en weer vooruit naar elke andere skill van dat beroep
MATCH (s:Skill {uri: $uri})<-[:REQUIRES_SKILL]-(:Occupation)-[:REQUIRES_SKILL]->(other:Skill)
WHERE other <> s
// één pad per gedeeld beroep, dus tellen = het aantal gedeelde beroepen
WITH s, other, count(*) AS shared
WHERE shared >= $minShared                       // minstens 2
// Jaccard = gedeeld / (beroepen van s + beroepen van other - gedeeld)
WITH other, shared,
     toFloat(shared) / (COUNT { (s)<-[:REQUIRES_SKILL]-() }
                        + COUNT { (other)<-[:REQUIRES_SKILL]-() } - shared) AS jaccard
WHERE jaccard >= $minJaccard                     // minstens 0,2
RETURN other.uri AS uri, other.preferredLabel AS preferredLabel, shared, jaccard
ORDER BY jaccard DESC, shared DESC, preferredLabel
LIMIT $limit
```

Twee details om uit te kunnen leggen:
- `toFloat(...)`: een geheel getal gedeeld door een geheel getal geeft in Cypher weer een geheel getal (dus 0). Daarom eerst naar een kommagetal.
- Het werk groeit met de buurt: een skill die door veel beroepen gevraagd wordt, heeft veel paden. Daarom wint Neo4j precies deze query bij grote skills (benchmark, 1,24×). In SQL is het 29 regels tegenover 11.

**Voorbeeld 3: idempotente import** (`scripts/import_neo4j.py`)

```cypher
UNWIND $rows AS row
MERGE (n:Skill {uri: row.uri})
SET n += row
```

`UNWIND` maakt van een batch van 1.000 rijen 1.000 Cypher-rijen; `MERGE` vindt de knoop via de unieke `uri` of maakt hem aan; `SET n += row` zet de andere eigenschappen. Een tweede run verandert dus niets aan de aantallen.

**Zelf proberen in Neo4j Browser** (http://localhost:7474, gebruiker `neo4j`, wachtwoord uit je `.env`). Elke uitkomst hieronder is nagekeken op de geïmporteerde data:

| Query | Uitkomst |
|---|---|
| `MATCH (n) RETURN labels(n) AS label, count(*) AS n ORDER BY n DESC` | Skill 13.939, Occupation 3.039, SkillGroup 640, ISCOGroup 619 |
| `MATCH ()-[r]->() RETURN type(r) AS type, count(*) AS n ORDER BY n DESC` | REQUIRES_SKILL 126.051, BROADER_THAN 20.819, RELATED_TO 5.818, PART_OF 3.648 |
| `MATCH (:Occupation {preferredLabel: "software developer"})-[r:REQUIRES_SKILL]->(:Skill) RETURN r.relationType, count(*)` | essential 24, optional 84 |
| `MATCH (:Skill {preferredLabel: "Python (computer programming)"})<-[:REQUIRES_SKILL]-(o:Occupation) RETURN count(o)` | 49 beroepen |

Tip: in Neo4j Browser zet je een parameter met `:param uri => "http://data.europa.eu/esco/skill/ccd0a1d9-afda-43d9-b901-96344886e14d"`. Dan kun je de queries uit de services letterlijk plakken (vul `$limit` en de andere parameters op dezelfde manier in).

---

## 10. Docker en CI, uitgelegd

**Vier begrippen**
- **Image:** een pakket met alles om een programma te draaien (besturingssysteem-laag, Python of Node, de code). Wordt gebouwd uit een `Dockerfile`, of gedownload (`neo4j:5.26.33-community`).
- **Container:** een draaiende image. Je kunt hem stoppen en weggooien; wat erin geschreven werd, is dan weg.
- **Volume:** opslag buiten de container. Daarom overleeft de data van Neo4j en PostgreSQL een `docker compose down`; alleen `down -v` gooit ze weg.
- **Netwerk:** Compose zet alle services in één netwerk, waarin de **servicenaam de hostnaam** is. De API verbindt met `bolt://neo4j:7687`, nginx met `http://api:8000`. Vanaf je eigen pc gebruik je `localhost` en de gepubliceerde poorten.

**`docker-compose.yml`: vijf services**

| Service | Image | Poort op je pc | Belangrijk |
|---|---|---|---|
| `neo4j` | `neo4j:5.26.33-community` (vastgezet) | 7474 (browser), 7687 (Bolt) | Volume `neo4j_data`; heap 512 MB–1 GB; health check op de HTTP-poort |
| `neo4j-test` | dezelfde | 7688 | Profiel `test`: start niet met een gewone `up`. Geen volume: de tests laden hun testgraaf zelf |
| `postgres` | `postgres:16-alpine` (niet vastgezet) | 5432 | Alleen voor de benchmark; health check `pg_isready` |
| `api` | eigen build uit `backend/` | 8000 | `depends_on: neo4j` met `condition: service_healthy`; `restart: on-failure` |
| `frontend` | eigen build, context = de root van de repo | 3000 (→ 80 in de container) | nginx; de context is de root omdat de tab Benchmark `benchmark/results/` meebouwt |

**De twee Dockerfiles: multi-stage**
- **Backend:** stage 1 (`python:3.12-slim`) leest met `tomllib` de runtime-dependencies uit `pyproject.toml` en installeert ze. Stage 2 kopieert alleen de geïnstalleerde pakketten en `app/`, en draait als gewone gebruiker (`appuser`), niet als root. Geen pytest of ruff in de image.
- **Frontend:** stage 1 (`node:20.17.0-alpine`) doet `npm ci` en `npm run build`. Stage 2 (`nginx:1.27.5-alpine`) krijgt alleen de gebouwde bestanden: Node zit niet in de eindimage (74,5 MB).
- **Layer-cache:** eerst alleen `pyproject.toml` of `package.json` + `package-lock.json` kopiëren en installeren, pas daarna de code. Verander je alleen code, dan hergebruikt Docker de installatielaag.
- **`.dockerignore`** in de root werkt met een allow-list: alleen `frontend/` en `benchmark/results/` gaan naar de build, dus geen data of `node_modules` van je pc.

**nginx in de frontend-container**: serveert de gebouwde app, en stuurt alles onder `/api/` door naar `http://api:8000`. `try_files … /index.html` vangt onbekende paden op. De `resolver 127.0.0.11` zorgt dat nginx het adres van `api` opnieuw opzoekt (zie de vraag in §4).

**CI: `.github/workflows/ci.yml`**
- **Wanneer:** bij elke push en elke pull request naar `main`. Twee jobs draaien naast elkaar op een schone Ubuntu-machine van GitHub.
- **Job `backend-ci`:**
  1. een **service container** `neo4j:5.26.33-community` (wachtwoord `testpassword`); GitHub wacht op zijn health check;
  2. Python 3.12, en `pip install -e ".[dev]"`: dezelfde vastgezette versies als de image, plus pytest en ruff;
  3. `ruff check` en `ruff format --check` voor `app/`, `tests/` en `scripts/`;
  4. `pytest --cov=app --cov-fail-under=80`: 125 passed, 16 skipped (de ESCO-tests vinden alleen de testgraaf en slaan zichzelf over).
- **Job `frontend-ci`:** Node 20.17.0, `npm ci` (exact uit `package-lock.json`), ESLint, Prettier, TypeScript, Vitest (42 tests) en de productiebuild.
- **Faalt één stap, dan is de job rood** en zie je in het tabblad Actions welke stap en waarom.
- **Niet in CI:** de Docker-images bouwen, deployen, en de ESCO-datatests (zie de vraag in §4).

**Commando's die je moet kunnen uitleggen**

| Commando | Wat het doet |
|---|---|
| `docker compose up -d --build` | Eigen images (opnieuw) bouwen en alles op de achtergrond starten |
| `docker compose up -d --build api` | Alleen de API herbouwen en herstarten |
| `docker compose ps` / `logs -f api` | Wat draait er, en de logs van de API volgen |
| `docker compose stop neo4j` / `start neo4j` | Eén service stoppen of starten (de foutdemo, stap 15) |
| `docker compose down` / `down -v` | Alles stoppen; met `-v` ook de data weggooien |
| `docker compose --profile test up -d neo4j-test` | De test-Neo4j starten (poort 7688) |
| `python scripts/demo_setup.py` | Alles starten, wachten, importeren als Neo4j leeg is, controleren, browser openen |

---

## 11. Spiekbriefje (1 pagina)

**In één zin:** ESCO v1.2.1 in Neo4j, een FastAPI-API voor verwante skills, skill gap en leerpad, een React-frontend, en een eerlijke benchmark tegen PostgreSQL.

**Tien getallen**

| | |
|---|---|
| Beroepen / skills | 3.039 / 13.939 |
| Knopen / relaties | 18.237 / 156.336 |
| REQUIRES_SKILL | 126.051 |
| Skills met een ESCO-relatie | 40,5% → met co-occurrence 71,0% |
| Drempels co-occurrence | ≥ 2 gedeelde beroepen, Jaccard ≥ 0,2 |
| Benchmark warm | Neo4j wint 1 van 15 (co-occurrence groot, 1,24×); PostgreSQL 14 |
| Vaste kost per query | Neo4j `execute_query` 4,45 ms, `session.run` 2,68 ms, PostgreSQL 1,12 ms |
| Neo4j koude start | 0,2–1,7 s |
| Tests | 141 backend (97% coverage), 42 frontend |
| ADR's | 15 |

**Endpoints** (`/api/v1/...`): `skills/search`, `skills/{uri}/related?source=esco|cooccurrence|both&depth=1..4`, `skills/{uri}/neighbourhood`, `occupations/search`, `POST skill-gap`, `POST learning-path`, `health`.

**Drie keuzes in één adem**
- Neo4j: om de expressiviteit (6–11 tegenover 24–29 regels) en de co-occurrence-workload, niet om snelheid in het algemeen.
- Co-occurrence bij de query: de database blijft 100% ESCO; vooraf berekenen als de latency een probleem wordt.
- Leerpad in tiers (ESCO ≤ 2 hops → co-occurrence → none): hops en Jaccard zijn andere eenheden, dus geen gemengde score.

**Drie zwakke punten die ik zelf noem:** dunne ESCO-graaf; een benchmark op één laptop met één client; drempels en leerpad niet gevalideerd met gebruikers.

**Demo in vier stappen:** Python in Graph Explorer → software developer + Python in Skill Gap → Generate learning path → Benchmark Results. Swagger alleen voor de 422 en de 404.

**Afsluiter:** "Neo4j wint alleen waar het werk groeit; op de dunne traversals wint PostgreSQL. Zo heb ik het ook opgeschreven."

---

## Niet onderbouwd door de repo: zelf voorbereiden
- Wat TechWolf precies doet en hoe het dit soort data gebruikt.
- Swagger UI (demostappen 17–18) is nooit in een browser getest, alleen met curl.
- Je antwoorden op de vragen bij Phase 12: je pitch uit het hoofd, wat je het belangrijkste vond om te leren, en wat je anders zou doen (§4 geeft een basis, maar het moeten jouw woorden zijn).
