# contracts/ — kontrakt danych

Źródło prawdy dla wszystkiego, co przepływa między serwisami. Parser (Python i Go), analityka
i API muszą być zgodne z tymi plikami. Testy kontraktowe sprawdzają to automatycznie.

## Zawartość

- `parquet/*.schema.json`: schemat każdego pliku Parquet (`grenades`, `rounds`, `players`, `ticks`, `events`): kolumny, typy, jednostki, nullable.
- `messages/*.schema.json`: format wiadomości w Redis Streams (`parse`, `demo_parsed`) jako JSON Schema.
- `CHANGELOG.md`: historia wersji schematu.

## Zasady

- Każdy plik Parquet ma w metadanych `schema_version` (np. `"1"`). Zmiana schematu = podbicie wersji + wpis w `CHANGELOG.md`.
- Dodanie kolumny nullable to zmiana kompatybilna; usunięcie lub zmiana typu wymaga nowej wersji i planu migracji.
- Jednostki zawsze w opisie kolumny: współrzędne w jednostkach gry (Hammer units), czas w tickach i sekundach, kąty w stopniach.
- Nazwy kolumn: `snake_case`, po angielsku. Identyfikatory graczy jako `steamid` (uint64 zapisany jako string, żeby uniknąć problemów z precyzją w JS).

## Wymagane kolumny granatu (od v1)

Poza pozycją rzutu, kątami (`pitch`, `yaw`), trajektorią i punktem detonacji zapisujemy stan gracza
w chwili rzutu: `vel_x`, `vel_y`, `vel_z`, `is_ducking`, `is_airborne`. Bez nich nie da się w fazie 5
odróżnić jump-throwa od rzutu z miejsca.

## Wymagane kolumny eventu (od v1)

`events` to jeden plik na wszystkie typy eventów potrzebne radarowi (zabójstwa, bomba, start i koniec rundy).
Minimum: `tick`, `round`, `event_type` oraz pozycje uczestników, gdy event ich ma (np. zabójca i ofiara),
z `steamid` jako string. Kolumny specyficzne dla typu eventu są nullable.

## Wiadomości w kolejce

Wiadomość musi być czytelna dla każdego języka: płaski JSON, bez pickle i bez formatów specyficznych dla bibliotek.
Minimum: `message_version`, `match_id`, `created_at` (ISO 8601 UTC) i pola specyficzne dla wiadomości.
