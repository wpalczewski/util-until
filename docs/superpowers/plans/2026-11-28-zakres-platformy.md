# Zmiana zakresu: platforma analityczna z granatami jako rdzeniem — plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Zapisać nowy zakres projektu (ADR-0003) i dostosować do niego AGENTS.md, roadmapę i opis kontraktu.

**Architecture:** Tylko dokumentacja, bez kodu. ADR-0003 jest dokumentem projektu; pozostałe pliki go odzwierciedlają.

**Tech Stack:** Markdown.

**Spec:** projekt zaakceptowany w rozmowie 2026-11-28, zapisywany w Task 1 jako `docs/adr/0003-zakres-platforma-analityczna.md`.

## Global Constraints

- Dokumentacja po polsku; krótko i konkretnie (AGENTS.md: ~10% czasu na docs).
- Bez dopisków o Claude w plikach, commitach i PR-ach.
- Nie zmieniamy plików `contracts/*.schema.json` (jeszcze nie istnieją); `contracts/AGENTS.md` opisuje tylko listę plików i wymagane kolumny.
- Roadmapa nie podaje numerów przyszłych ADR-ów, tylko ich tytuły.
- Branch: `docs/platform-scope` utworzony z `feat/first-demo-notebook`.

## Review Focus

- Niespójne numery faz: każda wzmianka o „fazie 6” (Go) i „fazie 7” (wdrożenie) w repo musi wskazywać nową numerację (Go = 7, wdrożenie = 8). Sprawdzenie: grep w Task 3.
- Sprzeczność „tylko granaty”: żaden plik nie może dalej mówić, że MVP obejmuje wyłącznie granaty. Sprawdzenie: grep w Task 3.
- Wymyślone fakty o CS2: ADR ani roadmapa nie podają liczb (czasy, promienie, okna czasowe execów) — okno czasowe zagrywki zostaje „do ustalenia z danych w F6”.
- Parser liczący metryki: opis F1 nie może sugerować, że parser liczy heatmapy lub execy (to analityka).

---

### Task 1: ADR-0003

**Files:**
- Create: `docs/adr/0003-zakres-platforma-analityczna.md` (z szablonu `0000-template.md`)

- [ ] **Step 1:** Utwórz branch `git switch -c docs/platform-scope`.
- [ ] **Step 2:** Napisz ADR: status „przyjęta”, data 2026-11-28, faza 0. Kontekst: odbiorcy (drużyny tier 3, gracze uczący się granatów profów w kontekście zagrywek). Opcje: A (ta sama kolejność faz, szerszy zakres) — wybrana; B (najpierw podgląd bez backendu); C (od razu roadmapa całej platformy). Konsekwencje: ~22 tyg., szerszy kontrakt w F1, nowa F6, ograniczenie kosztu hostingu, poza zakresem: płatności, konta, auto-pobieranie dem.
- [ ] **Step 3:** Commit: `docs(adr): add adr-0003 platform scope with grenades as core`.

### Task 2: AGENTS.md, ROADMAP.md, contracts/AGENTS.md, parser-go/AGENTS.md

**Files:**
- Modify: `AGENTS.md` (sekcja „Czym jest projekt”, linia o zakresie MVP)
- Modify: `docs/ROADMAP.md` (cały układ faz)
- Modify: `contracts/AGENTS.md` (lista plików Parquet + sekcja o eventach)
- Modify: `services/parser-go/AGENTS.md` (faza 6 → 7, „ADR-0005” → „ADR z decyzją”)
- Modify: `AGENTS.md` architektura: „w fazie 6 też Go” → „w fazie 7 też Go”

- [ ] **Step 1:** AGENTS.md: opis projektu = platforma analityczna CS2 dla drużyn tier 3 i graczy; granaty to najbardziej rozbudowana sekcja. MVP: ręczny upload, de_mirage, parsowanie meczu i radar rundy (gracze, eventy, granaty: skąd i gdzie wylądował).
- [ ] **Step 2:** ROADMAP.md: F0 bez zmian; F1 kontrakt `rounds`, `players`, `ticks` (co 8. tick), `events` (zabójstwa z pozycjami, bomba, start/koniec rundy), `grenades` (rzut + kąty + stan gracza, lądowanie, trajektoria); F2 bez zmian; F3 radar: wybór rundy, linie rzut→lądowanie, znaczniki zabójstw i bomby, pozycje graczy w chwili eventu; F4 metryki granatów + heatmapy (gracz, strona, runda); F5 bez zmian; nowa F6 „Zagrywki i execy” z DoD; F7 Go (było F6); F8 wdrożenie (było F7); suma ~22 tyg.; „Potem” + drużyny tier 3 (FACEIT/ESL, widok rywala, konta drużyn); ADR-y bez numerów.
- [ ] **Step 3:** contracts/AGENTS.md: lista plików `grenades`, `rounds`, `players`, `ticks`, `events`; krótka sekcja „Wymagane kolumny eventu (od v1)”: `tick`, `round`, `event_type`, pozycje uczestników (gdy event ma uczestników), `steamid` jako string.
- [ ] **Step 4:** parser-go/AGENTS.md i AGENTS.md: nowa numeracja faz.
- [ ] **Step 5:** Commit: `docs: widen scope to analytics platform with grenades as core`.

### Task 3: Weryfikacja spójności

- [ ] **Step 1:** Run: `grep -rn -i -e "faz[aęie] 6" -e "faz[aęie] 7" -e "ADR-000[4-9]" --include='*.md' . | grep -v docs/superpowers`
  Expected: każda wzmianka zgodna z nową numeracją (Go = 7, wdrożenie = 8), brak numerów przyszłych ADR-ów.
- [ ] **Step 2:** Run: `grep -rn -i "tylko granat" --include='*.md' . | grep -v docs/superpowers`
  Expected: brak wyników poza ADR-0003 (kontekst decyzji).
- [ ] **Step 3:** Run: `pre-commit run --all-files` — Expected: wszystko Passed.
