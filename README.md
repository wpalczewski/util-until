# CS2 Utility Lab

Tania platforma analityczna dem Counter-Strike 2 dla drużyn tier 3 i dla graczy, którzy chcą uczyć się
granatów zawodowców: skąd i gdzie lecą, do jakich zagrywek i execów. Granaty to rdzeń; obok nich
rundy, gracze, eventy i heatmapy ([ADR-0003](docs/adr/0003-zakres-platforma-analityczna.md)).

**Zakres MVP:** ręczny upload, jedna mapa (de_mirage), radar rundy: gracze, eventy i granaty.
**Status:** Faza 4 — analityka granatów i heatmapy, definicje metryk: [`docs/metrics.md`](docs/metrics.md) ([roadmapa](docs/ROADMAP.md)).

![Radar rundy de_mirage](docs/assets/radar-mvp.gif)

## Architektura

```
Next.js (web) ──HTTP──> FastAPI (api) ──> S3/RustFS (dema, Parquet)
                             │         └─> PostgreSQL (metadane, wyniki)
                             └─XADD──> Redis Streams
                                         ├─ "parse"       → parser worker
                                         └─ "demo_parsed" → analytics worker
```

Decyzje techniczne: [`docs/adr/`](docs/adr/).

## Wymagania

- Docker z Docker Compose
- [uv](https://docs.astral.sh/uv/) (instaluje też Pythona 3.12)

## Uruchomienie

```bash
cp .env.example .env                 # lokalna konfiguracja (raz)
docker compose up -d --wait          # Postgres :5433, Redis :6380, RustFS S3 :9100 (konsola :9101)
uv tool install pre-commit && pre-commit install   # hooki gita (raz)
```

Testy i lint serwisu (np. parsera):

```bash
cd services/parser-py
uv sync
uv run pytest
uv run ruff check . && uv run ruff format .
```

Eksploracja dema: wrzuć plik `.dem` do `data/demos/` (ignorowane przez git), potem w `services/parser-py`
uruchom `uv sync --group notebook` i otwórz [`notebooks/01_first_demo.ipynb`](services/parser-py/notebooks/01_first_demo.ipynb).
Inne demo: zmienna `DEMO_PATH`.

Parsowanie dema do Parquet (w `services/parser-py`):

```bash
uv run parse ../../data/demos/X.dem --out ../../data/matches
```

Powstaje `data/matches/X/` z plikami `rounds`, `events`, `players`, `ticks`, `grenades` i `grenade_paths` (`.parquet`, kontrakt: [`contracts/`](contracts/)).
Test end-to-end na prawdziwym demie uruchamia się tylko, gdy demo jest w `data/demos/` (albo w `DEMO_PATH`).

API (w `services/api`, po `docker compose up`):

```bash
uv sync
uv run alembic upgrade head            # tabele w Postgresie
uv run uvicorn api.main:app --reload   # http://localhost:8000, dokumentacja: /docs
curl -F "file=@../../data/demos/X.dem" http://localhost:8000/matches   # upload → status uploaded
```

Worker parsera (w `services/parser-py`, osobny terminal) bierze zadania z kolejki i zmienia status
na `parsing`, a potem `done` albo `failed`; pliki Parquet trafiają do S3 pod `matches/{match_id}/`:

```bash
uv run worker
curl http://localhost:8000/matches/<id>   # status meczu
```

Worker analityki (w `services/analytics`, osobny terminal) czyta zdarzenia `demo_parsed`, liczy metryki
z plików Parquet w DuckDB i zapisuje je w Postgresie (na razie obrażenia od HE: tabela `he_damage`, i od ognia: `fire_damage`):

```bash
uv sync
uv run worker
uv run pytest     # testy integracyjne: docker compose + migracje z services/api
```

Zmienne `ANALYTICS_MAX_DELIVERIES` i `ANALYTICS_CLAIM_IDLE_SECONDS` opisuje `.env.example`.

Frontend (w `services/web`, osobny terminal):

```bash
npm install
npm run dev       # http://localhost:3000 (upload dem i radar rundy)
npm test && npm run lint
```

Testy API i workera to testy integracyjne: wymagają działającego `docker compose` i migracji.
Konfiguracja API pochodzi z `.env` w katalogu głównym (opis zmiennych w `.env.example`).

Zatrzymanie: `docker compose down` (dane zostają w wolumenach; `down -v` je kasuje).

## Struktura

```
contracts/        schematy Parquet i wiadomości w kolejce (źródło prawdy)
services/         api, parser-py, parser-go, analytics, web
docs/             roadmapa, ADR, devlog, notatki z nauki, słownik
```
