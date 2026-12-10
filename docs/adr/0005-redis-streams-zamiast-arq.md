# ADR-0005: Redis Streams zamiast arq jako kolejka zadań

- **Status:** przyjęta
- **Data:** 2026-12-10
- **Faza:** 2

## Kontekst

API przyjmuje demo i nie może go parsować w requestcie (~20 s i ~1,7 GB na demo, `docs/benchmarks.md`),
więc zleca pracę workerowi przez kolejkę. Kolejka musi przetrwać restart, nie gubić zadań, gdy worker
padnie w trakcie, i pozwolić dołożyć drugiego konsumenta (analityka w fazie 4 czyta `demo_parsed`).
Redis już mamy w `docker compose`. Projekt służy też nauce, więc liczy się, żeby mechanizm był widoczny.

## Rozważane opcje

1. **arq** (biblioteka zadań na Redisie, asyncio): gotowe ponawianie, opóźnione i cykliczne zadania.
   Minus: ukrywa, jak działa kolejka; zadanie to wywołanie funkcji Pythona, więc worker w Go (faza 7)
   nie odczyta go bez znajomości formatu arq.
2. **Celery**: dojrzałe, dużo funkcji (routing, harmonogram, monitoring). Minus: dużo konfiguracji
   i pojęć jak na dwa typy zadań; ten sam problem z workerem w Go.
3. **Postgres jako kolejka** (`SELECT ... FOR UPDATE SKIP LOCKED`): bez nowej usługi, zadanie i status
   w jednej transakcji. Minus: odpytywanie bazy w pętli; brak gotowego modelu „wielu odbiorców
   jednego zdarzenia”, którego potrzebuje `demo_parsed`.
4. **Redis Streams bezpośrednio** (XADD / XREADGROUP / XACK / XAUTOCLAIM): trwały log wiadomości,
   consumer groups, lista oczekujących (PEL) do odzyskiwania zadań po padzie workera. Wiadomość to
   płaska mapa tekstów opisana w `contracts/messages/`, czytelna z każdego języka.
   Minus: ponawianie, limit prób i obsługę błędów piszemy sami.

## Decyzja

Wybieramy Redis Streams bez biblioteki zadań, ponieważ daje wszystko, czego potrzebują fazy 2–4
(trwałość, jeden worker na zadanie, przejmowanie porzuconych zadań, wielu odbiorców zdarzeń),
działa na Redisie, który już mamy, a format wiadomości jest kontraktem niezależnym od języka,
więc parser w Go (faza 7) czyta te same streamy. Pisanie tej warstwy samemu to też cel nauki.

## Konsekwencje

- Worker parsera (`services/parser-py/src/parser_py/worker.py`) to ~240 linii z komentarzami;
  sami pilnujemy kolejności „status → `demo_parsed` → XACK”, limitu prób (`WORKER_MAX_DELIVERIES`)
  i czasu przejęcia porzuconego zadania (`WORKER_CLAIM_IDLE_SECONDS`).
- Dostarczenie jest „co najmniej raz”: każdy krok workera musi dać się bezpiecznie powtórzyć,
  a odbiorca `demo_parsed` musi znosić duplikaty.
- Brak gotowego panelu zadań i harmonogramu; stan kolejki sprawdzamy przez `redis-cli`
  (`XLEN`, `XPENDING`, `XINFO GROUPS`).
- Stream rośnie bez końca, dopóki go nie przycinamy (`XTRIM`); przy obecnej skali to pomijalne.
- Wracamy do decyzji, gdy dojdą zadania cykliczne (np. automatyczne pobieranie z FACEIT),
  priorytety albo więcej niż kilka typów zadań; wtedy porównujemy z arq.
