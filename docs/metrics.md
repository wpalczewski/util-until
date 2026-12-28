# Metryki

Definicje metryk analityki (faza 4+). Zasada z `services/analytics/AGENTS.md`: metryka trafia do kodu
dopiero, gdy ma tu definicję, wzór i ograniczenia. Po sprawdzeniu w powtórce dopisujemy wynik weryfikacji.

**Status całego pliku:** zakres fazy 4 przyjęty (2026-12-20), dane w kontrakcie v2; żadna metryka nie jest
jeszcze zweryfikowana w grze. Fakty o danych sprawdzone na demie Vitality vs MOUZ (de_mirage, BLAST Rivals
2026 S2) i dwóch demach FACEIT (de_mirage); niczego nie przyjmujemy z pamięci o CS2.

Każda metryka ma: **Definicja** (co mierzy), **Wzór** (jak liczymy), **Dane** (skąd, czy są w kontrakcie),
**Ograniczenia**, **Weryfikacja** (jak sprawdzimy w grze, później wynik).

## Co jest w demie (sprawdzone)

| Źródło | Co daje | W kontrakcie |
| --- | --- | --- |
| event `player_hurt` (550 w demie) | atakujący, ofiara, `weapon`, `dmg_health`, `dmg_armor`, `hitgroup`; granaty jako `hegrenade` (43) i `inferno` (54) | v2: `damage` |
| event `inferno_expire` | koniec palenia się molotova/incendiary | v2: `grenades.burn_end_tick` |
| prop `flash_duration` (gracz) | zmienia się u oślepionych graczy w ticku `flashbang_detonate`; potem stoi w miejscu (to wartość ustawiona przy oślepieniu, nie odliczanie) | v2: `flash_blinds` |
| prop `last_place_name` (gracz) | nazwa miejsca z mapy, np. `Underpass`, `PalaceInterior` | v2: `ticks.place`, `grenades.throw_place` |
| propy `current_equip_value`, `balance`, `cash_spent_this_round`, `round_start_equip_value` | ekonomia gracza | v2: `economy` (bez `round_start_equip_value`) |
| prop `inventory` (gracz) | lista przedmiotów; granaty jako `Flashbang`, `Smoke Grenade`, `High Explosive Grenade`, `Molotov`, `Incendiary Grenade`; dwa flashe = dwa wpisy | v2: liczniki `victim_*` w `events` |
| tabela `ticks` | pozycja, strona, życie co 8. tick | v1 |

W demie z BLAST **nie ma** eventu `player_blind`, więc oślepienia liczymy z `flash_duration`. Dema FACEIT
ten event mają: zmiana `flash_duration` między tickiem przed detonacją a tickiem detonacji daje dokładnie te
same pary (gracz, flash) i te same wartości co `player_blind.blind_duration` (130/130 i 179/179). Jednostka
nie jest opisana w demoparser2 (wartości od ok. 0,2 do ok. 5); prawdopodobnie sekundy, do potwierdzenia
w powtórce.


## G1. Obrażenia od HE

- **Definicja:** ile punktów życia zabrał jeden granat HE wrogom i sojusznikom.
- **Wzór:** dla granatu `he` z `grenades`: suma `dmg_health` z `player_hurt`, gdzie `weapon = 'hegrenade'`,
  atakujący = `thrower_steamid`, tick = `detonate_tick` (tolerancja 0, pomiar niżej).
  Osobno: wrogowie (inna strona niż rzucający w tej rundzie), sojusznicy, sam rzucający.
- **Pomiar tolerancji (2026-12-22):** na 3 demach 139 ze 150 trafień `hegrenade` ma dokładnie tick
  `detonate_tick` HE tego atakującego. Pozostałe 11 (po 1–2 HP) wypada między `throw_tick` a `detonate_tick`,
  czyli w trakcie lotu granatu; to nie wybuch, więc G1 ich nie liczy. Strona gracza nie zmienia się
  w rundzie (sprawdzone w `ticks` na 3 demach), więc bierzemy jedną na rundę.
- **Kod:** `services/analytics/src/analytics/he_damage.py`, tabela `he_damage` (wiersz na granat HE).
- **Dane:** tabela `damage` (kontrakt v2).
- **Ograniczenia:** dwa HE tego samego gracza wybuchające w tym samym ticku są nie do rozróżnienia
  (wtedy sumujemy do pierwszego i oznaczamy). `dmg_health` to obrażenia faktycznie zadane, nie „surowe”.
- **Weryfikacja:** 5 HE z różnych rund: liczba trafionych i HP przed/po w powtórce.

## G2. Obrażenia od molotova i incendiary

