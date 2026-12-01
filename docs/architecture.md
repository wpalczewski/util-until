# Architektura

Stan na koniec fazy 1. Docelowy obraz całości: `AGENTS.md` (sekcja „Architektura”).

## Przepływ dziś

```
demo.dem ──> parser-py (CLI `parse`) ──> data/matches/{match_id}/*.parquet
                │                              ▲
                └── demoparser2 (Rust)          └── kontrakt: contracts/parquet/*.schema.json
```

Od fazy 2 parser będzie też workerem czytającym stream `parse` z Redisa, a pliki trafią do S3 (RustFS).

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
