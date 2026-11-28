# ADR-0003: Zakres — platforma analityczna z granatami jako rdzeniem

- **Status:** przyjęta
- **Data:** 2026-11-28
- **Faza:** 0

## Kontekst

Projekt startował jako analizator samych granatów („MVP: tylko granaty”). Docelowi odbiorcy to jednak
drużyny tier 3, dla których rozbudowane platformy analityczne są za drogie, oraz zwykli gracze, którzy
chcą uczyć się granatów zawodowców w kontekście zagrywek i execów. Potrzebny jest szerszy zakres,
bez rozsadzenia projektu jednej osoby uczącej się tych technologii.

## Rozważane opcje

1. **Ta sama kolejność faz, szerszy zakres**: kontrakt w fazie 1 obejmuje od razu rundy, graczy, ticki
   i eventy; mapa pokazuje rundę, a nie tylko granaty; heatmapy w analityce; nowa faza na execy.
   Plusy: nic nie wyrzucamy, nauka backendu zostaje. Minus: pierwszy efekt w przeglądarce ok. 8. tygodnia.
2. **Najpierw podgląd bez backendu**: przeglądarka czyta Parquet lokalnie zaraz po fazie 1.
   Plus: szybki efekt. Minus: część frontendu do przepisania, gdy pojawi się API.
3. **Od razu roadmapa całej platformy** (heatmapy, execy, funkcje drużyn): za wcześnie, bo nie wiemy
   jeszcze, co da się rzetelnie wyciągnąć z dem (notebook 01 już pokazał rozbieżność w liczbie granatów).

## Decyzja

Wybieramy opcję 1, ponieważ zachowuje kolejność nauki i architekturę, a dane z fazy 1 wystarczą
później do heatmap i execów. Granaty pozostają najbardziej rozbudowaną sekcją.

## Konsekwencje

- MVP: ręczny upload, de_mirage, parsowanie meczu i radar rundy (gracze, eventy, granaty: skąd i gdzie wylądował).
- Kontrakt v1 dostaje plik `events`; parser dalej niczego nie liczy (heatmapy i execy to analityka).
- Nowa faza „Zagrywki i execy”; Go i wdrożenie przesuwają się o jedną fazę; całość ok. 22 tygodnie.
- Ograniczenia: jeden programista, niski koszt hostingu (dema mają setki MB).
- Poza zakresem na teraz: płatności, konta drużyn, automatyczne pobieranie dem (FACEIT, ESL) — w „Potem”.
- Wracamy do decyzji po fazie 4: jeśli heatmapy i metryki z prawdziwych meczów okażą się niewiarygodne,
  faza execów zmniejsza się albo przechodzi do „Potem”.
