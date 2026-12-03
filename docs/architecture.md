# Architektura

Stan w trakcie fazy 2. Docelowy obraz całości: `AGENTS.md` (sekcja „Architektura”).

## Przepływ dziś

```
demo.dem ──> parser-py (CLI `parse`) ──> data/matches/{match_id}/*.parquet
                │                              ▲
                └── demoparser2 (Rust)          └── kontrakt: contracts/parquet/*.schema.json
```

Upload przez API (faza 2):

```
POST /matches (.dem) ──> api ──> S3: demos/{match_id}.dem
                          ├────> Postgres: matches (status uploaded)
                          └─XADD> stream "parse" {match_id, demo_key}
```

Worker parsera (czyta `parse`, pisze Parquet do S3 i publikuje `demo_parsed`) jest następnym krokiem fazy 2.

## api

| Moduł | Rola |
| --- | --- |
| `config.py` | ustawienia ze zmiennych środowiskowych i `.env` (pydantic-settings) |
| `models.py` | tabela `matches` (SQLAlchemy); zmiany tylko przez migracje Alembic w `migrations/` |
| `schemas.py` | kształt odpowiedzi API (Pydantic) |
| `storage.py` | klient S3, tworzenie bucketu przy starcie, klucze obiektów |
| `streams.py` | XADD zadania do streamu `parse` |
| `main.py` | endpointy: `POST /matches`, `GET /matches/{id}`, `GET /health` |

Statusy meczu: `uploaded → parsing → done | failed`. API ustawia `uploaded`; resztę ustawi worker.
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
| `cli.py` | składa wszystko i zapisuje 6 plików | — |

Kolejność w CLI: najpierw `rounds`, bo pozostałe tabele dostają kolumnę `round` przez `assign_round`.

## Kontrakt

Opis zasad: `contracts/AGENTS.md`, historia zmian: `contracts/CHANGELOG.md`, uzasadnienie: ADR-0004.
Czas i pamięć parsowania: `docs/benchmarks.md`.
