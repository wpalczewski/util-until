# Słownik

Pojęcia, które agent i człowiek muszą rozumieć tak samo.

## CS2

- **Demo (`.dem`)**: nagranie meczu; zawiera stan gry tick po ticku i zdarzenia (eventy).
- **Tick**: jedna klatka symulacji serwera. Dema CS2 mają 64 ticki/s. Czas w sekundach = tick / 64.
- **Event**: zdarzenie w demie (np. rzut granatu, detonacja, oślepienie, zabójstwo) z numerem ticka.
- **Utility**: granaty: smoke, flash, HE, molotov/incendiary, decoy.
- **Line-up**: powtarzalny sposób rzutu: pozycja + kąt celowania + typ rzutu, prowadzący do tego samego miejsca lądowania.
- **Typ rzutu**: z miejsca, w biegu, jump-throw (skok + rzut), kucając; LPM (mocny), PPM (słaby), LPM+PPM (średni). Ta sama pozycja i kąt z innym typem rzutu daje inny tor lotu.
- **One-way**: smoke, przez który jedna strona widzi przeciwnika, a druga nie. Często efekt nieprecyzyjnego rzutu.
- **Callout**: nazwa miejsca na mapie (np. Window, Connector, Jungle na Mirage).
- **Jednostki gry**: współrzędne X, Y, Z w jednostkach silnika (Hammer units), nie w metrach.
- **Radar**: obraz mapy z góry; przeliczenie współrzędnych gry na piksele wymaga `pos_x`, `pos_y`, `scale` z danych mapy.
- **Ekonomia rundy**: eco (prawie bez zakupów), force buy (zakup za wszystko mimo braku pieniędzy), full buy (pełny zakup).
- **`setpos` / `setang`**: komendy konsoli ustawiające pozycję i kąt widoku gracza (wymagają `sv_cheats 1` na prywatnym serwerze).

## Projekt

- **Kontrakt danych**: schematy w `contracts/`, których muszą trzymać się wszystkie serwisy.
- **Fixture**: małe, własnoręcznie nagrane demo testowe ze znanym wynikiem (`*.expected.json`).
- **Klaster celu**: grupa granatów lądujących w tym samym miejscu (warstwa 1 klasteryzacji).
- **Klaster line-upu**: w obrębie celu grupa rzutów z tego samego miejsca i tego samego typu (warstwa 2).
- **ADR**: Architecture Decision Record, krótki zapis decyzji technicznej.
