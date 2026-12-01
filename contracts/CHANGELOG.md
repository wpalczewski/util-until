# Changelog kontraktu

## 1 (szkic, faza 1)

Wersja 1 jest szkicem do końca fazy 1: pliki i kolumny dochodzą bez podbijania wersji, dopóki nic poza
parserem ich nie czyta. Od fazy 2 każda zmiana wymaga nowej wersji.

- `grenades`: jeden wiersz na rzut. Rzut = id encji pocisku + nieprzerwany ciąg ticków (silnik używa
  ponownie tych samych id). Prędkość w jednostkach gry na tick (bez założeń o tickrate).
- `grenade_paths`: trajektorie, jeden wiersz na granat na tick.
- `rounds`: jeden wiersz na rundę (start, koniec freeze time, koniec, zwycięzca, powód).
- `events`: zabójstwa i eventy bomby z pozycjami. `grenades` dostaje kolumnę `round`.
- `players`: gracze z nazwą drużyny i stroną startową; `ticks`: pozycja, yaw, strona, życie co 8. tick od rundy 1.