- **Definicja:** ile punktów życia zabrał jeden ogień wrogom i sojusznikom.
- **Wzór:** suma `dmg_health` z `player_hurt` (`weapon = 'inferno'`, atakujący = rzucający)
  w oknie od `inferno_startburn` do `inferno_expire` tego ognia (oba ticki włącznie).
  Osobno: wrogowie, sojusznicy, sam rzucający (strona jak w G1).
- **Pomiar (2026-12-23):** na 3 demach wszystkie 194 trafienia `inferno` wypadają w oknie dokładnie jednego
  ognia rzucającego, a dwa ognie jednego gracza ani razu nie palą się naraz. 3 trafienia z bronią `molotov`
  (po 1–2 HP) wypadają w trakcie lotu granatu; G2 ich nie liczy, tak jak G1 nie liczy trafień HE w locie.
- **Dane:** tabela `damage` + `grenades.burn_end_tick` (kontrakt v2).
- **Ograniczenia:** gdy ten sam gracz ma dwa ognie palące się jednocześnie, obrażeń nie przypiszemy
  jednoznacznie: trafienie ze wspólnego okna dostaje ogień, który zapalił się pierwszy, a oba mają
  `ambiguous = true`. Granaty, które nie zapaliły się wcale (2 w każdym z 3 dem): metryka = 0 i `ignited = false`.
- **Kod:** `services/analytics/src/analytics/fire_damage.py`, tabela `fire_damage` (wiersz na molotov/incendiary).
- **Weryfikacja:** 5 ogni: kto wszedł w ogień i ile HP stracił.

## G3. Skuteczność flasha

- **Definicja:** kogo oślepił jeden flash i na jak długo; osobno wrogowie, sojusznicy i rzucający.
- **Wzór:** dla flasha z `detonate_tick = d`: **żywi** gracze, u których `flash_duration` w ticku `d` jest
  inne niż w ticku `d - 1` (nowa wartość może być też mniejsza). Metryki: liczba oślepionych wrogów, suma
  i maksimum `flash_duration` u wrogów, liczba oślepionych sojuszników, czy rzucający oślepił siebie,
  liczba zabójstw z asystą tego flasha (`assistedflash` w `player_death`, już w `events`).
  Asystę dostaje ostatni flash asystującego, który oślepił ofiarę w tej rundzie przed śmiercią.
- **Pomiar (2026-12-23):** 3 dema, 303 flashe, 555 oślepień. 22 oślepienia dotyczą martwych graczy (prop
  zmienia się też u nich), więc ich nie liczymy. Wszystkie 17 asyst flashem ma pasujący flash asystującego,
  a jeden flash dał 2 asysty, dlatego liczymy zabójstwa zamiast flagi tak/nie.
- **Dane:** tabela `flash_blinds` liczona w parserze w pełnej rozdzielczości ticków, nie z próbki
  co 8. tick (kontrakt v2).
- **Ograniczenia:** dwa flashe wybuchające w tym samym ticku są nie do rozdzielenia: ich oślepienia mają
  `grenade_id` = null (w demie z BLAST 1 taki tick, 3 oślepienia). Takie flashe mają `ambiguous = true`
  i `NULL` zamiast liczb, bo nie wiemy, kogo oślepiły. Życie gracza bierzemy z ostatniego wiersza `ticks`
  (co 8. tick), więc śmierć tuż przed wybuchem może umknąć. Jednostka `flash_duration` niepewna (wyżej).
- **Kod:** `services/analytics/src/analytics/flash_effects.py`, tabela `flash_effects` (wiersz na flash).
- **Weryfikacja:** 10 flashy: kto ma biały ekran w powtórce i jak długo.

## G4. Niewykorzystane granaty przy śmierci

- **Definicja:** ile granatów gracz miał przy sobie, gdy zginął (utility, które przepadło).
- **Wzór:** dla każdej śmierci (`player_death`): liczba wpisów granatów w `inventory` ofiary w ticku
  przed śmiercią, według typu (mapowanie nazw z tabeli wyżej na `smoke | flash | he | molotov | incendiary`).
  Nie liczymy śmierci:
  1. przed `freeze_end_tick` (runda jeszcze nie trwa) i przed rundą 1 (bez numeru rundy);
  2. z bronią `world` po `end_tick`; inne śmierci po końcu rundy zostają, np. od wybuchu bomby;
  3. drugiej i kolejnej tego samego gracza w rundzie;
  4. bez `victim_steamid`, bo nie wiemy, czyje to granaty.

  Agregaty (na gracza, na drużynę, na rundę) to `GROUP BY` na tabeli wynikowej, bez osobnych tabel.
