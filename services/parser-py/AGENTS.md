# services/parser-py — parser dem (Python)

Zamienia demo CS2 na pliki Parquet zgodne z `contracts/`. Działa jako CLI (`parse demo.dem`)
i jako worker czytający stream `parse` z Redisa.

## Zasady

- Biblioteka: `demoparser2` (rdzeń w Rust). Dane od razu do Polars/pyarrow, bez pandas.
- Odfiltruj rozgrzewkę i rundę nożową; rundy numerujemy od 1. Dziś rundy = wiersze `round_end` z `round >= 1`;
  filtra rundy nożowej jeszcze nie ma, bo żadne nasze demo jej nie zawiera (wróć do tego przy demach z FACEIT).
- Ticki zapisuj co 8. tick (64 → 8 Hz). Granaty zapisuj w pełnej rozdzielczości.
- Jeden mecz = jeden katalog: `matches/{match_id}/{grenades,grenade_paths,rounds,players,ticks,events}.parquet`
  (lokalnie `data/matches/`).
- Zgodność z kontraktem pilnuje `parser_py.contract` (`write_parquet` przy zapisie, `check_file` w testach).
- Po zapisie: opublikuj `demo_parsed` (XADD), potem XACK zadania `parse`. Kolejność ma znaczenie:
  nie potwierdzaj zadania, zanim pliki nie są zapisane.
- Błąd parsowania ustawia status `failed` z czytelnym komunikatem i nie zatrzymuje workera.
- Parser nie liczy metryk. Wyciąga i normalizuje dane, nic więcej.

## Testy

- Fixtures: własne krótkie dema z `tests/fixtures/` (kilka MB). Do każdego dema jest plik
  `*.expected.json` z oczekiwanymi wartościami (liczba rund, liczba i typy granatów).
- Testy kontraktowe walidują każdy wygenerowany plik ze schematem w `contracts/`.
- Zapisz czas i pamięć parsowania w `docs/benchmarks.md`: to punkt odniesienia dla fazy 7 (parser w Go).
