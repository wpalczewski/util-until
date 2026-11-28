# CS2 Utility Lab

Platforma do analizy granatów (utility) z dem Counter-Strike 2. Wrzucasz demo, system wyciąga
wszystkie granaty, liczy metryki i porównuje rzuty z line-upami zawodowców.

**Zakres MVP:** ręczny upload, jedna mapa (de_mirage), tylko granaty.
**Status:** Faza 0 — fundament ([roadmapa](docs/ROADMAP.md)).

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

Zatrzymanie: `docker compose down` (dane zostają w wolumenach; `down -v` je kasuje).

## Struktura

```
contracts/        schematy Parquet i wiadomości w kolejce (źródło prawdy)
services/         api, parser-py, parser-go, analytics, web
docs/             roadmapa, ADR, devlog, notatki z nauki, słownik
```