- **Dane:** w `events` (wiersze `kill`) liczniki `victim_smokes`, `victim_flashes`, `victim_hes`,
  `victim_molotovs`, `victim_incendiaries` (kontrakt v2). W ticku śmierci `inventory` jest już pusty,
  dlatego liczymy tick wcześniej.
- **Ograniczenia:** nie liczymy granatów graczy, którzy przeżyli rundę (przechodzą do następnej, to nie strata).
  Wartości pieniężnej nie liczymy, bo wymagałaby cen z gry wpisanych ręcznie.
- **Pomiar (2026-12-27):** w demie BLAST liczą się wszystkie 143 śmierci. W dwóch demach FACEIT odpada 27
  z 354: 14 przed rundą 1, 9 przed `freeze_end_tick`, 2 z `world` po końcu meczu, 1 bez ofiary i 1 druga śmierć.
  Ta ostatnia (demo `19ccd7ce`, runda 14, tick 99875) to prawdopodobnie bot przejęty przez martwego gracza;
  do sprawdzenia w powtórce.
- **Kod:** `services/analytics/src/analytics/unused_grenades.py`, tabela `unused_grenades` (wiersz na śmierć,
  także z samymi zerami, żeby dało się liczyć średnie).
- **Weryfikacja:** 5 śmierci: ekwipunek ofiary w powtórce.

## E1. Ekonomia rundy

- **Definicja:** z jakim sprzętem i pieniędzmi drużyna weszła w rundę.
- **Wzór:** na gracza w rundzie: `current_equip_value` i `balance` w ticku `freeze_end_tick`,
  `cash_spent_this_round` w ticku `end_tick`. Na drużynę: sumy.
- **Dane:** tabela `economy` (runda × gracz, kontrakt v2).
- **Ograniczenia:** zakupy po końcu freeze time nie są w `current_equip_value` z `freeze_end_tick`,
  dlatego wydane pieniądze bierzemy z końca rundy. Podział na eco / force / full buy **nie** wchodzi
  do szkicu: progi ustalimy z rozkładu danych, nie z głowy.
- **Weryfikacja:** 3 rundy: wartości ekwipunku z tabeli wyników w powtórce.

## C1. Callouty

- **Definicja:** nazwa miejsca na mapie dla pozycji gracza i dla rzutu granatu.
- **Wzór:** pozycja gracza: `last_place_name` z ticku. Miejsce rzutu: `last_place_name` rzucającego
  w `throw_tick`. Miejsce lądowania: miejsce najbliższej zapisanej pozycji gracza z tego meczu
  (najbliższy sąsiad po x, y, z) w promieniu do ustalenia.
- **Dane:** `ticks.place` i `grenades.throw_place` (kontrakt v2).
- **Ograniczenia:** miejsce lądowania jest przybliżeniem: tam, gdzie nikt nie stał (np. dachy),
  dostaje najbliższe miejsce albo `null`. Nazwy są surowe z gry (`PalaceInterior`), tłumaczenie na
  callouty graczy („Palace”) to osobna tabela danych mapy.
- **Weryfikacja:** 10 granatów: miejsce lądowania na radarze vs w powtórce.

## H1. Heatmapa pozycji

- **Definicja:** gdzie gracz (albo strona) spędza czas w rundach.
- **Wzór:** liczba wierszy `ticks` z `is_alive = true` w każdej komórce siatki na radarze, od
  `freeze_end_tick` do `end_tick` rundy; filtry: gracz, strona, runda; wynik znormalizowany do udziału
  (suma = 1), żeby porównywać mecze różnej długości.
- **Dane:** `ticks` (już w kontrakcie v1) + `rounds`.
- **Ograniczenia:** próbka co 8. tick; rozmiar komórki to parametr widoku (do ustalenia), nie fakt o grze.
  Wysokość (`z`) pomijamy, więc piętra nakładają się na siebie.
- **Weryfikacja:** heatmapa jednego zawodnika z 3 rund vs jego ruch w powtórce.

## Zakres fazy 4 (przyjęty 2026-12-20)

- **Wchodzą:** G1, G2, G3, G4, E1, H1 oraz z C1 miejsce gracza i miejsce rzutu.
- **Później:** miejsce lądowania granatu (C1, przybliżenie), podział ekonomii na eco / force / full buy.
- **Dane:** kontrakt v2 w parserze (2026-12-20): tabele `damage`, `flash_blinds`, `economy`, kolumny
  `ticks.place`, `grenades.burn_end_tick`, `grenades.throw_place` i liczniki granatów ofiary w `events`.
- **Weryfikacja:** dema są (BLAST + 2 FACEIT, po 21–22 rundy); parser obsługuje oba źródła.
