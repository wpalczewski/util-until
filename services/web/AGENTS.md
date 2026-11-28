# services/web — Next.js

Upload dem, lista meczów i radar rundy na Mirage: granaty (rzut → lądowanie), zabójstwa, bomba, pozycje graczy.

## Zasady

- TypeScript w trybie `strict`. Typy odpowiedzi API generowane z OpenAPI, nie pisane ręcznie.
- Mapa radaru na Canvasie. Przeliczanie współrzędnych gry na piksele w jednej, przetestowanej funkcji
  (`gameToRadar`) korzystającej z `pos_x`, `pos_y`, `scale` z danych mapy. Żadnych magicznych liczb w komponentach.
- Najpierw działa, potem ładnie: prosty UI i jedna biblioteka komponentów zamiast własnego design systemu.
- Komponenty małe; logika (filtry, przeliczenia) poza komponentami, żeby dało się ją testować.
- PixiJS dopiero przy replayu 2D, jeśli zwykły Canvas okaże się za wolny (decyzja w ADR).

## Weryfikacja

Smoke rzucony w znane miejsce w grze (np. Window na Mirage) musi wylądować na radarze we właściwym miejscu.
