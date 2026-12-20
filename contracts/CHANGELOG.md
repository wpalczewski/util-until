# Changelog kontraktu

## 2 (faza 4)

Wszystkie pliki Parquet mają `schema_version` = `"2"` (jeden numer dla całego kontraktu). Nowe kolumny
są nullable, więc czytelnik v1 (API) działa dalej; analityka wymaga v2.

- Nowe pliki: `damage` (każdy `player_hurt`), `flash_blinds` (oślepieni gracze na flash),
  `economy` (pieniądze i sprzęt gracza w rundzie).
- `ticks`: `place`. `grenades`: `throw_place`, `burn_end_tick`.
  `events`: `victim_smokes`, `victim_flashes`, `victim_hes`, `victim_molotovs`, `victim_incendiaries`.
- Poprawka parsera bez zmiany schematu: dema FACEIT mają rundy liczone od `begin_new_match` i granaty
  wykrywane przez `weapon_fire` (wcześniej 1 runda i 0 granatów).

## Wiadomości 1 (faza 2)

- `messages/parse.schema.json`: zadanie parsowania (`match_id`, `demo_key`), wysyła API.
- `messages/demo_parsed.schema.json`: pliki Parquet meczu są w S3 (`match_id`, `parquet_prefix`), wysyła worker parsera.

## 1 (szkic, faza 1)

Wersja 1 jest szkicem do końca fazy 1: pliki i kolumny dochodzą bez podbijania wersji, dopóki nic poza
parserem ich nie czyta. Od fazy 2 każda zmiana wymaga nowej wersji.

- `grenades`: jeden wiersz na rzut. Rzut = id encji pocisku + nieprzerwany ciąg ticków (silnik używa
  ponownie tych samych id). Prędkość w jednostkach gry na tick (bez założeń o tickrate).
- `grenade_paths`: trajektorie, jeden wiersz na granat na tick.
- `rounds`: jeden wiersz na rundę (start, koniec freeze time, koniec, zwycięzca, powód).
- `events`: zabójstwa i eventy bomby z pozycjami. `grenades` dostaje kolumnę `round`.
- `players`: gracze z nazwą drużyny i stroną startową; `ticks`: pozycja, yaw, strona, życie co 8. tick od rundy 1.
