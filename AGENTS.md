# AGENTS.md — CS2 Utility Lab

Kontekst dla agentów AI (Claude Code, Codex, Cursor, Copilot itd.) pracujących w tym repozytorium.
Pliki `AGENTS.md` w podkatalogach `services/*` i `contracts/` doprecyzowują zasady dla danej części. Najbliższy plik wygrywa.

## Czym jest projekt

Tania platforma analityczna dem Counter-Strike 2 dla drużyn tier 3 i dla graczy, którzy chcą uczyć się
granatów zawodowców w kontekście zagrywek i execów. Granaty (utility) to najbardziej rozbudowana sekcja;
obok nich: rundy, gracze, eventy, heatmapy. Zakres i uzasadnienie: `docs/adr/0003-zakres-platforma-analityczna.md`.
Zakres MVP: **ręczny upload, jedna mapa (de_mirage), radar rundy: gracze, eventy i granaty (skąd i gdzie wylądował).**

To projekt do nauki i do portfolio jednego programisty. Kod ma być czytelny i zrozumiały,
a nie sprytny.

## Aktualna faza

> **Faza 4 — Analityka granatów i heatmapy** (aktualizuj tę linię przy zmianie fazy)
>
> Zaległe z fazy 1: własne demo testowe w `tests/fixtures/` z `*.expected.json`.

Pełna roadmapa: `docs/ROADMAP.md`. **Nie implementuj funkcji z przyszłych faz**, nawet jeśli
wydają się „przy okazji”. Pomysły spoza fazy dopisz do sekcji „Potem” w roadmapie.

## Tryb pracy: nauka przede wszystkim

Właściciel projektu uczy się tych technologii. Najważniejsza zasada: **on ma rozumieć każdą linię.**

- Zanim napiszesz większy kawałek kodu (> ~40 linii albo nowy moduł), przedstaw krótki plan
  i poczekaj na akceptację.
- Przy nowym pojęciu (np. consumer group, partycjonowanie Parquet, goroutine) wyjaśnij je
  w 2–4 zdaniach i podaj, gdzie poczytać więcej (oficjalna dokumentacja).
- Gdy właściciel prosi o pomoc z błędem, najpierw naprowadź (gdzie szukać, co sprawdzić),
  a gotowe rozwiązanie podaj, jeśli o nie poprosi albo utknie.
- Po zakończeniu zadania wypisz w 2–3 punktach, czego warto się z niego nauczyć.
- Nie dodawaj zależności, warstw abstrakcji ani wzorców „na zapas”. Prostsze rozwiązanie
  wygrywa, dopóki nie ma pomiaru, który pokazuje, że nie wystarcza.

## Architektura

```
Next.js (web) ──HTTP──> FastAPI (api) ──> S3/RustFS (dema, Parquet)
                             │         └─> PostgreSQL (metadane, wyniki)
                             └─XADD──> Redis Streams
                                         ├─ stream "parse"       → parser worker (Python, w fazie 7 też Go)
                                         └─ stream "demo_parsed" → analytics worker (DuckDB, scikit-learn)
```

- API tylko przyjmuje plik, zapisuje go i zleca pracę. Nic ciężkiego w requestcie.
- Parser zamienia demo na pliki Parquet i publikuje `demo_parsed`. **Parser nic nie wie o metrykach.**
- Analityka czyta Parquet przez DuckDB i zapisuje wyniki do Postgresa.
- Kontrakt między komponentami to schematy w `contracts/`. Opis: `docs/architecture.md`.

## Stack

| Część | Technologia |
| --- | --- |
| Parser v1 | Python, demoparser2 (rdzeń w Rust), Polars, pyarrow |
| Parser v2 (faza 7) | Go, demoinfocs-golang v5 |
| API | FastAPI, Pydantic v2, SQLAlchemy 2, Alembic |
| Kolejka | Redis Streams (XADD / XREADGROUP / XACK), bez arq/Celery |
| Dane | PostgreSQL (metadane), S3 przez RustFS (pliki), Parquet + DuckDB (analityka) |
| ML | scikit-learn (DBSCAN/HDBSCAN) |
| Frontend | Next.js, TypeScript, Canvas |
| Infra | Docker Compose, GitHub Actions |

## Struktura repozytorium

