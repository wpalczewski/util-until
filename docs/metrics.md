# Metryki

Definicje metryk analityki (faza 4+). Zasada z `services/analytics/AGENTS.md`: metryka trafia do kodu
dopiero, gdy ma tu definicję, wzór i ograniczenia. Po sprawdzeniu w powtórce dopisujemy wynik weryfikacji.

**Status całego pliku:** zakres fazy 4 przyjęty (2026-12-20); żadna metryka nie jest jeszcze zweryfikowana w grze. Fakty o danych sprawdzone na demie
Vitality vs MOUZ (de_mirage, BLAST Rivals 2026 S2); niczego nie przyjmujemy z pamięci o CS2.

Każda metryka ma: **Definicja** (co mierzy), **Wzór** (jak liczymy), **Dane** (skąd, czy są w kontrakcie),
**Ograniczenia**, **Weryfikacja** (jak sprawdzimy w grze, później wynik).

## Co jest w demie (sprawdzone)

| Źródło | Co daje | W kontrakcie v1? |
| --- | --- | --- |
| event `player_hurt` (550 w demie) | atakujący, ofiara, `weapon`, `dmg_health`, `dmg_armor`, `hitgroup`; granaty jako `hegrenade` (43) i `inferno` (54) | nie |
| event `inferno_expire` | koniec palenia się molotova/incendiary | nie |
| prop `flash_duration` (gracz) | rośnie od zera tick po `flashbang_detonate` u oślepionych graczy; potem stoi w miejscu (to wartość ustawiona przy oślepieniu, nie odliczanie) | nie |
| prop `last_place_name` (gracz) | nazwa miejsca z mapy, np. `Underpass`, `PalaceInterior` | nie |
| propy `current_equip_value`, `balance`, `cash_spent_this_round`, `round_start_equip_value` | ekonomia gracza | nie |
| prop `inventory` (gracz) | lista przedmiotów; granaty jako `Flashbang`, `Smoke Grenade`, `High Explosive Grenade`, `Molotov`, `Incendiary Grenade`; dwa flashe = dwa wpisy | nie |
| tabela `ticks` | pozycja, strona, życie co 8. tick | tak |

W demie **nie ma** eventu `player_blind`, więc oślepienia liczymy z `flash_duration`.
Jednostka `flash_duration` nie jest opisana w demoparser2 (wartości rzędu 0,7); traktujemy ją jako
„czas oślepienia w jednostkach silnika” do czasu sprawdzenia w powtórce.

## G1. Obrażenia od HE

- **Definicja:** ile punktów życia zabrał jeden granat HE wrogom i sojusznikom.
- **Wzór:** dla granatu `he` z `grenades`: suma `dmg_health` z `player_hurt`, gdzie `weapon = 'hegrenade'`,
  atakujący = `thrower_steamid`, tick = `detonate_tick` (± tolerancja do ustalenia z danych).
  Osobno: wrogowie (inna strona niż rzucający w tym ticku), sojusznicy, sam rzucający.
- **Dane:** potrzebna nowa tabela `damage` z `player_hurt` (kontrakt v2).
- **Ograniczenia:** dwa HE tego samego gracza wybuchające w tym samym ticku są nie do rozróżnienia
  (wtedy sumujemy do pierwszego i oznaczamy). `dmg_health` to obrażenia faktycznie zadane, nie „surowe”.
- **Weryfikacja:** 5 HE z różnych rund: liczba trafionych i HP przed/po w powtórce.

## G2. Obrażenia od molotova i incendiary

- **Definicja:** ile punktów życia zabrał jeden ogień wrogom i sojusznikom.
- **Wzór:** suma `dmg_health` z `player_hurt` (`weapon = 'inferno'`, atakujący = rzucający)
  w oknie od `inferno_startburn` do `inferno_expire` tego ognia.
- **Dane:** tabela `damage` + w `grenades` nowa kolumna `burn_end_tick` z `inferno_expire` (kontrakt v2).
- **Ograniczenia:** gdy ten sam gracz ma dwa ognie palące się jednocześnie, obrażeń nie przypiszemy
  jednoznacznie (oznaczamy jako niejednoznaczne). 2 molotovy w demie nie zapaliły się wcale:
  metryka = 0 i flaga „nie zapalił się”.
