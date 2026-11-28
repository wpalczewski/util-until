# services/analytics — metryki i klasteryzacja

Worker czytający stream `demo_parsed`: liczy metryki granatów w DuckDB na plikach Parquet
i zapisuje wyniki w Postgresie. W fazie 4 także heatmapy pozycji, w fazie 5 klasteryzacja line-upów profów,
w fazie 6 rozpoznawanie zagrywek i execów.

## Zasady

- Obliczenia w SQL w DuckDB, kiedy to możliwe; Python/Polars do kroków, których SQL nie wyrazi czytelnie.
- Każda metryka ma definicję w `docs/metrics.md` (definicja, wzór, ograniczenia) **zanim** trafi do kodu.
- Metryki sprawdzamy ręcznie na prawdziwych meczach (powtórka w grze) i zapisujemy wynik weryfikacji.
- Dane o mapach (callouty, radar, nav) z plików danych mapy, nie wpisane ręcznie w kod.
- Klastry profów mają zapisaną wersję mapy i zakres dat dem; nie porównujemy rzutów gracza z line-upami sprzed zmiany mapy.
- Klasteryzacja uwzględnia typ rzutu (stojąc, w biegu, jump-throw, kucając), nie tylko pozycję.
- Próg odchylenia od line-upu liczony z rozrzutu w klastrze, nie stała wartość.

## Czego nie robimy (jeszcze)

AI Coach i LLM-y dopiero po zweryfikowaniu metryk (patrz roadmapa).