```
contracts/        schematy Parquet i format wiadomości w kolejce (źródło prawdy)
services/api/     FastAPI
services/parser-py/
services/parser-go/   (faza 7)
services/analytics/
services/web/     Next.js
tests/fixtures/   małe dema testowe (kilka MB, nagrane samodzielnie)
docs/             architektura, ADR, metryki, devlog, notatki z nauki
```

## Komendy

```bash
cp .env.example .env              # raz, lokalna konfiguracja
docker compose up -d --wait       # Postgres, Redis, RustFS (S3); czeka na healthchecki
docker compose down               # zatrzymanie (dane zostają w wolumenach)
uv sync                           # zależności Pythona (w katalogu serwisu)
uv run pytest                     # testy
uv run ruff check . && uv run ruff format .
uv tool install pre-commit && pre-commit install   # raz, hooki przy każdym commicie
pre-commit run --all-files        # ręczne uruchomienie hooków
uv sync --group notebook          # w services/parser-py: Jupyter kernel do notebooks/
uv run parse ../../data/demos/X.dem --out ../../data/matches   # w services/parser-py: demo → Parquet
uv run alembic upgrade head       # w services/api: migracje bazy (po docker compose up)
uv run alembic revision --autogenerate -m "opis"   # w services/api: nowa migracja ze zmian w models.py
uv run uvicorn api.main:app --reload   # w services/api: API na http://localhost:8000 (docs: /docs)
uv run worker                     # w services/parser-py: worker parsera (stream `parse`), Ctrl+C kończy
uv run worker                     # w services/analytics: worker analityki (stream `demo_parsed`), Ctrl+C kończy
npm run dev                       # w services/web: frontend Next.js na http://localhost:3000
npm test && npm run lint          # w services/web: testy jednostkowe radaru i lint
npm run gen:api                   # w services/web: regeneracja typów z openapi.json
```

Dema trzymaj lokalnie w `data/demos/` (cały `data/` jest w `.gitignore`). Notebook czyta ścieżkę z `DEMO_PATH`.

Gdy dodasz nową komendę (migracje, uruchomienie workera), dopisz ją tutaj.

## Konwencje

- **Język:** kod, nazwy, commity i komentarze w kodzie po angielsku; dokumentacja w `docs/` po polsku.
- **Python:** 3.12+, type hints wszędzie, `uv` do zależności, `ruff` do lintu i formatowania, `pytest`.
- **Commity:** Conventional Commits (`feat(parser): extract grenade trajectories`). Małe PR-y, jeden temat.
- **Branche:** `feat/...`, `fix/...`, `docs/...`. Nie commituj bezpośrednio do `main`.
- **Konfiguracja:** przez zmienne środowiskowe (`.env.example` w repo, `.env` nigdy).
- **Logi:** strukturalne (JSON), z `match_id` w kontekście.

## Twarde zasady

1. **Nie zmieniaj schematu w `contracts/` bez podbicia `schema_version`** i aktualizacji testów kontraktowych.
2. **Nie commituj dem.** Wyjątek: `tests/fixtures/` i tylko pliki poniżej 10 MB.
3. **Nie kasuj surowych dem po parsowaniu.** Retencja jest ustawiana w magazynie S3 (lifecycle bucketu) (30 dni dla dem graczy).
4. **Nie wymyślaj liczb ani faktów o CS2** (czas trwania smoke'a, promienie, współrzędne). Bierz je z dema albo z danych mapy; jeśli nie wiesz, napisz to.
5. **Każda zmiana zachowania systemu zmienia też dokumentację** (sekcja niżej).
6. Nie dodawaj LLM-ów, Kubernetesa, mikroserwisów ani ClickHouse'a, dopóki roadmapa tego nie przewiduje.

## Dokumentacja (aktualizuj razem z kodem)

| Zmiana | Plik |
| --- | --- |
| Wybór technologii lub architektury | nowy ADR w `docs/adr/` (szablon: `0000-template.md`) |
| Nowy komponent lub przepływ | `docs/architecture.md` |
| Nowa lub zmieniona metryka | `docs/metrics.md` |
| Nowa komenda lub zmienna środowiskowa | ten plik + `README.md` |
| Koniec sesji pracy | wpis w `docs/devlog/` (szablon: `_template.md`), 3–5 zdań |
| Koniec fazy | notatka w `docs/learning/` (szablon: `_template.md`) |

Dokumentacja ma zajmować około 10% czasu. Krótko i konkretnie.

## Słownik

Pojęcia z CS2 i projektu (tick, line-up, jump-throw, jednostki mapy): `docs/glossary.md`.
