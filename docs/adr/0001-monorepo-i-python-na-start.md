# ADR-0001: Monorepo i Python na start

- **Status:** proponowana
- **Data:** 2026-11-28
- **Faza:** 0

## Kontekst

Projekt ma kilka komponentów (API, parser, analityka, frontend, w fazie 6 drugi parser w Go),
które dzielą kontrakt danych z `contracts/`. Rozwija go jedna osoba, która uczy się tych technologii,
więc liczy się prostota pracy i to, żeby zmiana kontraktu i kodu trafiała w jednym PR-ze.

## Rozważane opcje

1. **Monorepo, osobny projekt uv na serwis**: jeden PR zmienia kontrakt i wszystkie serwisy, wspólne CI
   i konfiguracja ruffa; minus: CI musi wiedzieć, które serwisy testować.
2. **Osobne repozytoria na serwis**: niezależne wersjonowanie; minus: kontrakt trzeba synchronizować
   między repo, więcej konfiguracji przy jednym programiście.
3. **Monorepo z uv workspace (jeden lockfile)**: wspólne wersje zależności; minus: serwisy mają różne,
   ciężkie zależności (demoparser2, DuckDB, scikit-learn), które nie powinny się mieszać.

## Decyzja

Wybieramy monorepo z osobnym projektem uv w każdym serwisie (`services/*/pyproject.toml`) i wspólnym
`ruff.toml` w korzeniu, ponieważ kontrakt i kod zmieniają się razem, a każdy serwis ma własne zależności.
Na start Python: demoparser2 (rdzeń w Rust) daje szybkie parsowanie, a Polars/DuckDB/scikit-learn
pokrywają analitykę bez zmiany języka.

## Konsekwencje

- Jeden PR = kontrakt + kod + testy; jedno CI.
- Każdy serwis ma osobny `uv.lock`, więc `uv sync` uruchamiamy w katalogu serwisu.
- Wersję ruffa trzeba trzymać zgodną w `pyproject.toml` serwisów i w `.pre-commit-config.yaml`.
- Wracamy do decyzji, gdy CI zacznie trwać > 10 min albo dojdzie Go (faza 6): wtedy filtr ścieżek w CI.
