# CLAUDE.md — Out of the Bubble

> Contesto di progetto per Claude Code. Leggilo prima di ogni sessione.

## Come lavorare con me

- **Lingua:** parla con me in **italiano**. Codice, commenti, docstring, commit, README e testi dell'interfaccia vanno in **inglese** (il progetto è pensato per un pubblico internazionale e per il mio portfolio).
- **Obiettivo doppio:** costruire un prodotto davvero utile **e** imparare. Sto sviluppando competenze su Databricks, PySpark, dbt, BigQuery e Python "di produzione". Quando introduci un concetto nuovo (Delta Lake, ALS, medallion, test dbt…), spiegalo in 2–3 righe e motiva la scelta.
- **Passi piccoli e verificabili:** una fase alla volta. Proponi il piano prima di modifiche ampie, poi implementa, testa e riassumi cosa è cambiato.
- **Solo strumenti gratuiti:** non introdurre servizi a pagamento né dipendenze che richiedano carta di credito senza chiedermelo.
- **Niente segreti nel repo:** chiavi API e token solo in `.env` (in `.gitignore`) o nei GitHub Secrets. Fornisci sempre un `.env.example`.
- Se qualcosa non è verificato (limiti di un servizio, formato di un dump, endpoint di un'API), **controlla la documentazione ufficiale** o dimmelo, invece di indovinare.

---

## Il prodotto

**Out of the Bubble** aiuta chi ascolta molta musica a scoprire artisti poco conosciuti, uscendo dalla propria bolla in modo controllato e spiegato.

### Il problema
Gli algoritmi di raccomandazione tendono a favorire gli artisti popolari (bias di popolarità) e non spiegano perché suggeriscono qualcosa. Chi vuole davvero esplorare non ha strumenti con manopole e trasparenza.

### Utente target
Ascoltatori appassionati che sentono di ascoltare "sempre le stesse cose" e vogliono scoprire artisti di nicchia legati ai propri gusti. Indipendenti da qualunque servizio di streaming.

### Cosa lo rende unico (la combinazione, non i singoli pezzi)
1. **Aperto a chiunque in 30 secondi:** nessun account, poche domande precise.
2. **Manopola della notorietà:** l'utente sceglie quanto sconosciuti devono essere gli artisti.
3. **Il ponte spiegato:** ogni suggerimento mostra il percorso dai suoi artisti a quello nuovo.
4. **Misura se la scoperta dura:** per chi collega la cronologia, verifichiamo dopo 4 settimane se l'artista è entrato davvero nei suoi ascolti.

### Concorrenti noti (per non reinventare la ruota)
ListenBrainz Weekly Exploration / LB Radio (motore Troi), Discover Weekly, Gnoosic, Music-Map, Every Noise at Once (fermo dal 2023), Localify, Obscurify. Nessuno combina i quattro punti sopra.

---

## Flusso utente (MVP)

**Schermata 1 — Domande**
1. *Scegli 3–5 artisti che ami* — autocompletamento su un indice locale di artisti (MBID MusicBrainz). Obbligatoria.
2. *Quanto vuoi allontanarti?* — `near` (*played by the same fans*: pubblico in comune diretto) / `sideways` (*via an artist their fans love*: un artista intermedio) / `far` (*a longer chain of fans*: due intermedi). Obbligatoria. Le descrizioni parlano di pubblico condiviso, non di suono o di generi: NPMI misura solo il co-ascolto (10/12/2026; prima "same sound world" / "neighbouring genres" promettevano una vicinanza sonora che il modello non misura).
3. *Quanto devono essere sconosciuti?* — `less_known` / `niche` / `hidden_gems`. Obbligatoria.
4. *Facoltativa:* username **Last.fm** o **ListenBrainz** → abilita l'esclusione degli artisti già noti e il riepilogo dopo 4 settimane.

**Schermata 2 — Risultati:** 8 artisti. Per ciascuno: genere e numero indicativo di ascoltatori, **ponte** (seed → artista intermedio → suggerito) con spiegazione di una riga, link di ascolto (URL di ricerca Spotify / YouTube / Bandcamp, **nessuna API**), feedback (👍 *Like* / 👎 *Not for me* / 🙃 *Already knew it*), pulsante *More like this*.

**Schermata 3 — Riepilogo dopo 4 settimane** (solo per chi ha dato lo username): imbuto suggeriti → provati → adottati → ancora ascoltati, con lo stato di ogni artista.

**Rimandati a una fase successiva (NON nell'MVP):** email mensile con nuove raccomandazioni, pagina "Gestisci preferenze", pagina pubblica dei KPI, caricamento dell'export GDPR di Spotify.

---

## Vincoli importanti

- **Niente API Spotify.** Dal 27/11/2024 le nuove app non possono più usare recommendations, audio features, audio analysis e related artists. Dal 2025–2026 la modalità sviluppatore è limitata a pochissimi utenti e l'accesso esteso è riservato alle aziende con un numero molto alto di utenti attivi. Per Spotify usiamo **solo link di ricerca**.
- **Databricks Free Edition:** solo compute serverless, accesso a internet in uscita limitato, un solo SQL warehouse 2X-Small, massimo 5 task di job in parallelo, **solo uso non commerciale**. Lavoriamo su 12–24 mesi di dati, non sull'intera storia.
- **Last.fm API:** gratuita per uso non commerciale (chiave API necessaria); per l'uso commerciale serve un accordo.
- **BigQuery sandbox:** 10 GiB di storage **per tutta la vita dell'account** (cancellare non restituisce quota), 1 TiB di query al mese, tabelle che **scadono dopo 60 giorni**, niente DML né streaming. Ogni byte caricato consuma la quota, anche se poi la tabella viene cancellata o scade. Quindi ci carichiamo **solo tabelle derivate piccole**, meno di 0,5 GiB per caricamento, e le ricarichiamo quando servono davvero, non a ogni dump. La tabella utente × artista completa (circa 4–8 GiB stimati) **non va in BigQuery**. Facciamo sempre un *dry run* prima delle query pesanti. Il dataset pubblico `listenbrainz.listenbrainz.listen` non è più alimentato da agosto 2020 (PR #995 "Remove BigQuery!"): non usarlo come sorgente.
- **Dump ListenBrainz (verificato a novembre 2026):** il dump Spark completo è un `.tar` non compresso da circa 245 GiB con circa 1.570 file Parquet. Non è descritto dalla documentazione ufficiale: questi fatti li abbiamo osservati sui dati. I file sono **tranche cronologiche consecutive**, ordinate per `listened_at` crescente, da circa 2,15 milioni di ascolti ciascuna. Quindi si scaricano con richieste HTTP Range **solo i file del periodo scelto**: 12 mesi ≈ 39 GB, 24 mesi ≈ 70 GB, misurati sul dump del 15/11/2026. Poiché l'ordinamento non è documentato, l'estrattore lo verifica su ogni file e si ferma se cambia. I dump completi escono il 1° e il 15° del mese e il server conserva solo gli ultimi due. Licenza CC0.
- **MusicBrainz API:** rate limit basso (circa 1 richiesta/secondo, con User-Agent identificativo). Per l'autocompletamento usiamo un **indice locale precalcolato**.
- **Privacy (GDPR):** salva il minimo indispensabile. Sessioni ed eventi legati a un id anonimo. Lo username (facoltativo) è l'unico dato personale nell'MVP.

---

## Architettura

Flusso: **dump ListenBrainz/MusicBrainz → estrattore DuckDB (download selettivo + aggregazione) → Parquet aggregato (fonte di verità) → Databricks (bronze/silver/gold, modello, valutazione) → dbt (tabelle finali testate) → Parquet su Hugging Face → app Streamlit con DuckDB**. In parallelo, il Parquet aggregato viene copiato in **BigQuery solo per l'EDA in SQL**. Aggiornamento ogni 2 settimane (Databricks Jobs + GitHub Actions).

**Fonte di verità:** i Parquet prodotti dall'estrattore (`user_artist_listens`, `user_activity`). BigQuery contiene solo **tabelle derivate** da questi file (`artist_stats`, `user_activity`, un campione del 5% degli utenti), rigenerabili in qualsiasi momento con uno script. Nessun passaggio della pipeline legge da BigQuery.

| # | Livello | Strumento | Ruolo |
|---|---|---|---|
| 1 | Sorgenti | Dump ListenBrainz (formato Spark, ultimi 12–24 mesi), dati MusicBrainz | Ascolti (CC0) e anagrafica artisti (MBID, tag, generi, paese, relazioni). Chiave di join: `artist_mbid` (dalla colonna `artist_credit_mbids` del dump). Si scartano gli ascolti non associati a un MBID. |
| 2 | Estrazione e aggregazione | Python + **DuckDB** in locale (`jobs/`), poi in GitHub Actions | Indicizza il tar remoto, trova con una ricerca binaria il primo file del periodo, scarica i Parquet uno alla volta con richieste Range, verifica l'ordinamento, aggrega in `user_id, artist_mbid, plays, first_listen, last_listen` e cancella il file grezzo. Produce il **Parquet aggregato (fonte di verità)**, `user_activity` (una riga per utente: ascolti, giorni attivi, massimo di ascolti in un giorno, ascolti a meno di 30 s dal precedente, per il filtro bot) e un report di copertura (ascolti totali, con MBID, scartati). |
| 3 | Esplorazione | BigQuery (sandbox gratuita) + `google-cloud-bigquery` | **Solo EDA in SQL** su tabelle derivate piccole: `artist_stats` (una riga per artista), `user_activity`, un campione del 5% degli utenti (scelto con `hash(user_id)`, quindi deterministico) e i metadati degli artisti. Le genera `jobs/build_eda_tables.py` (DuckDB) e le carica `jobs/load_bigquery.py`, che stampa i byte logici prima di caricare. Nessuna aggregazione dei dati grezzi qui. |
| 4 | Elaborazione | Databricks Free Edition: PySpark, Delta Lake, Unity Catalog Volumes | Medallion: **bronze** (il Parquet aggregato così com'è), **silver** (pulizia: bot **segnalati con `is_bot`, non cancellati**; artisti con meno di 20 ascoltatori; join MusicBrainz), **gold** (`artist_popularity`, `user_artist_matrix`). |
| 5 | Modello | PySpark + MLlib **ALS** (feedback implicito) + **MLflow** | Baseline di co-ascolto (NPMI) vs ALS. Pesi `ln(1 + plays)`. Vicini top 100 per artista. Ponti: artista intermedio B che massimizza sim(S,B)·sim(B,C). Backtest temporale. **Nell'MVP i vicini sono quelli NPMI** (vedi le decisioni della Fase 3); gli embedding di ALS servono alla diversificazione MMR. |
| 6 | Trasformazioni | **dbt Core** + `dbt-databricks` | Modelli SQL silver → gold, test (`unique`, `not_null`, `accepted_values`, test personalizzati), `dbt docs`. Il ML resta in Python. |
| 7 | Orchestrazione | **Databricks Jobs** + **GitHub Actions** | GHA: estrattore DuckDB sul nuovo dump → upload del Parquet aggregato nel Volume → avvio del job via API (e ricarica opzionale della copia in BigQuery); CI con pytest. Job: bronze → silver → `dbt build` → modello → valutazione → export. |
| 8 | Serving | Parquet su un **dataset Hugging Face** + **DuckDB** | `artist_neighbors`, `artist_popularity`, `artist_index`. L'app non chiama mai Databricks. |
| 9 | App | **Streamlit Community Cloud** | UI del flusso; `recommend()` in Python puro e testato; feedback salvato in **Neon Postgres** (piano gratuito). |
| 10 | API live | API ListenBrainz (senza autenticazione), API Last.fm (chiave) | Esclude gli artisti già ascoltati; ciclo chiuso dopo 4 settimane (script programmato in GHA). |
| 11 | Qualità | GitHub, pytest, ruff, GitHub Actions | Repo pubblico, test, CI, README orientato al prodotto. |

### Logica di raccomandazione (`recommend()`)
1. Candidati = vicini degli artisti di partenza secondo la distanza scelta: `near` = vicini diretti; `sideways` = un passaggio intermedio; `far` = due passaggi, purché la catena resti solida (soglia minima di similarità).
2. Filtro per fascia di popolarità, con le soglie decise dall'EDA (vedi sotto).
3. Esclusione degli artisti di partenza e, se c'è lo username, di quelli già ascoltati.
4. Punteggio = aggregazione delle similarità verso i vari artisti di partenza.
5. Diversificazione (es. MMR) per evitare 8 artisti dello stesso micro-genere.
6. Spiegazione del ponte generata dai dati (artista di partenza, artista intermedio, similarità).
7. Funzione **deterministica** a parità di input (seed fisso), facile da testare.

### Decisioni dell'EDA (Fase 1, approvate il 30/11/2026)
Fonte: `exploration/01_phase1_eda.ipynb`, dump del 15/11/2026, 24 mesi, 89.478 utenti, 938.997 artisti.

- **Fasce di notorietà**, intese come fasce separate tra cui l'utente sceglie. Si contano gli **ascoltatori distinti** in 24 mesi, calcolati senza i bot, **mai gli ascolti**:

  | fascia | ascoltatori | artisti (prima del filtro bot) |
  |---|---|---:|
  | mainstream, mai suggerito | ≥ 2.000 | 3.300 (dopo il filtro bot) |
  | `less_known` | 200–1.999 | 35.864 (dopo il filtro bot) |
  | `niche` | 50–199 | ~68.000 |
  | `hidden_gems` | 20–49 | ~81.000 |
  | escluso | < 20 | ~750.000 (similarità non affidabili) |

  **Soglia del mainstream alzata da 1.000 a 3.000 il 12/12/2026** (`tier_mainstream_min`; prima `less_known` era 200–999 e il mainstream ~7.800 artisti dopo il filtro bot). Motivo: i top 100 vicini degli artisti molto famosi sono quasi tutti sopra i 1.000 ascoltatori, quindi *Near · Less known* dava quasi nulla (Bob Dylan + Bruce Springsteen + Radiohead: 1 artista, John Hiatt). Su 39 combinazioni di artisti famosi *Near · Less known* passa da 18 liste piene e 9 vuote a 34 piene e 0 vuote; le altre risposte non cambiano. I vicini non dipendono dalle fasce (`neighbors_pmi` legge `user_artist_matrix`, filtrata solo per bot e `min_listeners`): si sono rifatti solo `dbt build --select artist_popularity`, l'export e la pubblicazione. **Backtest NPMI rifatto con le soglie nuove** (`split.py` + `neighbors_pmi.py`, run MLflow `pmi_u250_c3_xrel` del 12/12/2026): hit rate@8 0,388 su `less_known` (0,339 con le soglie vecchie: la fascia ora contiene artisti più ascoltati, quindi più facili da indovinare; i numeri non sono confrontabili), 0,181 su `niche`, 0,083 su `hidden_gems` (campione di utenti di valutazione rifatto); i più popolari arrivano a 0,033 su `less_known`. **Feedback su Neon:** `data_snapshot` = `hf:275c2078` con le soglie vecchie, `hf:df895e6a` con il mainstream da 3.000, `hf:c25d940a` e successivi con quello da 2.000.

  **Soglia del mainstream riportata a 2.000 il 14/12/2026** (`less_known` 200–1.999): con i legami al contrario `near` non dipende più da una fascia `less_known` larga, e 3.000 metteva tra i "meno noti" artisti molto conosciuti. 1.409 artisti passano al mainstream; suggeribili 181.755. Didascalia della fascia: *below the big names* (prima *known in their scene*). **Nome nell'interfaccia dal 14/12/2026: *Less obvious*** (didascalia *beyond the usual picks*, prima *beyond the obvious picks*, *not the usual suspects*; note "less obvious artist(s)"); il nome interno resta `less_known` e la soglia non cambia. Motivo: molti artisti della fascia sono famosi fuori da ListenBrainz, quindi "less known" era falso per loro. Rifatti `dbt build --select artist_popularity`, l'export, la pubblicazione (smoke test superato) e il backtest NPMI (run `pmi_u250_c3_xrel` del 14/12/2026, split rifatto): hit rate@8 **0,368** su `less_known`, 0,181 su `niche`, 0,083 su `hidden_gems`; i più popolari 0,019 su `less_known`. Bob Dylan + Bruce Springsteen + Radiohead in *Near · Less known* dà ancora 8 artisti (Elvis Costello & The Attractions, John Hiatt, Townes Van Zandt…). Audit rifatto (379 gruppi × 9 risposte = 3.411 casi, seed 7): 3.100 liste da 8, 215 da 1–7, 96 vuote (9 di artisti isolati), contro 3.115 / 205 / 91 con il mainstream da 3.000; famosi in *Near · Less known* 141 pieni su 159 (erano 151), *Niche* e *Hidden gems* invariati (109, 86); nessun artista in due distanze. Audit di `near` (1.857 casi, seed 23): nessuna violazione; *Less known* 572 pieni su 619.

  Le soglie sono numeri assoluti, legati a circa 89.000 utenti. Se la base di utenti cresce molto vanno riscalate, per esempio come quota degli utenti attivi. Nell'app il numero di ascoltatori si mostra come indicativo: gli utenti di ListenBrainz non sono un campione rappresentativo della popolazione.
- **Bot:** `is_bot` vale vero se `listens / active_days > 300` oppure se `share_rapid > 0.5` con almeno 100 ascolti. Segnala circa 1.380 utenti (1,5%), che producono circa il 28% degli ascolti. Il picco di un singolo giorno da solo non basta: chi ha un giorno sopra i 1.000 ascolti ma una media normale ha probabilmente importato la cronologia, e si tiene. **I bot si conservano** nel silver con il flag: sono esclusi dal modello e dal conteggio degli ascoltatori, ma restano disponibili per analisi future.
- **Ascolti molto squilibrati:** BTS da solo raccoglie il 10,5% di tutti gli ascolti, e i membri solisti occupano quasi tutto il resto della top 10. Dal 91% al 98% di questi ascolti viene da bot, le "streaming farm" dei fan del K-pop. Le soglie si basano quindi solo sugli ascoltatori, e il peso `log(1 + plays)` è obbligatorio. Nel silver si può valutare anche un tetto agli ascolti per coppia utente × artista.
- **Generi nella coda lunga:** solo il 24,5% degli `hidden_gems` e il 34,5% dei `niche` hanno un genere su MusicBrainz. L'etichetta di genere mostrata nell'app va dedotta dai vicini quando manca, e la diversificazione (MMR) usa gli embedding, non i generi. *Misura del 12/12/2026:* il genere dedotto dai primi 10 vicini (voto pesato per similarità) coincide con quello di MusicBrainz nel 41–52% dei casi con regole larghe e nel 70% con regole strette (≥ 40% del peso, ≥ 3 vicini d'accordo), che però coprono solo il 12% degli artisti senza genere: **non adottato**, l'app mostra il paese; senza genere né paese (10% di *Less obvious*, 20% di *Niche*, 25% di *Hidden gems*) la riga sotto il nome resta vuota (dal 14/12/2026; prima mostrava la didascalia della fascia, che fuori dalla schermata 1 non si capiva).
- **Copertura:** l'85,1% degli ascolti ha un `artist_mbid`.

---

## Metriche

**Offline (backtest):** recall@k e precision@k sugli artisti *nuovi per l'utente* e sotto la soglia di popolarità; novità; copertura del catalogo; popolarità media dei suggerimenti (bias di popolarità). Sempre ALS **contro** la baseline.

**Online (prodotto):**
- **Attivazione:** % di sessioni con domande completate e almeno un clic su un artista
- **Novità:** % di "Already knew it" (più bassa = meglio)
- **Gradimento:** rapporto 👍/👎, diviso per distanza e notorietà
- **Tasso di scoperta riuscita** (*North Star*): % di artisti suggeriti ancora ascoltati dopo 4 settimane (solo utenti con cronologia collegata)
- **Uplift causale:** per ogni utente con cronologia, alcuni candidati validi **non vengono mostrati** (gruppo di controllo); si confronta il loro tasso di adozione spontanea con quello degli artisti mostrati

Imbuto per artista: **provato** (≥1 ascolto) → **adottato** (ascoltato in ≥2–3 giorni diversi) → **scoperta riuscita** (ancora ascoltato dopo 4 settimane).

---

## Struttura del repository

```
out-of-the-bubble/
├── CLAUDE.md
├── README.md                 # problema → utente → demo → architettura → risultati
├── .env.example
├── pyproject.toml            # dipendenze, ruff, pytest
├── exploration/              # query BigQuery + notebook EDA
├── pipelines/                # notebook/script Databricks (bronze, silver, model, export)
├── dbt/                      # progetto dbt (models/, tests/, macros/)
├── app/                      # Streamlit (UI) + core/ (recommend, bridges, data access)
├── jobs/                     # script programmati (estrazione DuckDB, caricamento BigQuery, outcome a 4 settimane)
├── tests/                    # pytest
└── .github/workflows/        # CI + pipeline programmata
```

Convenzioni: Python 3.11+, type hints, ruff per lint e formattazione, funzioni pure nel `core/` dell'app (niente Streamlit dentro la logica), nomi tabelle in `snake_case`, modelli dbt con prefissi `stg_` / `int_` / tabelle finali senza prefisso.

---

## Roadmap (ordine di lavoro)

**Fase 0 — Setup**
Repo, `pyproject.toml`, ruff, pytest, CI di base, `.env.example`. Account: Google Cloud (sandbox BigQuery), Databricks Free Edition, Hugging Face, Neon, Last.fm API.
✅ *Fatto quando:* la CI passa su un test vuoto.

**Fase 1 — Estrazione (DuckDB) ed esplorazione (BigQuery)**
1. **Estrazione:** `jobs/extract_listens.py`, testato prima su 2–3 file e poi su tutto il periodo. Produce il Parquet aggregato `user_id, artist_mbid, plays, first_listen, last_listen` (fonte di verità), `user_activity` e il report di copertura.
2. **Tabelle derivate e caricamento:** `jobs/build_eda_tables.py` crea con DuckDB `artist_stats` e il campione del 5% degli utenti. `jobs/load_bigquery.py` carica in BigQuery queste tabelle, `user_activity` e i metadati degli artisti, sostituendo quelle esistenti. Ricaricare solo quando serve, perché ogni caricamento consuma la quota a vita della sandbox.
3. **EDA in SQL su BigQuery**, con numeri reali per rispondere a:
   - quanti artisti hanno ≥20–30 ascoltatori distinti?
   - com'è distribuita la popolarità, cioè dove mettere le soglie `less_known` / `niche` / `hidden_gems`?
   - quanti utenti hanno un comportamento da bot?
   - che percentuale di ascolti ha un `artist_mbid`? Questa si calcola nell'estrattore, perché l'aggregato contiene solo ascolti con MBID.

✅ *Fatto quando:* i Parquet dell'estrattore esistono, le tabelle derivate sono caricate in BigQuery e c'è un notebook EDA con grafici e le soglie proposte, motivate. **Completata il 30/11/2026.** Le tabelle in BigQuery scadono il 28/01/2027 e si ricaricano con `jobs/load_bigquery.py --yes`.

**Fase 2 — Pipeline (Databricks + dbt)**
Bronze → silver → gold, test dbt verdi, `dbt docs` generato.
✅ *Fatto quando:* le tabelle gold esistono e i test passano. **Completata il 30/11/2026.** I passaggi e i comandi:
1. `jobs/upload_to_volume.py --snapshot <AAAAMMGG>_24m` carica i file nel Volume `workspace.out_of_the_bubble.landing/<snapshot>/`.
2. `jobs/run_databricks.py pipelines/bronze.py -- --snapshot …` crea, con un job serverless in PySpark, lo schema `out_of_the_bubble_bronze`.
3. `dbt build --project-dir dbt --profiles-dir dbt` crea gli schemi `out_of_the_bubble_silver` (viste `stg_*`, `int_users` con `is_bot`, `int_artist_listeners`) e `out_of_the_bubble_gold` (`artist_popularity` con `tier` e `is_recommendable`, `user_artist_matrix` con `weight = ln(1 + plays)`).

Le soglie sono nelle `vars` di `dbt/dbt_project.yml`. Risultato: 177.230 artisti suggeribili (183.164 dal 12/12/2026 con `less_known` fino a 2.999; 181.755 dal 14/12/2026, fino a 1.999); la matrice ha 43,5 milioni di coppie, 87.373 utenti e 185.055 artisti.

**Fase 3 — Modello e valutazione**
Baseline PMI, ALS, vicini, ponti, backtest con le metriche offline su MLflow.
✅ *Fatto quando:* c'è un confronto documentato ALS vs baseline e le tabelle `artist_neighbors` esportate. **Completata il 02/12/2026**, con il confronto in `exploration/02_phase3_model_comparison.ipynb`.

*Decisioni della Fase 3 (approvate il 02/12/2026):*
- **Protocollo:**
  - split temporale al 15/08/2026: le scoperte successive alla data fanno da test;
  - 5.000 utenti di valutazione;
  - i 5 artisti più ascoltati nel train come artisti di partenza;
  - solo le fasce suggeribili;
  - metriche con k = 8 e k = 50, per fascia.
  - Il codice è in `pipelines/common.py`, i run nell'esperimento MLflow `out_of_the_bubble_experiments`, i numeri in `workspace.out_of_the_bubble_ml.eval_results`.
- **Modello dell'MVP: NPMI.** Al massimo 250 artisti per utente, almeno 3 co-ascoltatori, top 100 vicini.
  - Hit rate@8: 0,342 su `less_known`, 0,191 su `niche`, 0,089 su `hidden_gems`.
  - ALS (rank 128, α = 1) arriva a 0,302 / 0,170 / 0,083; i più popolari a 0,012 / 0,001 / 0.
  - Si costruisce con `pipelines/neighbors_pmi.py --full` su tutti i 24 mesi e finisce in `out_of_the_bubble_gold.artist_neighbors` (11,3 milioni di righe, 158.000 artisti).
- **ALS:** α = 1 è il migliore (0,25, 10 e 40 sono peggiori) e rank 128 è meglio di 64. Si tiene per gli embedding da usare nella MMR.
- **Problemi aperti:**
  - *Crediti condivisi:* un ascolto accreditato a più artisti rende "simili" per costruzione i membri di una band, gli ospiti e chi ha lavorato a una stessa colonna sonora. **Risolto in parte** il 02/12/2026 (vedi la Fase 4).
  - *Pesi del train:* includono anche gli ascolti dopo la data di taglio. Riguarda solo l'intensità degli artisti già noti.

**Fase 4 — Serving + app MVP**
Parquet su Hugging Face, `recommend()` testata, app Streamlit con le schermate 1–2, feedback su Neon, deploy.
✅ *Fatto quando:* l'app è online e utilizzabile da chiunque.

**Completata il 02/12/2026.** App online su https://out-of-the-bubble.streamlit.app, verificata su Chrome e Safari; i primi feedback sono arrivati su Neon.

*Dettagli e decisioni:*
- **Versioni bloccate su Community Cloud:**
  - Streamlit `<1.68`: la 1.68 usa `Iterator.prototype.toArray` e su Safari prima della 18.4 la pagina resta bianca;
  - pyarrow `<25`: dalla 25 può andare in crash con i thread di Streamlit (apache/arrow#50471).
- **Primo avvio a freddo:** scarica 74 MB da Hugging Face e costruisce l'indice, circa 30 secondi in locale, con un picco di RAM di circa 550 MB. I log mostrano ogni passaggio.
- **Dataset pubblico** [Eddeee/out-of-the-bubble-data](https://huggingface.co/datasets/Eddeee/out-of-the-bubble-data), circa 80 MB, licenza CC BY-NC-SA 3.0 per via dei generi di MusicBrainz.
  - Contiene solo tabelle a livello di artista: `artist_index`, `artist_popularity`, `artist_neighbors`, `artist_relations`, `artist_aliases` (117.747 alias, dati core CC0), con un `artist_id` intero e compatto.
  - Si genera con `pipelines/export_serving.py`, poi `jobs/publish_hf.py` controlla lo schema (che rifiuta le colonne di utenti), scrive la scheda del dataset e lo carica.
- **Neon:** una sola tabella `feedback` (`app/db/schema.sql`). Contiene un `session_id` UUID4 casuale, l'MBID, il feedback, la distanza, la fascia, la posizione e lo snapshot dei dati. Non contiene IP, user agent né username.
- **`app/core/recommend.py`:** funzione pura e deterministica.
  - Distanze: `near` = 1 passaggio, `sideways` = 2, `far` = 3. Ogni passaggio intermedio deve avere similarità ≥ 0,35, circa il 25° percentile delle similarità pubblicate; si seguono 30 vicini per ogni artista intermedio.
  - Il candidato non deve essere raggiungibile con meno passaggi.
  - Punteggio: somma, sugli artisti di partenza, del prodotto delle similarità lungo il percorso migliore.
  - **Quote per artista di partenza (08/12/2026):** gli 8 posti si dividono tra gli artisti scelti (3 + 3 + 2 con tre artisti; il posto in più a chi ha i candidati più forti). Un candidato appartiene all'artista da cui parte il suo percorso più forte. Ogni artista riempie la sua quota con MMR (ridondanza calcolata anche sugli artisti già scelti per gli altri); i posti che non riesce a riempire passano agli altri artisti scelti, **sempre alla stessa distanza** (dall'11/12/2026; prima cercava un passo più in là). I risultati sono alternati per artista di partenza. Prima, con Morricone, Enya ed Einaudi, in *Sideways · Niche* tutti gli 8 venivano da Einaudi.
  - Diversificazione MMR con λ = 0,7, calcolata sulla similarità tra vicini: sostituisce gli embedding finché ALS non viene esportato.
  - Spiegazione: il percorso reale, dall'artista di partenza che ha generato il suggerimento (10/12/2026). In `near` la scheda ha 2 nodi (*You picked* → *Suggested*), mai un ponte. In tutte le schede (2, 3 o 4 nodi) la linea finisce sul pallino rosso *Suggested*: `--oob-nodes` nello stile del percorso e `right: calc(100% / var(--oob-nodes) - 9px)` (11/12/2026, prima proseguiva fino al bordo senza arrivare a niente). Prima ancora `explain()` sostituiva il collegamento diretto con `best_bridge_from_seeds`, così `near` sembrava uguale a `sideways` e il ponte poteva partire da un altro artista scelto, contro le quote. `bridges.py` contiene solo `best_bridge`, usato dal notebook della Fase 3; `best_bridge_from_seeds` è stato tolto (10/12/2026) perché non lo usava più nessuno.
- **`app/core/data.py`:** vicini in memoria in formato CSR (circa 100 MB) e ricerca che ignora maiuscole, accenti e punteggiatura (MusicBrainz scrive "alt‐J" con il trattino Unicode U+2010), traslittera le lettere che Unicode non scompone e i simboli (ø → o, ł → l, æ → ae, & → and, $ → s), unisce le sigle ("R.E.M." → rem), tiene cercabili i nomi fatti solo di simboli ("!!!"), trova anche il cognome e le parti di parola ("dalla" → Lucio Dalla, "head" → Radiohead). Ordine: punteggio = qualità della corrispondenza (nome esatto, parola intera o inizio del nome, inizio di parola, interno) + log10 degli ascoltatori. Cerca anche negli alias di MusicBrainz (`artist_aliases`: "방탄소년단" → BTS, "Annie Clark" → St. Vincent, "Abel Tesfaye" → The Weeknd); una corrispondenza su un alias vale come un artista con 100 volte meno ascoltatori (`ALIAS_PENALTY = 2`), salvo l'alias esatto, e ogni artista compare una volta sola. "Saint Vincent" non è un alias su MusicBrainz. **Errori di battitura:** se ci sono meno di 6 risultati e nessun nome esatto, le parole di almeno 4 lettere vengono corrette con la distanza OSA di rapidfuzz (1 errore fino a 6 lettere, 2 da 7), preferendo le parole che compaiono nei nomi insieme alle altre parole della ricerca ("lucio dala" → Lucio Dalla); se tutte le parole sono sbagliate ma esistono come parole ("luccio dala": Natalie Di Luccio, Dala), un secondo giro usa come àncore anche le correzioni candidate; i risultati corretti valgono come un artista con circa 3 volte meno ascoltatori e mai come un nome esatto, solo come una parola intera (12/12/2026: "molchat" → "mocha", nome esatto di un artista con 82 ascoltatori, superava Molchat Doma). Il nome latino di un artista con nome in un altro alfabeto si cerca come un nome, senza penalità ("sakamoto" → 坂本龍一 prima delle sue collaborazioni). **Un solo carattere (12/12/2026):** trova solo i nomi di un carattere (92 artisti: X, V, M, +, @, 嵐, Ø), prima nessun risultato. Ricerca normale circa 15 ms, con correzione fino a circa 450 ms. Gli artisti senza nome su MusicBrainz sono esclusi.
- **App:** `app/streamlit_app.py`, tema in `.streamlit/config.toml`. Le dipendenze per Community Cloud sono in `app/requirements.txt`, generato da `uv.lock`, e la CI ne verifica l'allineamento. Esempio dei segreti in `.streamlit/secrets.toml.example`.
- **Filtro dei crediti condivisi** (02/12/2026):
  - `jobs/extract_artist_metadata.py` estrae anche `artist_relations`, cioè le relazioni artista–artista di MusicBrainz (dati core, CC0): 1,75 milioni di righe dal dump JSON del 28/11/2026; e `artist_aliases` (510.395 alias). Per ricaricare una sola tabella bronze: `pipelines/bronze.py -- --snapshot … --tables artist_aliases`.
  - dbt crea `int_same_project_pairs` (silver) con i tipi di relazione elencati in `same_project_relations` (membro, sottogruppo, fondatore, alias "is person", collaborazione, musicista di supporto), più i co-membri delle band fino a 15 membri. In tutto 1,57 milioni di coppie.
  - `neighbors_pmi.py` toglie queste coppie *prima* di scegliere i top 100 (`--keep-related` per la versione senza filtro). `recommend()` esclude inoltre i candidati collegati a un artista di partenza anche se raggiunti con più passaggi.
  - Effetto: riguarda lo 0,19% dei collegamenti e lo 0,77% dei primi 10 vicini. Nel backtest l'hit rate@8 passa da 0,342 a 0,339 (`less_known`), da 0,191 a 0,187 (`niche`) e da 0,089 a 0,086 (`hidden_gems`): sono spariti i successi banali.
  - **Limite:** gli ospiti su un singolo disco e chi lavora a una stessa colonna sonora non hanno relazioni in MusicBrainz (esempio: Air → Beth Hirsch). Per coprirli servirebbe contare nell'estrattore le coppie accreditate insieme sullo stesso ascolto (`artist_credit_mbids`).
- **"Show 8 more artists" (09/12/2026):** pulsante sotto le schede; `show_more()` dell'app richiama `recommend()` escludendo tutto ciò che la sessione ha già mostrato, numerazione continua (09, 10…), titolo "Your {n} artists". Meno di 8 nuovi = risposte esaurite: il pulsante sparisce e una riga lo dice. Con artisti molto ascoltati le pagine sono migliaia (circa 0,1–0,6 s l'una); con combinazioni di nicchia finiscono (Miles Davis + Coltrane + Bill Evans in *Far · Hidden gems*: 113 artisti). Le pagine lontane sono meno coerenti (catene ripetute, generi che si allontanano).
- **Link dell'artista intermedio (09/12/2026):** nel percorso il nome di ogni *Shared audience* è un `<details>` chiuso (nessuno script): un tocco apre Spotify, YouTube, Bandcamp e MusicBrainz sotto il nome, un altro lo chiude. La freccina resta legata all'ultima lettera (`oob-nowrap`), così non va mai a capo da sola ma una parola troppo larga per la colonna può andare a capo; i nomi hanno `overflow-wrap: anywhere` e sillabazione inglese (`lang='en'`, `hyphens: auto`). **Su telefono, con 4 nodi (`far`), il percorso è verticale (12/12/2026):** un nodo per riga, la linea scende da ogni pallino al successivo e finisce sul pallino rosso, nomi a tutta larghezza e alla dimensione normale. Prima, in 4 colonne da circa 77 px, la freccina finiva da sola sotto il 20% dei nomi intermedi ("Whitemary", misura su 1.800 nomi di 900 percorsi reali) e le parole lunghe perdevano l'ultima lettera ("Hilmarsso / n"); le varianti orizzontali provate spostavano solo il problema (lettere spezzate in 338 casi o freccine che toccano il nome accanto in 149). Ora 0 casi su 1.800. Desktop e percorsi a 2–3 nodi restano orizzontali. Link alti almeno 30 px per il tocco.
- **Nomi in altri alfabeti (11/12/2026):** per i nomi non latini (9.744 artisti; 8.975 con una forma latina) l'app mostra anche il nome latino, ricavato dal `sort_name` di MusicBrainz già pubblicato in `artist_index` ("Aoba, Ichiko" → "Ichiko Aoba", "Seatbelts, The" → "The Seatbelts"; nessuno se ha più di una virgola). Non si usano gli alias perché non hanno il flag "principale" e includono errori di battitura usati come *Search hint* ("Ryuichi Sakamamoto"). Funzione `data.latin_name()`, campo `ArtistInfo.latin_name`.
  - Dove compare: menu della ricerca ("高田みどり (Midori Takada, percussionist)"), riquadri degli artisti scelti, percorso e note ("青葉市子 (Ichiko Aoba)", `shown_name()` dell'app), riga sotto il titolo della scheda ("Ichiko Aoba · Contemporary folk · JP"). Il titolo della scheda resta il nome MusicBrainz.
  - Link: Spotify e Bandcamp cercano il nome latino (lì gli artisti sono elencati quasi sempre così); YouTube il nome MusicBrainz. Non verificato in automatico: Bandcamp mostra una pagina anti-bot.
- **Esempi nella ricerca (17/12/2026):** "Search an artist, e.g. Bob Dylan, Neil Young, Lucio Dalla" (Neil Young da solo dà 8 artisti in *Near · Less obvious*; prima Queen, che ne dava 0). Su telefono solo i primi due: il segnaposto vero diventa trasparente e `::after` disegna "…Bob Dylan, Neil Young" a 0,95rem finché il campo è vuoto (`:placeholder-shown`); a 360 px il campo è largo 328 px.
- **Generi con sigle (12/12/2026):** i generi di MusicBrainz sono minuscoli e `.capitalize()` dava "Edm", "R&b", "Uk garage"; `theme.genre_label()` rimette in maiuscolo le sigle note (`GENRE_ACRONYMS`: EDM, R&B, UK, IDM, MPB…), con la prima lettera maiuscola nella scheda e minuscola nel menu di ricerca.
- **Artisti speciali di MusicBrainz (12/12/2026):** Various Artists, [unknown], [anonymous], [traditional], [dialogue], [no artist], [theatre], [Disney] e gli altri dell'elenco ufficiale (12 MBID in `data.SPECIAL_PURPOSE_ARTISTS`, dalla pagina "Special purpose artist" di MusicBrainz) raccolgono ascolti ed erano nel grafo: [anonymous] e [dialogue] (`less_known`) potevano essere suggeriti, gli altri comparivano come tappe (in 216 casi costruiti intorno a loro, 56 apparizioni). L'app li scarta al caricamento, come gli artisti senza nome. Gli artisti veri con le parentesi quadre ([Alexandros], [IVY]) restano. **Nomi travestiti (12/12/2026):** 9 voci di MusicBrainz imitano un artista vero con caratteri invisibili (caratteri "tag" U+E0000–E007F o controlli di direzione: "Ca\U000e0031roline Po\U000e0031lachek", `niche`, sembrava identica a Caroline Polachek nella ricerca e poteva essere suggerita): `data.disguised()` le scarta al caricamento; i ZWJ delle emoji restano. Scartate anche le disambiguazioni uguali al nome (50, "Black Party (Black Party)"). `genre_label` divide anche sui trattini: "Hi-NRG", "C86". **Da fare al prossimo aggiornamento:** escluderli già in `neighbors_pmi.py`, perché assorbono co-ascolti anche nei vicini degli altri.
- **Dati attribuiti male (11/12/2026):** "Navigator (German(?) rapper)", DE, 28 ascoltatori, ha quasi solo vicini rapper italiani (59 su 79): riceve gli ascolti di un rapper italiano senza una voce propria su MusicBrainz. Non è un omonimo di un artista scelto, quindi `_Blocked` non lo copre; una regola automatica (paese diverso dai vicini) escluderebbe artisti veri. Il rimedio è correggere MusicBrainz: arriva con il prossimo aggiornamento.
- **Omonimi (09/12/2026):** MusicBrainz ha più artisti con lo stesso nome (un secondo "Aphex Twin", un "Nirvana" anni '60), e gli ascolti attribuiti a quello sbagliato li rendono vicini. `recommend()` non li usa come tappe né li suggerisce (`_Blocked`); i percorsi non passano mai per un omonimo di un artista scelto. Dal 12/12/2026 `_Blocked` include anche i progetti collegati agli artisti scelti (membri, alias…): prima 8 tappe su 240 casi passavano per un membro (Pixies → Black Francis → A.C. Newman) e 3 ricomparivano come stepping stones, cioè come suggerimenti che `recommend()` esclude.
- **Omonimi tra i suggerimenti (12/12/2026):** un candidato con il nome di un artista già mostrato nella sessione (o escluso) o di una tappa del suo stesso percorso non viene suggerito, e in una pagina c'è un solo artista per nome: prima comparivano "NAV → NAV" come percorso e due "Trigga" diversi tra pagina 1 e 2 (12 casi su 2 × 1.233).
- **Diversificazione:** due suggerimenti che passano dallo stesso intermediario sono considerati ridondanti (penalità 0,5), così gli 8 risultati non dipendono tutti da un solo ponte. In modalità `near` resta una possibile concentrazione su un solo artista di partenza.
- **Rifiniture del 04/12/2026:**
  - Niente numeri di ascoltatori nell'interfaccia (sono di ListenBrainz e non coincidono con Spotify): le fasce sono descritte a parole (*beyond the usual picks*, prima *beyond the obvious picks*, *not the usual suspects*, *below the big names* e *known in their scene* / *loved within their scene*, prima *a small, devoted following* / *still waiting to be found*, prima *barely discovered yet*; dal 14/12/2026 riprendono le frasi sopra i risultati).
  - Frasi per spiegare i collegamenti in `recommend.py`: 8 per i collegamenti diretti, 10 per i ponti, 8 per le catene. `variants()` le assegna per posizione nella lista (partendo da uno scarto che cambia a ogni ricerca), quindi gli 8 consigli hanno sempre 8 frasi diverse. Niente possessivi `'s` nei modelli ("The Decemberists's").
  - Schede delle opzioni tutte della stessa altezza e pulsanti di feedback larghi come i link; la frase di presentazione sta sotto il logo su una riga, bianca, dimensionata sulla larghezza del logo (unità `cqi`); sui telefoni va a capo.
  - Celle delle opzioni cliccabili ovunque: la descrizione (`stRadioCaption`) sta fuori dall'etichetta e sopra lo strato cliccabile, quindi ha `pointer-events: none`; verificato con 108 clic reali su una griglia di punti.
  - Testo di pulsanti, link e schede non selezionabile e con cursore a mano: un clic con un minimo trascinamento selezionava le parole invece di premere.
  - **Ogni distanza solo al suo numero di passi (11/12/2026):** `near` solo a 1 passo, `sideways` solo a 2, `far` solo a 3; `recommend()` non completa più le liste corte con artisti un passo più in là (prima Charli xcx + Caroline Polachek + SOPHIE in *Near · Niche* dava 3 artisti a 1 passo e 5 a 2 passi, 4 identici a *Sideways · Niche*: la manopola non si sentiva). Misura su 18 combinazioni × 3 fasce: `near` ha 0 artisti in 12 casi e 1–7 in 14 (artisti molto famosi: i loro vicini sono quasi tutti `mainstream`); `sideways` 1–7 in un solo caso (Beatles + Queen + ABBA, *Hidden gems*); `far` sempre 8 o più.
    - **Meno di 8:** titolo "Your N artists" ("Your 1 artist"), una riga che spiega il perché e gli artisti scelti senza risultati (`theme.shortfall_note()`: "Only 5 hidden gems are one step from your picks: their fans mostly play better-known names. Nothing one step from Radiohead or Massive Attack."), poi fino a due pulsanti "Try … →" (`alternatives()`, in ordine: stessa fascia una distanza più in là, o *Sideways* se si è già in `far`; stessa distanza una fascia più conosciuta; stessa fascia due distanze più in là; una distanza più in là e una fascia più conosciuta. L'app mostra le prime due con una lista piena; dal 12/12/2026 le ultime due evitano i vicoli ciechi come *Near · Hidden gems* con artisti molto famosi, dove le prime due danno 0), mostrati solo se quella ricerca dà 8 artisti. Il pulsante rifà la ricerca con quella scelta e aggiorna le risposte salvate. Niente "Show 8 more artists". Su telefono i pulsanti stanno uno per riga.
    - **Legami al contrario quando `near` è corto (12/12/2026):** ogni artista tiene solo i suoi 100 vicini, quindi quelli degli artisti famosi sono tutti famosi (Bob Dylan: 79 mainstream e 21 `less_known`), mentre migliaia di artisti di nicchia hanno Dylan tra i *propri* vicini. Se i vicini diretti danno meno di 8 artisti, `recommend(..., reverse_of=data.reverse_neighbors_of)` aggiunge, solo in `near` e per tutte le fasce, gli artisti che hanno un artista scelto tra i propri vicini con similarità ≥ 0,25 (`REVERSE_MIN_SIMILARITY`). Hanno legami più deboli, quindi vengono dopo i vicini diretti. **Co-ascoltatori minimi per fascia** (`REVERSE_MIN_CO_LISTENERS`, per la fascia dell'artista che tiene il legame): 10 per `less_known` e `niche`, 7 per `hidden_gems`, cioè soglie proporzionali al pubblico tipico della fascia (un hidden gem ha in tutto 20–49 ascoltatori: con 10 *Near · Hidden gems* per i famosi scendeva da 141 a 21 liste piene su 159, con 7 resta a 86). Ralph Molina (8 co-ascoltatori con Springsteen, `niche`) è escluso. `co_listeners` è caricato da `artist_neighbors` come uint8 con tetto a 255 (circa 11 MB). **Una distanza per artista:** `sideways` e `far` escludono sempre questi artisti (`_candidates(..., one_step_back)`), anche quando `near` non è corto, perché `near` li mostra comunque nelle pagine di "Show more" (prima Ralph Molina, Billy Talbot, Denise Dufort e Gray Connors comparivano sia in *Near* sia nella prima pagina di *Sideways*). `reverse_neighbors_of()` scorre l'array dei vicini (circa 10 ms ad artista). **Audit finale** (379 gruppi × 9 risposte = 3.411 casi, seed 7): 3.115 liste da 8 (2.939 senza legami al contrario), 205 da 1–7, 91 vuote (9 di artisti isolati); nessun artista in due distanze per gli stessi artisti scelti e la stessa fascia, nessun artista della prima pagina di *Sideways* a 1 passo né di *Far* entro 2 passi. Famosi (159 gruppi): *Near · Less known* 151 pieni (invariato), *Near · Niche* da 26 a 109, *Near · Hidden gems* da 13 a 86. Dylan + Springsteen + Radiohead in *Near · Niche*: 8 (era 0), nessuno da Radiohead (legami al contrario sotto 0,19). **Limite:** compaiono anche progetti degli artisti scelti che MusicBrainz non collega (The Sessions Band per Springsteen, The Rolling Thunder Revue per Dylan); da risolvere al prossimo aggiornamento con il conteggio nell'estrattore degli artisti accreditati insieme sullo stesso ascolto (`artist_credit_mbids`).
    - **Motivo di `near` corto (12/12/2026):** `recommend.near_reason()` sceglie la frase: *few* se gli artisti scelti hanno in media meno di 25 vicini (`FEW_NEIGHBORS`: "only a few artists share enough fans with them in our listening data"), altrimenti dove sta la maggioranza dei vicini (*better-known names* / *lesser-known names*). Prima diceva sempre "their fans mostly play better-known names", sbagliato per gli artisti con pochi vicini. Audit su 379 gruppi × 9 risposte = 3.411 casi: nei `near` corti il motivo è *better_known* in 418 casi, *few* in 31 e *lesser_known* in 2; nessun caso resta senza pulsante "Try" (escluse le 9 note sugli artisti isolati).
    - **Mai senza via d'uscita (12/12/2026):** se nessuna delle 4 alternative dà 8 artisti, i pulsanti "Try" propongono le due che ne danno di più, purché più di quelli già mostrati, e se nessuna delle 4 ne dà di più si cercano tutte le altre combinazioni (`full_alternatives(..., shown=)`). Con le fasce nuove l'audit aveva 12 casi su 1.233 senza pulsanti (MONO in *Far · Less known*: 5 artisti, e *Near · Niche* ne dà 8); ora 1, che mostra già il massimo.
    - **Zero:** titolo "No artists at this distance", la stessa riga e gli stessi pulsanti; niente schede, "Show 8 more" né stepping stones. **Artisti isolati (12/12/2026):** se nessuna delle 9 risposte dà un artista (5.434 artisti su 158.000 non portano a niente da soli: pochi fan in comune sopra la soglia 0,35), il motivo non è la distanza: titolo "No artists to suggest yet" e "Your picks share too few fans with other artists in our listening data: nothing at any distance or tier yet. To explore, try other artists." (`isolated` in `prepare_next()`, controllato solo con 0 risultati e nessun pulsante). Nel quarto controllo (3 × 1.233 casi) erano 45 casi, quasi tutti *More like this* su un artista poco collegato.
    - **Lista piena ma non da tutti gli artisti scelti (11/12/2026):** una riga nomina gli artisti scelti senza risultati (`theme.missing_note()`: "All from SOPHIE: no niche artist is one step from Charli xcx or Caroline Polachek. To include Charli xcx and Caroline Polachek, try:"; la chiusura nomina gli artisti invece di "it" / "them", dal 12/12/2026), con i pulsanti "Try …" solo per le alternative che danno risultati anche da quegli artisti (`full_alternatives(..., include=missing)`). Esempio: Charli xcx + Caroline Polachek + SOPHIE in *Near · Niche*.
    - **Artisti scelti "assorbiti" (11/12/2026):** un candidato appartiene all'artista scelto con cui ha più fan in comune, quindi un artista scelto può restare senza posti pur avendo vicini (Metallica in *Sideways · Niche* ha 10 candidati, tutti attribuiti a Slayer, Megadeth o Iron Maiden: 7 casi su 189 nel controllo). L'app non dice "nothing" per questi (`shared` in `run()`, verificato con `recommend([pick])`): "The niche artists two steps from Metallica share even more fans with your other picks." (anche in `shortfall_note`). **Dal 17/12/2026 ogni artista scelto che ha artisti a quella distanza e fascia è nella prima pagina:** in `recommend()` un artista scelto che non possiede nessun candidato reclama i suoi più forti (fino alla sua quota), mostrati con il suo percorso (`_candidates` restituisce anche i percorsi di ogni artista scelto); in `near`, se la pagina è piena ma manca un artista scelto, si aggiungono i legami al contrario solo di quell'artista. Controllo su 246 gruppi × 9 risposte = 2.214 casi (seed 11): artisti scelti esclusi pur avendo artisti da 160 a 19 (un solo candidato condiviso da due artisti scelti, artisti più vicini a un altro artista scelto, omonimi); liste piene (2.137) e vuote (15) invariate, la ricerca più lenta resta sotto 1,4 s. La nota `shared` resta per i casi rari.
    - **Controllo di coerenza (11/12/2026):** 21 gruppi di artisti × 9 risposte, con 899 pagine di "Show more" e un giro nel browser su desktop e telefono. Nessun problema su distanze esatte, fascia, ripetizioni, similarità, omonimi, numeri sui pulsanti, titoli, numerazione o impaginazione. Corretti tre testi: la frase sugli *stepping stones* compare solo se ce ne sono; "Try another distance or tier for more:" solo se seguono pulsanti; in `far` le tappe sono sotto *Near or Sideways* e gli stepping stones "a step or two closer".
    - **Terzo controllo (12/12/2026):** 137 gruppi di 13 tipi (famosi, coerenti per fascia, casuali, famoso + nicchia, un solo artista, cinque artisti, artisti con pochi vicini, band con i suoi membri, omonimi scelti insieme) × 9 risposte = 1.233 casi, con 2.161 pagine di "Show more"; ricerca con 95 casi limite; flussi nel browser (meno di 3 e 5 artisti, ripetizione, feedback, *More like this*, "Show more" fino in fondo, "Try"). Nessuna violazione delle regole. Corretti: correzioni di battitura che superavano una vera corrispondenza ("molchat" → Mocha), doppio punto dopo un nome che finisce con il punto ("Fred again.."), "your picks" con un solo artista (*More like this* ora lo nomina), vicoli ciechi senza pulsanti (`alternatives()` più ampio), una parola unica molto lunga nel titolo della scheda che su telefono faceva scorrere la pagina di lato (ora va a capo; nomi estremi provati: parole di 58 lettere, arabo, ebraico, emoji, HTML). I pulsanti degli artisti scelti vanno a capo invece di troncare il nome (su telefono "坂本龍一 (Ryūichi …" perdeva proprio la forma latina).
    - **Secondo controllo, artisti meno noti (11/12/2026):** 55 gruppi (13 scelti a mano in generi diversi, 30 "coerenti" presi a caso dai dati, cioè un artista suggeribile più due suoi vicini, e 12 di tre artisti casuali senza legami) × 9 risposte, 2.585 pagine di "Show more", più il browser su 5 gruppi. Nessuna violazione. Caso nuovo: *cerchi chiusi* di fan (Paul Blanco + 김종완 + 이이언, Corea: 100 vicini tutti ≥ 0,35, circa 240 artisti tutti entro 2 passi) danno 0 artisti in `far` in tutte le fasce. Prima *Far · Less known* era un vicolo cieco senza pulsanti; ora `alternatives()` propone *Sideways*.
    - **Fasce vuote segnalate nella schermata 1 (12/12/2026):** con almeno 3 artisti scelti l'app calcola con `available()` (in cache nella sessione) gli artisti di tutte e tre le fasce alla distanza scelta; una fascia con 0 mostra al posto della descrizione "none this close to your picks" (`near`) o "none at this distance" (`theme.tier_caption()`). Le regole delle distanze non cambiano. Costo: 3 ricerche per ogni cambio di artisti o di distanza, poi in cache: *Near* 0,01–0,09 s, *Sideways* circa 0,2 s, *Far* 0,7 s di mediana e 1,3 s al massimo (misura su 60 terne famose e 60 poco note).
    - **Numeri reali sui pulsanti (11/12/2026):** "Show me N artists" (`available()`, una ricerca per combinazione di risposte, in cache nella sessione; "Show me artists" con meno di 3 artisti scelti, "No artists here: see why" con 0) e "Show N more artists" (`prepare_next()` calcola in anticipo la pagina successiva: se è vuota il pulsante non c'è). Testi in `theme.show_label()`.
    - **"Show 8 more"** e **`refill()`** restano sulla stessa distanza e fascia; quando le pagine finiscono, la riga "That's every artist…" ha sotto gli stessi pulsanti.
    - **`publish_hf.smoke_test()`**: in `near` controlla che ogni consiglio sia a 1 passo e, dal 12/12/2026, che *Near · Less known* dia almeno 6 artisti (`NEAR_MIN`) per i gruppi fissi, tra cui Bob Dylan + Bruce Springsteen + Radiohead (prima 1 artista); `sideways` e `far` devono dare 8 artisti da tutti gli artisti scelti.
  - Ricerca ripetuta: se i consigli nuovi sono meno di 8, `refill()` completa con quelli già mostrati, ruotati a ogni giro, così non compare mai "No artist matches" per colpa delle ripetizioni.
  - Artisti-ponte: in `sideways`/`far` l'artista intermedio è escluso di proposito (è più vicino, appartiene a `near`). **Sezione "Stepping stones in your tier" tolta dall'app il 14/12/2026:** mostrava in fondo gli intermediari della fascia scelta non consigliati, ma sono quasi tutti artisti che *Near* (o *Sideways*, per la seconda tappa di *Far*) mostra comunque: su 529 stepping stones di 31 gruppi, 110 nella prima pagina di *Near*, 172 in pagine successive, 247 mai in *Near*. `stepping_stones()` resta in `recommend.py` (testata) per un eventuale ritorno; "Show more" non esclude più quegli artisti. Sopra le schede due righe (`theme.distance_note()`, 14/12/2026): come si arriva agli artisti (`DISTANCE_NOTES`: "Straight from your artists' fans." / "Each one comes through an artist your fans love." / "Each one comes through two artists in between.") e cosa vuol dire la fascia (`TIER_NOTES`: "A real audience, just not the usual picks. To dig deeper, try Niche or Hidden gems." / "A small audience, mostly within their scene." / "A tiny audience, still waiting to be found."); sostituiscono la frase sugli intermediari "one step closer… under Near rather than here". Ordine: sopra le schede la riga sulla distanza e, se la lista è corta, la nota con i pulsanti "Try"; se la lista è piena ma qualche artista scelto non ha risultati ("All from Bob Dylan: …"), la nota e i suoi pulsanti vanno sotto le schede (dopo "Show 8 more", 14/12/2026). Quando le pagine sono finite e qualche artista scelto non ha risultati, le due note diventano una frase sola, prima la fascia e poi la fine della lista ("No less obvious artist is one step from Queen, and that's every artist we can link to your picks for these answers. To include Queen or find more, try:"), con al massimo due pulsanti: prima quelli che includono gli artisti mancanti, poi gli altri (17/12/2026; prima erano due note con gli stessi "Try" due volte).
  - Le risposte (distanza, fascia) sono salvate in `st.session_state.answers`: Streamlit dimentica il valore dei widget non mostrati, e tornando alle domande ricomparivano i valori predefiniti.
  - Pulsanti a rettangolo arrotondato (14 px) invece che a pillola: il browser ignora i clic negli angoli tagliati da un raggio grande.
- **Ancora aperto:** campo facoltativo per lo username, rimandato ai prossimi passi (ciclo chiuso).

**Fase 5 — Aggiornamento dei dati, su richiesta**
Decisione dell'utente (08/12/2026): **niente programmazione**. Circa una volta al mese l'utente riapre la chat e chiede di verificare se c'è un dump nuovo e, solo se lo chiede, di avviare l'aggiornamento. Non avviare mai il workflow né il Job Databricks di propria iniziativa.
✅ *Fatto quando:* un nuovo dump arriva all'app con un solo avvio manuale. **Pronto, prima esecuzione da fare.**

*Come si usa:*
- Verificare: `uv run --env-file .env --extra pipeline --extra app python -m jobs.refresh discover` (stampa il dump più recente completo, lo snapshot pubblicato e `new: true/false`; nessun effetto).
- Avviare (solo su richiesta): `gh workflow run refresh.yml` (prova: `-f max_files=3 -f stop_after=extract`; rifare un dump già pubblicato: `-f force=true`). Seguire con `gh run watch`.
- Il workflow `.github/workflows/refresh.yml` ha solo `workflow_dispatch`: discover → plan → extract (4 job paralleli) + mb → merge → Job Databricks `oob-refresh` → publish; se fallisce apre una issue.

*Dettagli e decisioni:*
- **Niente aggiornamento incrementale:** tra i dump del 1° e del 15/11/2026 lo stesso file contiene righe diverse (es. `40.parquet`: 1.438.452 vs 1.449.726), quindi i parziali non si riusano: ogni volta si rileggono i 24 mesi (~70 GB) divisi su 4 job (limite di 6 ore per job). I parziali sono nel Volume privato (`landing/<snapshot>/partials/`), il `.json` di ogni file è scritto per ultimo: un job interrotto riprende saltando i file fatti.
- **Server dei dump:** circa 1 richiesta al secondo (misurato), quindi l'indice di un dump richiede ~1 ora; `RangeClient` usa una connessione persistente.
- **Dump completo:** c'è il file `.tar.sha256` (scritto per ultimo). Le date reali variano: il dump del 15/11 è uscito il 19/11; l'8/12 quello del 1/12 non c'era ancora.
- **Job Databricks** `oob-refresh` (`jobs/databricks_job.py deploy|run`): bronze → `dbt build` (task dbt sul SQL warehouse unico, progetto copiato nel workspace) → `neighbors_pmi --full` → export → `pipelines/quality.py`. Nessun trigger. `run --from <task>` riparte da un passaggio.
- **Controlli:** `quality.py` (copertura MBID 80–90%, quota bot ≤ 5%, utenti / coppie / suggeribili / vicini entro ±25% dall'ultimo snapshot riuscito, tabella `out_of_the_bubble_ml.refresh_metrics`); `publish_hf.smoke_test()` prima di caricare (ricerche; ogni consiglio al numero di passi giusto; 8 consigli da tutti gli artisti in `sideways` e `far` per tre gruppi fissi). La pubblicazione scrive `snapshot.json`; per le versioni precedenti `discover` legge lo snapshot dalla scheda del dataset.
- **App:** ogni 6 ore controlla il commit del dataset su Hugging Face; se è cambiato libera la memoria e ricarica (niente Reboot). Ricarica anche se i dati in memoria sono stati creati da classi di una versione precedente del codice (`_built_by_older_code()`): `st.cache_resource` sopravvive a un deploy. **Moduli dopo un deploy (12/12/2026):** Community Cloud riesegue lo script principale aggiornato ma tiene in memoria i vecchi moduli `app.*` importati (l'11/12 `ArtistInfo.latin_name`, il 12/12 `theme.genre_label` davano `AttributeError` nell'app online); `_reload_changed_modules()` in `streamlit_app.py` confronta la data di modifica dei file con quella del caricamento e, se uno è cambiato, li ricarica tutti nell'ordine delle dipendenze (`APP_MODULES`). **17/12/2026:** online `importlib.reload` ha dato `ImportError: parent 'app' not in sys.modules` (app ferma); se il ricaricamento fallisce così, ora toglie i nostri moduli e i pacchetti `app` / `app.core` da `sys.modules` e li reimporta da zero (verificato simulando il caso). Dopo un deploy (`_code_version()` cambia) l'app chiede subito a Hugging Face il commit del dataset invece di aspettare la cache di 6 ore di `latest_revision`: così un dataset ripubblicato arriva online con un push.
- **Segreti GitHub da aggiungere prima della prima esecuzione:** `DATABRICKS_HOST`, `DATABRICKS_TOKEN` (PAT; revocato dopo 90 giorni senza uso, massimo 730 giorni), `HF_TOKEN` (scrittura); variabile `HF_DATASET_REPO`.
- **Job creato** (08/12/2026, id 1014168332568442) dopo un errore temporaneo dell'account ("Organization … not active yet") che bloccava la creazione dei Job. Mai eseguito: la prima esecuzione verificherà anche il task dbt.

**Prossimi passi** (come nel README, sezione "Next steps"):
- **Ciclo chiuso:** lettura della cronologia ListenBrainz/Last.fm con username facoltativo, esclusione degli artisti noti, script degli esiti a 4 settimane, schermata 3 (imbuto provato → adottato → ancora ascoltato). *Fatto quando:* il tasso di scoperta riuscita è calcolabile.
- **Uplift causale:** gruppo di controllo di candidati validi non mostrati.
- **Similarità migliori:** conteggio nell'estrattore degli artisti accreditati insieme sullo stesso ascolto; embedding di ALS per la MMR.
- **Dopo:** email mensile (Resend, piano gratuito), gestione preferenze, pagina pubblica dei KPI, upload dell'export Spotify, eventuale frontend dedicato (FastAPI + frontend).

---

## Design

**Identità visiva "02 · Radio svizzera" (05/12/2026, dal PDF "Out of the bubble - Identità 02 Radio svizzera"; sostituisce tutte le precedenti).** Griglia, filetti sottili e il rosso solo nel logo e negli accenti: la nota che è uscita dal cerchio. Pulito e autorevole, come una stazione radio indipendente.

- **Colori:** nero `#111111`, rosso segnale `#E8361F`, carta `#EFEEEA` (sfondo), bianco `#FFFFFF`. **Il rosso si usa per una cosa alla volta:** il logo, il numero dello step, la scelta attiva. Niente gradienti, bagliori, ombre o copertine colorate.
- **Tipografia:** Inter ExtraBold per logo e titoli (interlinea stretta, spaziatura −4,5%), Inter Medium per testi e interfaccia (Google Fonts).
- **Logo "E1.2" (09/12/2026, dal PDF "Out of the bubble - Logo E1.2"):** cerchio a filo nero attraversato da un pentagramma rosso di cinque linee, con la nota rossa uscita in alto a destra; accanto "Out of the bubble" in Inter ExtraBold. Nell'header `theme.logo()` (SVG inline con le coordinate del PDF e `textLength`); il simbolo da solo (`theme.symbol_svg()`) è l'icona; la favicon è `app/assets/favicon.png` (simbolo bianco e rosso su riquadro nero). `docs/logo.png` (README) e la favicon si rigenerano da `theme.logo()` / `theme.symbol_svg()` con Chrome (Playwright).
- **Interfaccia:** header con logo, sottotitolo e filetto; numeri degli step rossi, titoli neri; campo di ricerca come una linea nera; opzioni come celle squadrate affiancate a filo nero, quella attiva nera con testo bianco e pallino rosso; pulsanti squadrati a filo (neri al passaggio del mouse), pulsante principale nero; piè di pagina con filetto.
- **Scheda di raccomandazione (dal PDF "Scheda artista M5"):** fascia bianca con quadrato nero delle iniziali, numero rosso a due cifre ("01"), nome in ExtraBold, genere · paese, a destra il pulsante nero "● Listen on Spotify" (pallino rosso), largo esattamente quanto la riga "or YouTube · Bandcamp · MusicBrainz" sotto, sempre allineato a destra anche quando un nome lungo lo manda a capo; fascia color carta tra due filetti con "WHY THIS ARTIST · EACH STEP IS A SHARED AUDIENCE" e il percorso come linea con nodi (vuoti per *You picked* / *Shared audience*, pallino rosso per *Suggested*); fascia bianca con 👍 e 👎 come pulsanti quadrati a icona (Material), "Already knew it" e "More like this →" a destra senza bordo; il feedback scelto diventa nero. HTML in `theme.artist_card()` / `theme.trail()`, pulsanti in `feedback_row()` dell'app. La frase che spiegava il collegamento non c'è più (la sostituisce la linea con i nodi); le funzioni `explanation()` / `variants()` restano in `recommend.py`. Gli "stepping stones" usano la sola fascia alta. Tema Streamlit chiaro in `.streamlit/config.toml`.

CSS e frammenti HTML sono in `app/theme.py` (funzioni pure, testate in `tests/test_theme.py`); ogni nome di artista passa da `html.escape`. I selettori CSS dipendono dal DOM di Streamlit 1.67 (`stRadioGroup`, `stRadioOption`, classi `st-key-<key>`): se si aggiorna Streamlit, ricontrollare con gli screenshot. Su mobile (≤ 640 px) le colonne restano due per riga invece di impilarsi.