- **Weryfikacja:** 5 ogni: kto wszedł w ogień i ile HP stracił.

## G3. Skuteczność flasha

- **Definicja:** kogo oślepił jeden flash i na jak długo; osobno wrogowie, sojusznicy i rzucający.
- **Wzór:** dla flasha z `detonate_tick = d`: gracze, u których `flash_duration` w ticku `d + 1` jest
  większe niż w ticku `d`. Metryki: liczba oślepionych wrogów, suma i maksimum `flash_duration` u wrogów,
  liczba oślepionych sojuszników, czy flash dał asystę (`assistedflash` w `player_death`, już w `events`).
- **Dane:** nowa tabela `flash_blinds` (`grenade_id`, `steamid`, `flash_duration`) liczona w parserze
  w pełnej rozdzielczości ticków, nie z próbki co 8. tick (kontrakt v2).
- **Ograniczenia:** dwa flashe wybuchające w tym samym ticku są nie do rozdzielenia. Opóźnienie „tick + 1”
  widać na sprawdzonym przykładzie, do potwierdzenia na wszystkich flashach meczu.
  Jednostka `flash_duration` niepewna (wyżej).
- **Weryfikacja:** 10 flashy: kto ma biały ekran w powtórce i jak długo.

## G4. Niewykorzystane granaty przy śmierci

- **Definicja:** ile granatów gracz miał przy sobie, gdy zginął (utility, które przepadło).
- **Wzór:** dla każdej śmierci (`player_death`): liczba wpisów granatów w `inventory` ofiary w ticku
  przed śmiercią, według typu (mapowanie nazw z tabeli wyżej na `smoke | flash | he | molotov | incendiary`).
  Agregaty: na gracza, na drużynę, na rundę.
- **Dane:** w `events` (wiersze `kill`) nowe kolumny liczników `victim_smokes`, `victim_flashes`, `victim_hes`,
  `victim_molotovs`, `victim_incendiaries` (kontrakt v2; listy nie są typem kontraktu).
- **Ograniczenia:** nie liczymy granatów graczy, którzy przeżyli rundę (przechodzą do następnej, to nie strata).
  Wartości pieniężnej nie liczymy, bo wymagałaby cen z gry wpisanych ręcznie.
- **Weryfikacja:** 5 śmierci: ekwipunek ofiary w powtórce.

## E1. Ekonomia rundy

- **Definicja:** z jakim sprzętem i pieniędzmi drużyna weszła w rundę.
- **Wzór:** na gracza w rundzie: `current_equip_value` i `balance` w ticku `freeze_end_tick`,
  `cash_spent_this_round` w ticku `end_tick`. Na drużynę: sumy.
- **Dane:** nowa tabela `economy` (runda × gracz, kontrakt v2).
- **Ograniczenia:** zakupy po końcu freeze time nie są w `current_equip_value` z `freeze_end_tick`,
  dlatego wydane pieniądze bierzemy z końca rundy. Podział na eco / force / full buy **nie** wchodzi
  do szkicu: progi ustalimy z rozkładu danych, nie z głowy.
- **Weryfikacja:** 3 rundy: wartości ekwipunku z tabeli wyników w powtórce.

## C1. Callouty

- **Definicja:** nazwa miejsca na mapie dla pozycji gracza i dla rzutu granatu.
- **Wzór:** pozycja gracza: `last_place_name` z ticku. Miejsce rzutu: `last_place_name` rzucającego
  w `throw_tick`. Miejsce lądowania: miejsce najbliższej zapisanej pozycji gracza z tego meczu
  (najbliższy sąsiad po x, y, z) w promieniu do ustalenia.
- **Dane:** w `ticks` nowa kolumna `place`; w `grenades` `throw_place` (kontrakt v2).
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
- **Kolejny krok:** kontrakt v2 w parserze: tabele `damage`, `flash_blinds`, `economy`, kolumny
  `ticks.place`, `grenades.burn_end_tick`, `grenades.throw_place` i liczniki granatów ofiary w `events`;
  `schema_version` = `2`.
- **Weryfikacja:** potrzebne jeszcze dwa dema Mirage (DoD: metryki z 3 meczów sprawdzone w grze).
