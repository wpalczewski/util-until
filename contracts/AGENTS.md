# contracts/ — kontrakt danych

Źródło prawdy dla wszystkiego, co przepływa między serwisami. Parser (Python i Go), analityka
i API muszą być zgodne z tymi plikami. Testy kontraktowe sprawdzają to automatycznie.

## Zawartość

- `parquet/*.schema.json`: schemat każdego pliku Parquet (`grenades`, `grenade_paths`, `rounds`, `players`, `ticks`, `events`, `damage`, `flash_blinds`, `economy`): kolumny, typy, jednostki, nullable.
  Format: `name`, `schema_version` i lista `columns` (`name`, `type`: int32 | float32 | string | bool, `nullable`, `unit`, `description`).
- `messages/*.schema.json`: format wiadomości w Redis Streams (`parse`, `demo_parsed`) jako JSON Schema.
- `CHANGELOG.md`: historia wersji schematu.

## Zasady

- Każdy plik Parquet ma w metadanych `schema_version` (obecnie `"2"`, ten sam dla wszystkich plików). Zmiana schematu = podbicie wersji + wpis w `CHANGELOG.md`.
- Dodanie kolumny nullable to zmiana kompatybilna; usunięcie lub zmiana typu wymaga nowej wersji i planu migracji.
- Jednostki zawsze w opisie kolumny: współrzędne w jednostkach gry (Hammer units), czas w tickach i sekundach, kąty w stopniach.
- Nazwy kolumn: `snake_case`, po angielsku. Identyfikatory graczy jako `steamid` (uint64 zapisany jako string, żeby uniknąć problemów z precyzją w JS).

## Wymagane kolumny granatu (od v1)

Poza pozycją rzutu, kątami (`pitch`, `yaw`), trajektorią i punktem detonacji zapisujemy stan gracza
w chwili rzutu: `vel_x`, `vel_y`, `vel_z`, `is_ducking`, `is_airborne`. Bez nich nie da się w fazie 5
odróżnić jump-throwa od rzutu z miejsca.

- Rzut identyfikuje id encji pocisku + nieprzerwany ciąg ticków (silnik używa ponownie tych samych id).
- Typ granatu i rzucającego bierzemy z ostatniego `weapon_fire` granatu tego gracza przed pierwszym tickiem
  pocisku (5–14 ticków wcześniej). Dema FACEIT nie mają `grenade_thrown`; w demie BLAST oba źródła dają to samo.
- Prędkość to różnica pozycji względem poprzedniego ticku (jednostki gry na tick), bo propy `velocity_*`
  z demoparser2 są niewiarygodne.
- `is_ducking` to surowy prop `ducking`; obok zapisujemy `duck_amount` (0–1), dopóki demo testowe nie pokaże,
  która wartość oznacza rzut z kucnięcia.
- Trajektoria jest w osobnym pliku `grenade_paths` (jeden wiersz na granat na tick).

## Wymagane kolumny eventu (od v1)

`events` to jeden plik na eventy radaru (zabójstwa, bomba). Start i koniec rundy są tylko w `rounds`,
żeby te same dane nie leżały w dwóch plikach.
Minimum: `tick`, `round`, `event_type` oraz pozycje uczestników, gdy event ich ma (np. zabójca i ofiara),
z `steamid` jako string. Kolumny specyficzne dla typu eventu są nullable.

- Runda trwa od swojego startu do startu następnej (granat albo zabójstwo po `round_end` należy do tej rundy).
- Rundy liczymy od ostatniego `begin_new_match` (start meczu), numerując je po kolei. Runda przedmeczowa
  z dem FACEIT odpada, a numery rund z eventów (przesunięte w FACEIT) nie są używane.
- `bomb_site_id` to surowy numer encji z eventu; nazwę A/B dopasujemy z danych mapy, nie z kodu.
- Pozycja w eventach bomby to pozycja gracza, nie bomby.

## Gracze i ticki (od v1)

- `ticks`: stan gracza co 8. tick (`tick % 8 == 0`), tylko od startu rundy 1, więc `round` nigdy nie jest pusty.
  Martwi gracze też mają wiersze (`is_alive = false`); heatmapy filtrują je same.
- Strona (`side`) i drużyna (`players.team_name`) pochodzą z propów `team_name` i `team_clan_name`, nie z numerów drużyn.

## Obrażenia, oślepienia, ekonomia (od v2)

Parser zapisuje fakty z dema, metryki liczy analityka (`docs/metrics.md`).

- `damage`: jeden wiersz na `player_hurt`, wszystkie bronie. `attacker_steamid` i `victim_steamid` bywają puste
  (bomba, obrażenia od świata, ofiara bez encji).
- `flash_blinds`: gracz jest oślepiony, gdy prop `flash_duration` zmienił się między tickiem przed detonacją
  a tickiem detonacji (zgodne z eventem `player_blind`, którego nie ma w każdym demie).
  Dwa flashe w tym samym ticku: `grenade_id` = null.
- `economy`: propy w `freeze_end_tick` (sprzęt, saldo) i w `end_tick` (wydane w rundzie).
- `grenades.burn_end_tick`: pierwszy `inferno_expire` tej samej encji ognia co `inferno_startburn`.
- Liczniki `victim_*` w `events`: `inventory` ofiary tick przed śmiercią (w ticku śmierci jest już pusty).

## Wiadomości w kolejce

Wiadomość musi być czytelna dla każdego języka: płaski JSON, bez pickle i bez formatów specyficznych dla bibliotek.
Minimum: `message_version`, `match_id`, `created_at` (ISO 8601 UTC) i pola specyficzne dla wiadomości.
