# services/parser-go — parser dem (Go), faza 7

Druga implementacja parsera, tworzona jako **uczciwy eksperyment porównawczy** z `parser-py`.
Wynik nie jest z góry założony: demoparser2 ma rdzeń w Rust i może być szybszy.

## Zasady

- Biblioteka: `github.com/markus-wa/demoinfocs-golang/v5`.
- Wyjście identyczne z `parser-py`: te same pliki Parquet, ten sam `schema_version`, te same testy kontraktowe.
- Czyta ten sam stream `parse` (osobna consumer group lub ta sama, zależnie od trybu benchmarku) i publikuje ten sam `demo_parsed`.
- Wybór parsera przez zmienną środowiskową, np. `PARSER_IMPL=py|go`.
- Idiomatyczne Go: jawna obsługa błędów, `context.Context`, bez paniki w ścieżce zadania.

## Benchmark (wynik w README i w ADR z decyzją)

Mierzymy na tych samych demach: czas parsowania, szczytową pamięć RAM, rozmiar obrazu Dockera
i przepustowość przy 10 demach naraz. Kryteria wyboru zapisz w ADR **przed** pomiarem.

## Nauka

Właściciel uczy się Go od zera w tej fazie. Tłumacz różnice względem Pythona (typy, błędy,
goroutines, kanały) przy pierwszym ich użyciu.
