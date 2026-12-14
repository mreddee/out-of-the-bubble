<p align="center">
  <img src="docs/logo.png" alt="Out of the bubble — logo: a ring crossed by a red staff, and the red note that has left it" width="560">
</p>

# Out of the Bubble

> Step outside your listening bubble — on purpose, with a map.

**Try it:** [out-of-the-bubble.streamlit.app](https://out-of-the-bubble.streamlit.app) ·
**Data:** [Hugging Face dataset](https://huggingface.co/datasets/Eddeee/out-of-the-bubble-data) ·
**Status:** MVP online — phases 0–5 done; the data refresh is ready and runs on demand

Out of the Bubble suggests **lesser-known artists, 8 at a time**, starting from 3–5 artists you
love, learning from the real listening of tens of thousands of people — and shows, for every
suggestion, the **trail of shared audiences** that leads there.

## The problem

Recommendation algorithms favour popular artists and rarely explain *why* they suggest
something. In our data **0.9% of artists receive 73% of all plays**: that head is what
popularity-biased recommenders keep serving. Listeners who want to explore have no knobs and no
transparency.

**Who it is for:** people who listen to a lot of music, feel they keep hearing "the same
things", and want artists that are still connected to their taste — independent of any
streaming service.

## What it does

1. **No account, 30 seconds** — pick 3–5 artists you love. Search forgives punctuation, accents
   and typos and knows MusicBrainz aliases: `alt j` finds alt‐J, `dalla` and `luccio dala` find
   Lucio Dalla, `방탄소년단` finds BTS.
2. **How far to go** — `near` (played by the same fans: one step), `sideways` (via an artist
   their fans love: two steps) or `far` (a longer chain of fans: three steps). Distance is
   measured in shared audiences, not in sound or genre, and each distance shows only artists
   at its own number of steps.
3. **How unknown** — `less obvious` (*not the usual suspects*, 200–1,999 listeners; `less_known` in the data: many of these artists are famous outside ListenBrainz, so the app never calls them "less known"), `niche` (*a small,
   devoted following*, 50–199) or `hidden gems` (*barely discovered yet*, 20–49). The app
   describes tiers in words: our listener counts come from ListenBrainz users and would not
   match any streaming service.
4. **Up to 8 artists, shared among your picks** — every artist you chose gets its share (3 + 3 + 2
   for three picks), so one artist with a very cohesive audience cannot take every slot. The
   button says how many there really are before you press it: *Show me 8 artists*, *Show me 5
   artists*, or *No artists here: see why*.
5. **Each with its trail** — a card shows the real path as a line of nodes that ends on the
   red dot of the suggestion: *You picked → Suggested* for `near`, *You picked → Shared
   audience → Suggested* for `sideways` (one more shared audience for `far`). It has a "Listen on Spotify" button (plus YouTube · Bandcamp ·
   MusicBrainz search links, no streaming API), 👍 / 👎 / *already knew it*, and **more like
   this**.

For example, starting from **Charli xcx, Caroline Polachek and SOPHIE**, tier `niche`:

| Distance | Suggestion | Listeners | Bridge | Similarity of each hop |
|---|---|---:|---|---|
| near | Life Sim | 151 | SOPHIE → Life Sim | 0.435 (direct) |
| sideways | Joey LaBeija | 142 | SOPHIE → Hannah Diamond → Joey LaBeija | 0.604 × 0.596 |
| far | PZZS | 73 | SOPHIE → Koreless → FKOFF1963 → PZZS | 0.522 × 0.515 × 0.870 |

In the app each suggestion shows its real trail, from the artist that produced it: *You
picked* SOPHIE → *Suggested* Life Sim for `near`, *You picked* SOPHIE → *Shared audience*
Hannah Diamond → *Suggested* Joey LaBeija for `sideways`. Tap a shared audience's name to open
its Spotify, YouTube, Bandcamp and MusicBrainz links. **Show 8 more artists** (or *Show 2 more
artists*: the next page is computed ahead), under the list, adds the next ones for the same
answers, never one already shown, and disappears when no linked artist is left. A few more
cases are handled explicitly:

- **Short and empty lists.** A short list is never topped up from another distance, otherwise
  the distance knob would not be felt. Very popular picks (Bob Dylan, Taylor Swift) have almost
  only mainstream neighbours in their own top 100. When `near` has fewer than 8, it also uses
  the artists that keep a pick among *their* top neighbours (similarity ≥ 0.25, at least 10
  shared listeners, 7 for hidden gems, which have only 20–49 listeners in all): niche artists
  list Bob Dylan or Bruce Springsteen although neither lists them. `sideways` and `far` never
  repeat those artists. On 159 sets of very popular picks, *Near · Niche* went from 26 full
  lists to 109, *Near · Hidden gems* from 13 to 86; on all 3,411 audit cases (famous and
  lesser-known picks × 9 answers) 3,115 lists are full, 205 short, 91 empty. A list can still
  be short (Radiohead has no such link above 0.19). Known limit: projects of the picks that
  MusicBrainz does not link to them (The Sessions Band for Springsteen, The Rolling Thunder
  Revue for Dylan) can be suggested; counting artists credited together on the same listen
  should fix it at the next data refresh. Lesser
  known picks can leave `far` empty too: a closed circle of fans (three Korean artists whose
  100 neighbours all sit within two steps) has nothing three steps away. The app
  then says why ("Only 5 hidden gems are one step from your picks… Nothing one step from
  Radiohead or Massive Attack") and offers **Try Sideways · Hidden gems →**-style buttons for
  the next distance (`sideways` from `far`) or a better-known tier, only when they have a full
  list.
- **Picks that gave nothing.** A full list can still come from only some of your picks. With
  Charli xcx, Caroline Polachek and SOPHIE in *Near · Niche* all 8 come from SOPHIE, and the
  app says why, with *Try* buttons only for the options that do include the other picks: "All
  from SOPHIE: no niche artist is one step from Charli xcx; the niche artists one step from
  Caroline Polachek share even more fans with SOPHIE." The second case is common: each
  candidate belongs to the pick it shares the most fans with, so a pick can have neighbours and
  still no slot (Metallica in *Sideways · Niche*: its 10 go to Slayer, Megadeth and Iron
  Maiden). The app never says "nothing" when there is something.
- **Stepping stones.** In `sideways` and `far` the artists in the middle of a trail are excluded
  on purpose: they are closer to your picks, so they belong to `near` (or `sideways`, for the
  second step of a `far` trail). The ones in your tier are still listed at the end of the page,
  as stepping stones, and the note above the results mentions them only when there are some.
- **Namesakes.** MusicBrainz has several artists with the same name (a second "Aphex Twin");
  listens credited to the wrong one make them neighbours, so a namesake of your artists is
  never a step nor a suggestion.

## How it works, in one page

1. **Download** — from the [ListenBrainz](https://listenbrainz.org) dump we take only the last
   24 months: 406 of 1,570 Parquet files, 859 M listens.
2. **Aggregate (DuckDB)** — one row per user × artist (47.6 M rows) plus one row per user with
   activity signals. These Parquet files are the **source of truth**: everything else is rebuilt
   from them.
3. **Explore (BigQuery)** — 4 small derived tables and 9 SQL queries decide the rules: popularity
   tiers at **20 / 50 / 200 / 2,000 listeners** (1,000 until December 2026, when famous picks got almost nothing one step away; briefly 3,000, back to 2,000 once reverse links filled *near*), and a **bot rule** (1,384 users, 28% of listens).
4. **Decisions → parameters** — thresholds become dbt `vars`, written in one place.
5. **Databricks (medallion)** — landing (files in a Volume) → bronze (same data as Delta tables)
   → silver (clean data, bots flagged, same-project artist pairs) → gold (popularity tiers, the
   model input).
6. **Model** — NPMI co-listening vs implicit ALS, chosen with a temporal backtest: NPMI wins.
   Result: the **100 nearest neighbours** of each of 158 k artists.
7. **Export** — only **artist-level** tables leave Databricks, published as a public Hugging Face
   dataset (~80 MB, including 118 k MusicBrainz aliases for search). A script refuses any
   user-level column.
8. **App (Streamlit)** — loads the neighbours in memory, follows them from your artists, filters
   by tier, shares the 8 slots among your picks, diversifies and explains. It never talks to
   Databricks, and it picks up a newly published dataset by itself (checked every 6 hours).
9. **Feedback (Neon)** — every 👍 / 👎 / 🙃 is stored with a random session id, nothing personal.

## The pipeline, step by step

```mermaid
flowchart LR
    LB[ListenBrainz dump<br/>245 GiB tar] --> X[1-2 extractor<br/>Python + DuckDB]
    MB[MusicBrainz dump<br/>artists + relations] --> M[metadata extractor]
    X --> P[(Aggregated Parquet<br/>source of truth)]
    M --> P
    P -. 3-4 small derived tables .-> BQ[BigQuery<br/>SQL EDA]
    BQ -. 5 decisions .-> DBT
    P --> V[6 Databricks Volume<br/>+ bronze, PySpark]
    V --> DBT[7 dbt<br/>silver / gold + tests]
    DBT --> ML[8 NPMI vs ALS<br/>backtest, MLflow]
    ML --> EX[9 export<br/>artist-level only]
    EX --> HF[(10 Hugging Face)]
    HF --> APP[11 Streamlit app]
    APP --> NEON[(12 Neon feedback)]
```

| # | Step | Tools | Code |
|---|---|---|---|
| 1 | Download the last 24 months of the dump | Python, HTTP Range requests, pyarrow | `jobs/extract_listens.py` |
| 2 | Aggregate to user × artist (source of truth) | DuckDB | `jobs/extract_listens.py` |
| 3 | Derived tables for SQL exploration | DuckDB, BigQuery | `jobs/extract_artist_metadata.py`, `jobs/build_eda_tables.py`, `jobs/load_bigquery.py` |
| 4 | Exploratory analysis: 9 queries | BigQuery, notebook | `exploration/` |
| 5 | Decisions become parameters | dbt `vars` | `dbt/dbt_project.yml` |
| 6 | Landing and bronze | Databricks, PySpark, Delta Lake | `jobs/upload_to_volume.py`, `pipelines/bronze.py` |
| 7 | Silver, gold and data tests | dbt on Databricks | `dbt/models/`, `dbt/tests/` |
| 8 | Model and backtest | PySpark, MLlib ALS, MLflow | `pipelines/split.py`, `neighbors_pmi.py`, `train_als.py` |
| 9 | Export the serving tables | PySpark | `pipelines/export_serving.py` |
| 10 | Publish the public dataset | huggingface_hub | `jobs/publish_hf.py` |
| 11 | App | Streamlit, numpy | `app/` |
| 12 | Feedback | Neon (Postgres), psycopg | `app/db/` |

**How the data shrinks along the way:**

| After step | One row is | Rows |
|---|---|---:|
| 1 · dump (24 months) | a listen | 859 M |
| 2 · aggregate | user × artist | 47.6 M |
| 3 · artist stats | an artist | 939 k |
| 7 · model input | user × artist, no bots, artists with ≥ 20 listeners | 43.5 M |
| 8 · neighbours | artist × neighbour | 11.3 M (158 k artists × up to 100) |

Two things made step 1 cheap: a `.tar` has no index, so the extractor reads only the 512-byte
headers with Range requests (< 1 MB to map 245 GiB); and the Parquet files turned out to be
**consecutive chronological slices**, so a binary search finds the first file of the period and
only 70 GB are downloaded. The ordering is not documented, so the extractor re-checks it on every
file.

## One artist through the pipeline: Charli xcx

| Step | What happens to Charli xcx |
|---|---|
| 3 · BigQuery | 18,449 distinct listeners, 1.24 M plays (bots included) |
| 7 · silver / gold | without bots: **17,758 listeners** → tier `mainstream`, `is_recommendable = false`: never suggested, but kept as a seed and to learn similarities |
| 8 · model | nearest neighbours by NPMI: Addison Rae (0.489, 2,040 shared listeners), PinkPantheress (0.471), Slayyyter (0.465), Chappell Roan (0.460), Caroline Polachek (0.457) |
| 9 · export | `artist_id = 30` instead of a 36-character MBID, so the files stay small |
| 11 · app | as a seed, it leads through the hyperpop scene to niche artists like Joey LaBeija |

A direct neighbour of a famous artist is usually famous too: that is why the app filters by tier
and uses **multi-hop bridges** to reach lesser-known artists.

## Results

**Exploration (24 months, 89 k users, 939 k artists).**

- 85% of listens carry an artist MBID; only **1 artist in 5 reaches 20 listeners** — below that,
  similarities are not reliable, so 20 is the floor.
- **Bots:** 1,384 users (1.5%) produce **28% of listens**. They are flagged, never deleted: excluded
  from popularity and from the model. Among the listeners of recommendable artists they are only
  2–3%, so the tiers hold.
- **Plays ≠ popularity:** BTS alone holds 10.5% of all plays, over 90% of them from fan streaming
  farms. Without bots BTS drops from 88.7 M to 11.3 M plays but loses only 10% of its listeners —
  so tiers count **listeners**, and the model weighs plays as `ln(1 + plays)`.
- After removing bots: 7,825 mainstream artists, and **177 k recommendable** ones
  (31 k less known, 67 k niche, 79 k hidden gems).

**Model choice — offline backtest.** We pretend it is 2026-08-15, give the models only the
listening up to that date, take 5,000 users' top-5 artists as seeds and check whether the 8
suggestions include an artist the user really discovered in the following 3 months:

| hit rate@8 | less obvious | niche | hidden gems |
|---|---:|---:|---:|
| most popular (baseline) | 0.012 | 0.001 | 0.000 |
| implicit ALS (rank 128, α = 1) | 0.302 | 0.170 | 0.083 |
| **NPMI co-listening (used)** | **0.339** | **0.187** | **0.086** |

With today's tiers (`less obvious` up to 1,999 listeners) NPMI scores 0.368 / 0.181 / 0.083 and the
most-popular baseline 0.019 / 0.001 / 0.000. One user in three gets a real future discovery among 8 `less obvious` suggestions. NPMI also builds
in ~1 minute instead of ~20 and is directly explainable ("listeners of X also play Y") — exactly
what a bridge needs. ALS stays in the pipeline as the source of embeddings for diversification.
Details: [`exploration/01_phase1_eda.ipynb`](exploration/01_phase1_eda.ipynb),
[`exploration/02_phase3_model_comparison.ipynb`](exploration/02_phase3_model_comparison.ipynb).

**Shared credits.** A listen credited to several artists counts for each of them, so band members
and collaborators look "similar" by construction: true but trivial bridges. Pairs linked by
MusicBrainz relationships (band member, alias, collaboration, co-members of small bands —
1.57 M pairs) are removed before ranking. Linkin Park's neighbours are now Three Days Grace,
System of a Down and Evanescence instead of Mike Shinoda; hit rate barely moves (0.342 → 0.339)
because only trivial hits disappear. *Limit:* projects with no MusicBrainz relationship remain —
Fort Minor, Mike Shinoda's solo project, is still Linkin Park's 86th neighbour.

## Refreshing the data (on demand)

ListenBrainz publishes a full dump twice a month (in practice a few days after the 1st and the
15th). The refresh is a GitHub Actions workflow, [`refresh.yml`](.github/workflows/refresh.yml),
that is **started by hand only** — there is no schedule — and runs every step on free
infrastructure, with nothing to download locally:

| Step | Where | What |
|---|---|---|
| discover | GitHub Actions | newest *complete* dump (its `.tar.sha256` is listed); stop if it is already the published snapshot |
| plan | GitHub Actions | index the remote `.tar` and pick the 24-month window |
| extract ×4 | GitHub Actions, 4 parallel jobs | download one file at a time, aggregate it with DuckDB, store the partial in the **private** Databricks Volume |
| MusicBrainz | GitHub Actions | latest JSON artist dump (checksum verified): metadata, relations, aliases |
| merge | GitHub Actions | partials → aggregated Parquet (source of truth) + coverage report |
| Databricks job | Databricks, serverless | one job: bronze → `dbt build` → NPMI neighbours → export → **quality gate** |
| publish | GitHub Actions | load the files as the app does (search; for 3 fixed seed sets, every suggestion at the right number of steps and 8 from every seed in `sideways` and `far`), then push to Hugging Face with a `snapshot.json` |

Things learned while designing it:

- **No incremental update.** Comparing the 1 and 15 Nov 2026 dumps, the same file name holds
  different rows (late imports, deletions: `40.parquet` has 1,438,452 rows in one dump and
  1,449,726 in the other), so partials cannot be reused across dumps: each refresh re-reads the
  24 months (~70 GB), split over 4 jobs to stay within GitHub's 6-hour job limit. A job stopped
  at the limit resumes on the next run, skipping the files already stored.
- **The dump server answers about one request per second**, so indexing a 245 GiB tar (~3,100
  headers) takes about an hour; it runs once, in its own job.
- **Partials are user-level data**: they live in the private Volume, never in GitHub artifacts
  (public for a public repository).
- **Quality gate**: MBID coverage within 80–90%, users, matrix pairs, recommendable artists and
  neighbour rows within ±25% of the last good snapshot, dbt tests green. Anything outside
  stops the refresh before publication; the app keeps the previous data and an issue is opened.

## Engineering notes

- **Why the data is served from Hugging Face:** free, read-only, public, versioned (it is a git
  repository), and it keeps the app independent from Databricks.

  | Alternative | Why not |
  |---|---|
  | Databricks | limited compute, non-commercial use only — the app must never call it |
  | BigQuery sandbox | tables expire after 60 days, login for every query |
  | Neon | built to write feedback, not to serve 11 M rows |
  | GitHub repo | 100 MB per-file limit, data mixed with code |
  | S3 / Cloud Storage | require a credit card |

- **BigQuery sandbox quota is for life:** 10 GiB that deletions never refund, so only small derived
  tables are loaded (~0.3 GiB), never the full 3.3 GB aggregate. Every query is dry-run first.
- **Memory on the free app tier:** loading the neighbours first peaked at 866 MB; reading the
  Parquet in 500k-row groups straight into preallocated numpy arrays (a CSR index) brought it to
  ~550 MB. A neighbour lookup is an array slice.
- **Pinned versions, found the hard way:** Streamlit 1.68 uses `Iterator.prototype.toArray`, which
  leaves the page blank on Safari before 18.4 → pinned to 1.67; pyarrow ≥ 25 can segfault on
  Streamlit's short-lived threads (apache/arrow#50471) → pinned to 24.
- **`recommend()` is pure and deterministic** — same input, same artists — and unit-tested on a
  toy graph: hop thresholds (every hop ≥ 0.35 similarity, ~25th percentile), tier filter,
  exclusions (seeds, same-project artists, namesakes), per-seed quotas, exact distances (never
  borrowed from another), MMR diversification (also across bridges and across seeds),
  explanations from the real path.
- **Consistency audit** (a script, outside the test suite): 21 sets of picks × 9 answers plus
  899 "show more" pages, checking every suggestion against the invariants above (exact hops,
  tier, similarities equal to the data, no repeats across pages, no namesakes), then a browser
  pass on desktop and phone with Playwright: the number on each button equals the cards shown,
  titles and ranks follow, nothing overflows its column, the trail line ends on the
  suggestion. It found a few misleading sentences and long names overflowing on phones, all
  fixed.
- **Search** ignores case, accents and punctuation (MusicBrainz writes "alt‐J" with the Unicode
  hyphen U+2010), transliterates ø / ł / æ, `&` → *and*, `$` → *s*, merges initials ("R.E.M." =
  *rem*), matches surnames and parts of words, knows 118 k MusicBrainz aliases and tolerates
  typos (edit distance with rapidfuzz, anchored on the other words of the query). Names in
  another script also show their Latin form, from MusicBrainz's sort name ("青葉市子 (Ichiko
  Aoba)", "Молчат Дома (Molchat Doma)"), which the Spotify and Bandcamp links search for.
- **Visual identity "Radio svizzera"**: paper background, black, one signal red used for one
  thing at a time (the logo, the step number, the active choice), Inter ExtraBold titles, thin
  rules. The logo — a ring crossed by a red staff, with the note that has left it — is an
  inline SVG (`app/theme.py`); `docs/logo.png` and the favicon are rendered from it.
- **Streamlit details found the hard way:** browsers ignore clicks on the corners a large
  border radius cuts away (square buttons); a radio caption sits above the stretched click
  area, so it lets clicks through; Streamlit forgets the value of widgets that are not on
  screen, so the answers are kept separately; markdown blocks carry a −1rem bottom margin.

## Privacy

- The public dataset contains **artist-level aggregates only**: no user ids, no per-user rows;
  pair counts are ≥ 3 listeners.
- Feedback is stored with a **random session UUID** — no account, IP address, user agent or
  username.
- Secrets live only in `.env` (git-ignored) or the platforms' secret stores.

## Repository

```
app/            Streamlit UI and theme.py (logo as SVG, CSS); core/ (recommend, bridges, data
                access — pure, tested); db/ (Neon)
jobs/           extraction, on-demand refresh (refresh.py), uploads, publishing, BigQuery
                loading, the Databricks job (databricks_job.py)
pipelines/      PySpark jobs: bronze, split & evaluation, NPMI / ALS neighbours, serving
                export, quality gate
dbt/            silver / gold models and data tests
exploration/    SQL queries, EDA and model-comparison notebooks
tests/          pytest (91 tests)
docs/           README images (logo rendered from theme.logo())
```

## Development

```bash
uv sync --extra app          # Python 3.12 env with the app dependencies (+ dev tools)
uv run pytest                # tests
uv run ruff check . && uv run ruff format --check .
cp .env.example .env         # then fill in your own keys

# run the app locally (downloads the public dataset on first start)
uv run --env-file .env --extra app streamlit run app/streamlit_app.py
```

Pipeline extras: `--extra exploration` (BigQuery, notebooks) and `--extra pipeline`
(Databricks SDK, dbt). Every command, phase by phase, is in [`CLAUDE.md`](CLAUDE.md).

```bash
# data refresh, on demand: is there a newer complete dump than the published one?
uv run --env-file .env --extra pipeline --extra app python -m jobs.refresh discover
gh workflow run refresh.yml                         # the whole refresh, on GitHub Actions
gh workflow run refresh.yml -f max_files=3 -f stop_after=extract   # a small test run
```

## Roadmap

| Phase | What | Status |
|---|---|---|
| 0 · Setup | repo, CI, tooling | ✅ |
| 1 · Extraction & exploration | steps 1–5 | ✅ |
| 2 · Databricks + dbt | steps 6–7 | ✅ |
| 3 · Model & evaluation | step 8 | ✅ |
| 4 · Serving & MVP app | steps 9–12, shared-credits filter, search, visual identity, per-seed quotas, exact distances, "show more" | ✅ |
| 5 · Data refresh | one workflow from the new dump to the app, with a quality gate — started by hand, no schedule | ✅ ready (job deployed, secrets set), first run pending |

## Next steps

- **Closed loop.** An optional Last.fm or ListenBrainz username to leave out the artists you
  already know, and, four weeks later, a recap of what happened to the suggestions: *tried*
  (at least one listen) → *adopted* (listened on 2–3 different days) → *still listened*. This
  gives the product's north star: the share of suggestions still played after 4 weeks.
- **Causal uplift.** For users with a linked history, keep a few valid candidates hidden (a
  control group) and compare how often they are adopted spontaneously with the shown ones.
- **Better similarities.** Count co-credited artists in the extractor (guests on one record,
  shared soundtracks are not in MusicBrainz relationships) and use the ALS embeddings for
  diversification.
- **After that:** a monthly email with new suggestions, a preferences page, a public KPI page,
  and importing the Spotify GDPR export.

## Data & licences

- Code: MIT (see [`LICENSE`](LICENSE)).
- Listening data: [ListenBrainz](https://listenbrainz.org) dumps, CC0.
- Artist names, MBIDs, countries and relationships: [MusicBrainz](https://musicbrainz.org) core
  data, CC0. Genres come from MusicBrainz tag/genre associations (supplementary data,
  CC BY-NC-SA 3.0), so the published dataset is CC BY-NC-SA 3.0.
- Non-commercial project.
