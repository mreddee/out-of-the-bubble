# Out of the Bubble

> Step outside your listening bubble — on purpose, with a map.

**Try it:** [out-of-the-bubble.streamlit.app](https://out-of-the-bubble.streamlit.app) ·
**Data:** [Hugging Face dataset](https://huggingface.co/datasets/Eddeee/out-of-the-bubble-data) ·
**Status:** MVP online (phases 0–4 of 6 done)

## The problem

Recommendation algorithms favour popular artists and rarely explain *why* they suggest
something. In our data, **0.9% of artists receive 73% of all plays**: that head is what
popularity-biased recommenders keep serving. Listeners who want to explore have no knobs and no
transparency.

## Who it is for

People who listen to a lot of music, feel they keep hearing "the same things", and want
lesser-known artists that are still connected to their taste — independent of any streaming
service.

## What it does

1. **Open to anyone in 30 seconds** — no account: pick 3–5 artists you love.
2. **How far to go** — `near` (same sound world), `sideways` (neighbouring genres) or `far`
   (surprise me, with a thread).
3. **Obscurity dial** — `less known` (200–999 listeners), `niche` (50–199) or `hidden gems`
   (20–49).
4. **An explained bridge for every suggestion** — e.g. *Portishead → PJ Harvey → Tim Phillips*:
   "fans of Portishead often play PJ Harvey, whose listeners also love Tim Phillips".
5. Listen via Spotify / YouTube / Bandcamp search links, give feedback (👍 / 👎 / 🙃 already knew
   it) or ask for **more like this**.

*Coming next:* link a Last.fm / ListenBrainz username to exclude artists you already know, and
check after 4 weeks whether a discovery actually stuck.

## How it works

```mermaid
flowchart LR
    LB[ListenBrainz dump<br/>~70 GB, 24 months] --> X[DuckDB extractor<br/>local / GitHub Actions]
    MB[MusicBrainz dump<br/>artists + relations] --> M[metadata extractor]
    X --> P[(Aggregated Parquet<br/>source of truth)]
    M --> P
    P -. small derived tables .-> BQ[BigQuery sandbox<br/>SQL EDA]
    P --> V[Databricks Volume]
    V --> B[bronze<br/>PySpark, Delta]
    B --> S[silver / gold<br/>dbt, 36 data tests]
    S --> ML[PMI vs ALS<br/>backtest, MLflow]
    ML --> HF[(Hugging Face<br/>artist-level Parquet)]
    HF --> APP[Streamlit app<br/>recommend in pure Python]
    APP --> NEON[(Neon Postgres<br/>anonymous feedback)]
```

| Step | Tool | What happens |
|---|---|---|
| Extract | Python + DuckDB | Indexes the 245 GiB ListenBrainz tar remotely, downloads only the last 24 months with HTTP Range requests, verifies chronological order, aggregates to user × artist |
| Explore | BigQuery (sandbox) | SQL EDA on small derived tables: popularity tiers, bot detection |
| Process | Databricks Free Edition: PySpark, Delta Lake, Unity Catalog | Medallion layers: bronze (raw), silver (bots flagged, relations), gold (popularity, model input) |
| Transform & test | dbt Core + dbt-databricks | Staging → intermediate → marts, 36 data tests (e.g. no bot ever reaches the model) |
| Model | Spark + MLlib, MLflow | NPMI co-listening vs implicit ALS, temporal backtest |
| Serve | Hugging Face dataset + numpy | Artist-level tables only, ~74 MB, loaded in memory as a CSR neighbor index |
| App | Streamlit Community Cloud, Neon | Pure, tested `recommend()`; feedback tied to a random session id |

## Results

**Data (ListenBrainz, 2024-11-15 → 2026-11-15):** 859 M listens (85% with an artist MBID),
89 k users, 939 k artists. 1,384 users (1.5%) are flagged as bots — they produced **28% of all
listens** (fan "streaming farms" alone account for ~10% of plays). 189 k artists reach the
20-listener floor; **177 k are recommendable**.

**Offline backtest** — temporal split at 2026-08-15; 5,000 users; their top-5 artists as seeds;
did the 8 suggestions include an artist the user really discovered in the following 3 months?

| hit rate@8 | less known | niche | hidden gems |
|---|---:|---:|---:|
| most popular (baseline) | 0.012 | 0.001 | 0.000 |
| implicit ALS (rank 128) | 0.302 | 0.170 | 0.083 |
| **NPMI co-listening (used)** | **0.339** | **0.187** | **0.086** |

The simple co-listening model beat ALS where users look, is ~20× cheaper to build and is directly
explainable — so it powers the app. Full analysis:
[`exploration/01_phase1_eda.ipynb`](exploration/01_phase1_eda.ipynb) and
[`exploration/02_phase3_model_comparison.ipynb`](exploration/02_phase3_model_comparison.ipynb).

**Shared credits.** A listen credited to several artists makes band members, aliases and
collaborators look "similar" by construction. Pairs linked by MusicBrainz relationships (band
member, alias, collaboration, co-members of small bands) are removed from the neighbor table and
from the suggestions. One-off guests (e.g. a featured singer on one album) are not covered yet.

## Privacy

- The public dataset contains **artist-level aggregates only**: no user ids, no per-user rows; a
  schema check in the publishing script rejects any user-level column.
- Feedback is stored with a **random session UUID** — no account, IP address, user agent or
  username.
- Secrets live only in `.env` (git-ignored) or the hosting platform's secret store.

## Repository

```
app/            Streamlit UI; core/ (recommend, bridges, data access — pure, tested); db/ (Neon)
jobs/           extraction, uploads, publishing, BigQuery loading, Databricks job runner
pipelines/      PySpark jobs: bronze, split & evaluation, PMI / ALS neighbors, serving export
dbt/            silver / gold models and data tests
exploration/    BigQuery + Databricks SQL, EDA and model-comparison notebooks
tests/          pytest (53 tests)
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
(Databricks SDK, dbt). The full refresh, phase by phase, is documented in
[`CLAUDE.md`](CLAUDE.md).

## Roadmap

- [x] 0 · Setup — repo, CI, tooling
- [x] 1 · Extraction (DuckDB) and SQL EDA (BigQuery)
- [x] 2 · Databricks medallion pipeline + dbt tests
- [x] 3 · Model comparison (NPMI vs ALS) and bridges
- [x] 4 · Serving on Hugging Face + Streamlit MVP + feedback
- [ ] 5 · Closed loop: linked history, control group, 4-week discovery rate
- [ ] 6 · Automation: refresh every two weeks (Databricks Jobs + GitHub Actions)

## Data & licences

- Code: MIT (see [`LICENSE`](LICENSE)).
- Listening data: [ListenBrainz](https://listenbrainz.org) dumps, CC0.
- Artist names, MBIDs, countries and relationships: [MusicBrainz](https://musicbrainz.org) core
  data, CC0. Genres come from MusicBrainz tag/genre associations (supplementary data,
  CC BY-NC-SA 3.0), so the published dataset is CC BY-NC-SA 3.0.
- Non-commercial project.
