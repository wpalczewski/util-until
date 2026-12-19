# Roadmapa — CS2 Utility Lab

Skrót roadmapy dla agentów i dla ciebie. Pełna wersja z uzasadnieniami: dokument „CS2 Utility Lab — Roadmap projektu”.
Zakres projektu: ADR-0003 (platforma analityczna, granaty jako rdzeń).
Fazę zamykasz dopiero, gdy cała jej lista Definition of Done jest odhaczona. Ok. 22 tygodnie przy 10–15 h/tydzień.
Numery ADR-ów nadajemy w chwili pisania, więc niżej są tylko tytuły.

## Faza 0 — Fundament (tydz. 1)
Monorepo, uv, ruff, pytest, pre-commit, Docker Compose (Postgres, Redis, RustFS jako S3), GitHub Actions, notebook z pierwszym demem.
- [x] `docker compose up` stawia środowisko
- [x] CI zielone
- [x] README + ADR-0001 „Monorepo i Python na start”

## Faza 1 — Parser i kontrakt danych (tyg. 2–3)
CLI `parse demo.dem` → Parquet; schematy w `contracts/` z `schema_version`; własne fixtures.
Pliki: `rounds`, `players`, `ticks` (pozycje graczy co 8. tick), `events` (zabójstwa z pozycjami, bomba; granice rund w `rounds`),
`grenades` (pozycja rzutu, kąty i stan gracza przy rzucie, punkt lądowania, trajektoria).
- [x] Demo Mirage parsuje się w całości
- [x] Liczba rzutów zgadza się z eventem `grenade_thrown` (rozbieżność z notebooka 01 wyjaśniona)
- [x] Testy kontraktowe
- [x] Zmierzony czas i pamięć (punkt odniesienia, `docs/benchmarks.md`)
- [x] ADR „Parquet jako kontrakt” (ADR-0004)
- [ ] Własne demo testowe w `tests/fixtures/` z `*.expected.json`

## Faza 2 — Backend i kolejka (tyg. 4–5)
FastAPI upload, S3 (RustFS), Redis Streams (consumer groups, ack, retry), Postgres + Alembic, statusy.
- [x] Upload kończy się statusem `done`
- [x] Uszkodzone demo → `failed`, worker działa dalej
- [x] Testy integracyjne
- [x] ADR „Redis Streams zamiast arq” (ADR-0005)
- [x] Wysłany wniosek o FACEIT Downloads API (odpowiedź: dostęp dla projektów niekomercyjnych na razie wstrzymany)

## Faza 3 — Radar rundy, MVP (tyg. 6–8)
Next.js: upload, lista meczów, radar Mirage na Canvasie. Wybór rundy; granaty jako linie od rzutu do lądowania;
znaczniki zabójstw i bomby; pozycje graczy w chwili wybranego eventu; filtry.
- [x] Granaty, zabójstwa i gracze we właściwych miejscach na radarze
- [x] Pełny przepływ upload → radar w przeglądarce
- [x] GIF w README

## Faza 4 — Analityka granatów i heatmapy (tyg. 9–10)
Worker na `demo_parsed`, DuckDB: flashe, niewykorzystane granaty, obrażenia, ekonomia rundy, callouty;
heatmapy pozycji (gracz, strona, runda).
- [ ] Metryki z 3 meczów zweryfikowane w grze
- [ ] Heatmapa zawodnika zgodna z tym, co widać w powtórce
- [ ] `docs/metrics.md`

## Faza 5 — Baza profów i porównanie (tyg. 11–14)
50–80 meczów Mirage, klasteryzacja (cel → line-up + typ rzutu), próg z rozrzutu, generator `setpos`.
- [ ] ≥ 15 line-upów rozpoznanych i sprawdzonych w grze
- [ ] `setpos` działa w CS2
- [ ] Notebook z doborem parametrów

## Faza 6 — Zagrywki i execy (tyg. 15–17)
Zagrywka = zestaw granatów rzuconych przez drużynę w krótkim oknie czasu na jeden bombsite
(długość okna ustalamy z danych, nie z góry). Execy profów jako zestawy line-upów z fazy 5.
- [ ] Execy z 10 meczów profów rozpoznane i sprawdzone w powtórce
- [ ] Widok „exec → line-upy” na radarze
- [ ] Definicja zagrywki w `docs/metrics.md`

## Faza 7 — Parser w Go, eksperyment (tyg. 18–20)
demoinfocs-golang v5, te same testy kontraktowe, benchmark Rust vs Go.
- [ ] Oba parsery przechodzą te same testy
- [ ] Benchmark w README + ADR z decyzją

## Faza 8 — Wdrożenie i monitoring (tyg. 21–22)
VPS, Caddy + HTTPS, deploy z CI, Prometheus + Grafana, backupy, retencja, strona demo.
- [ ] Publiczny adres z HTTPS
- [ ] Dashboard Grafany w README
- [ ] `docs/runbook.md`

## Potem
Replay 2D · kolejne mapy · automatyczne pobieranie z FACEIT (gdy FACEIT wznowi dostęp do Downloads API dla projektów niekomercyjnych; do tego czasu ręczny upload) · AI Coach na zweryfikowanych metrykach · HE czyszczący smoke · statystyki supportu · upload spakowanych dem (`.dem.gz`, `.dem.zst`) · callout miejsca lądowania granatu · podział ekonomii na eco / force / full buy (progi z danych).
Drużyny tier 3: dema z FACEIT i ESL, widok rywala (anti-strat), konta drużyn.
