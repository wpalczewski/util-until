# Architektura

Stan w trakcie fazy 4. Docelowy obraz całości: `AGENTS.md` (sekcja „Architektura”).

## Przepływ dziś

```
demo.dem ──> parser-py (CLI `parse`) ──> data/matches/{match_id}/*.parquet
                │                              ▲
                └── demoparser2 (Rust)          └── kontrakt: contracts/parquet/*.schema.json
```

Upload przez API i worker parsera (faza 2):

```
POST /matches (.dem) ──> api ──> S3: demos/{match_id}.dem
                          ├────> Postgres: matches (status uploaded)
                          └─XADD> stream "parse" {match_id, demo_key}
                                      │ consumer group "parsers"
                                      ▼
                          worker (parser-py) ──> Postgres: parsing → done | failed
                                      ├────────> S3: matches/{match_id}/*.parquet
                                      └─XADD───> stream "demo_parsed" {match_id, parquet_prefix}
```

Kolejność w workerze: status `done` → XADD `demo_parsed` → XACK zadania. Gdy worker padnie po drodze,
zadanie zostaje na liście oczekujących grupy i po `WORKER_CLAIM_IDLE_SECONDS` przejmuje je inny worker
(`XAUTOCLAIM`); po `WORKER_MAX_DELIVERIES` dostarczeniach mecz dostaje `failed`. Dostarczenie jest
„co najmniej raz”, więc ten sam mecz może zostać przetworzony dwa razy (pliki są nadpisywane,
`demo_parsed` może przyjść podwójnie).
Dlaczego Redis Streams, a nie biblioteka zadań: ADR-0005.

Worker analityki (faza 4):

```
stream "demo_parsed" {match_id, parquet_prefix}
        │ consumer group "analytics"
        ▼
worker (analytics) ──> S3: matches/{match_id}/{grenades,damage,ticks,flash_blinds,events,rounds}.parquet → katalog tymczasowy
        │                └─> DuckDB w pamięci: widok na plik, SQL metryki
        └────────────────> Postgres: he_damage, fire_damage, flash_effects, unused_grenades (DELETE + INSERT meczu w jednej transakcji)
```

Analytics ma własną grupę konsumentów, więc kolejne grupy mogą czytać te same zdarzenia niezależnie.
Pliki pobieramy boto3 na dysk, a DuckDB czyta je lokalnie (bez rozszerzenia `httpfs`: nic nie pobiera
z internetu i nie wymaga osobnej konfiguracji RustFS). Pliki z innym `schema_version` niż `"2"` są odrzucane
od razu (XACK, błąd w logu): taki mecz trzeba sparsować ponownie. Inny błąd (np. brak S3 lub Postgresa)
zostawia zdarzenie bez XACK; po `ANALYTICS_CLAIM_IDLE_SECONDS` worker bierze je ponownie (`XAUTOCLAIM`),
a po `ANALYTICS_MAX_DELIVERIES` próbach potwierdza je z błędem w logu. Statusu analityki w `matches` jeszcze nie ma.
Tabele wyników należą do `services/api` (migracje Alembic), worker tylko do nich zapisuje.

## api

| Moduł | Rola |
| --- | --- |
| `config.py` | ustawienia ze zmiennych środowiskowych i `.env` (pydantic-settings) |
| `models.py` | tabele `matches` i wyników analityki (`he_damage`, `fire_damage`, `flash_effects`, `unused_grenades`) (SQLAlchemy); zmiany tylko przez migracje Alembic w `migrations/` |
| `schemas.py` | kształt odpowiedzi API (Pydantic) |
| `storage.py` | klient S3, tworzenie bucketu przy starcie, klucze obiektów |
| `streams.py` | XADD zadania do streamu `parse` |
| `main.py` | endpointy: `POST /matches`, `GET /matches/{id}`, `GET /health` |

Statusy meczu: `uploaded → parsing → done | failed`. API ustawia `uploaded`, resztę worker parsera.
Format wiadomości: `contracts/messages/`.

## parser-py

Każdy moduł wyciąga jedną część danych z dema i zwraca ramki Polars; logika to małe, czyste funkcje
testowane na ręcznie zrobionych ramkach.

| Moduł | Rola | Pliki wyjściowe |
| --- | --- | --- |
| `rounds.py` | rundy z eventów `round_*`; `assign_round` przypisuje rundę po ticku | `rounds` |
| `events.py` | zabójstwa i eventy bomby z pozycjami | `events` |
| `players.py` | stan graczy co 8. tick od rundy 1 | `players`, `ticks` |
| `grenades.py` | rzuty (id encji + ciąg ticków), stan gracza przy rzucie, detonacje | `grenades`, `grenade_paths` |
| `contract.py` | wczytanie schematu, `write_parquet`, `check_file` | — |
| `demo_io.py` | `read_event`: event jako Polars, pusta ramka, gdy go nie było | — |
| `pipeline.py` | `parse_demo`: sprawdza mapę w nagłówku, składa wszystko i zapisuje 6 plików | — |
| `cli.py` | `parse`: `parse_demo` na lokalnym pliku | — |
| `worker.py` | `worker`: zadania ze streamu `parse` → `parse_demo` → S3, statusy, `demo_parsed` | — |
| `config.py` | ustawienia workera z `.env` (te same zmienne co w API) | — |

Kolejność w `parse_demo`: najpierw `rounds`, bo pozostałe tabele dostają kolumnę `round` przez `assign_round`.

## analytics

| Moduł | Rola |
| --- | --- |
| `config.py` | ustawienia workera z `.env` (te same połączenia co w parserze i API) |
| `he_damage.py` | G1: SQL w DuckDB, jeden wiersz na granat HE (`docs/metrics.md`) |
| `fire_damage.py` | G2: jeden wiersz na molotov lub incendiary; trafienia łączone z ogniem po zakresie ticków |
| `flash_effects.py` | G3: jeden wiersz na flash; kogo z żywych oślepił i ile dał asyst |
| `unused_grenades.py` | G4: jeden wiersz na śmierć; granaty, które gracz miał przy sobie |
| `worker.py` | `worker`: `demo_parsed` → pobranie Parquet → `load_match` (sprawdza `schema_version`, tworzy widoki plików i `sides`: strona gracza w rundzie) → metryki → Postgres |

## Kontrakt

Opis zasad: `contracts/AGENTS.md`, historia zmian: `contracts/CHANGELOG.md`, uzasadnienie: ADR-0004.
Czas i pamięć parsowania: `docs/benchmarks.md`.
