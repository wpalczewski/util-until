# Roadmapa — CS2 Utility Lab

Skrót roadmapy dla agentów i dla ciebie. Pełna wersja z uzasadnieniami: dokument „CS2 Utility Lab — Roadmap projektu”.
Fazę zamykasz dopiero, gdy cała jej lista Definition of Done jest odhaczona. Ok. 19 tygodni przy 10–15 h/tydzień.

## Faza 0 — Fundament (tydz. 1)
Monorepo, uv, ruff, pytest, pre-commit, Docker Compose (Postgres, Redis, RustFS jako S3), GitHub Actions, notebook z pierwszym demem.
- [ ] `docker compose up` stawia środowisko
- [ ] CI zielone
- [ ] README + ADR-0001 „Monorepo i Python na start”

## Faza 1 — Parser i kontrakt danych (tyg. 2–3)
CLI `parse demo.dem` → Parquet; schematy w `contracts/` z `schema_version`; stan gracza przy rzucie; własne fixtures.
- [ ] Demo Mirage parsuje się w całości
- [ ] Testy kontraktowe
- [ ] Zmierzony czas i pamięć (punkt odniesienia)
- [ ] ADR-0003 „Parquet jako kontrakt”

## Faza 2 — Backend i kolejka (tyg. 4–5)
FastAPI upload, S3 (RustFS), Redis Streams (consumer groups, ack, retry), Postgres + Alembic, statusy.
- [ ] Upload kończy się statusem `done`
- [ ] Uszkodzone demo → `failed`, worker działa dalej
- [ ] Testy integracyjne
- [ ] ADR-0004 „Redis Streams zamiast arq”
- [ ] Wysłany wniosek o FACEIT Downloads API

## Faza 3 — Mapa granatów, MVP (tyg. 6–8)
Next.js: upload, lista meczów, radar Mirage na Canvasie, granaty, filtry.
- [ ] Granaty we właściwych miejscach na radarze
- [ ] Pełny przepływ upload → mapa w przeglądarce
- [ ] GIF w README

## Faza 4 — Analityka granatów (tyg. 9–10)
Worker na `demo_parsed`, DuckDB: flashe, niewykorzystane granaty, obrażenia, ekonomia rundy, callouty.
- [ ] Metryki z 3 meczów zweryfikowane w grze
- [ ] `docs/metrics.md`

## Faza 5 — Baza profów i porównanie (tyg. 11–14)
50–80 meczów Mirage, klasteryzacja (cel → line-up + typ rzutu), próg z rozrzutu, generator `setpos`.
- [ ] ≥ 15 line-upów rozpoznanych i sprawdzonych w grze
- [ ] `setpos` działa w CS2
- [ ] Notebook z doborem parametrów

## Faza 6 — Parser w Go, eksperyment (tyg. 15–17)
demoinfocs-golang v5, te same testy kontraktowe, benchmark Rust vs Go.
- [ ] Oba parsery przechodzą te same testy
- [ ] Benchmark w README + ADR-0005 z decyzją

## Faza 7 — Wdrożenie i monitoring (tyg. 18–19)
VPS, Caddy + HTTPS, deploy z CI, Prometheus + Grafana, backupy, retencja, strona demo.
- [ ] Publiczny adres z HTTPS
- [ ] Dashboard Grafany w README
- [ ] `docs/runbook.md`

## Potem
Replay 2D · kolejne mapy · automatyczne pobieranie z FACEIT · AI Coach na zweryfikowanych metrykach · HE czyszczący smoke · statystyki supportu.
