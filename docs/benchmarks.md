# Benchmarki parsera

Punkt odniesienia dla fazy 7 (parser w Go). Każdy pomiar: to samo demo, ta sama maszyna, kilka powtórzeń.

## Jak mierzyć

W `services/parser-py`:

```bash
/usr/bin/time -l uv run parse ../../data/demos/vitality-vs-mouz-m1-mirage.dem --out ../../data/matches
```

`real` to czas całkowity, `maximum resident set size` to szczytowa pamięć (bajty, macOS).

## 2026-12-01 — parser-py, kontrakt v1 (6 plików)

- **Demo:** Vitality vs MOUZ, de_mirage, BLAST Rivals 2026 S2, 327 MB, 21 rund
- **Maszyna:** Apple M1, 8 rdzeni, 16 GB RAM, macOS; w tle działały inne kontenery Dockera
- **Wersje:** Python 3.12.15, demoparser2 0.42.2, polars 2.2.0

| Przebieg | Czas (`real`) | Szczytowa pamięć |
| --- | --- | --- |
| 1 | 21,2 s | 1,66 GB |
| 2 | 20,2 s | 1,71 GB |
| 3 | 20,1 s | 1,59 GB |

**Wynik:** ~20 s i ~1,7 GB na demo. Wyjście: 6 plików Parquet, razem ~4,7 MB.

Podział czasu na etapy (jedno uruchomienie, ten sam `DemoParser`):

| Etap | Czas | Wywołania demoparser2 |
| --- | --- | --- |
| rundy | 4,1 s | 4 × `parse_event` |
| eventy | 4,0 s | 4 × `parse_event` |
| gracze i ticki | 1,4 s | 1 × `parse_ticks` |
| granaty | 10,0 s | `parse_grenades`, 5 × `parse_event`, `parse_ticks` |

**Obserwacja:** każde `parse_event` czyta całe demo od nowa (~1 s na wywołanie), więc większość czasu to
powtórne czytanie pliku, a nie nasza logika. demoparser2 ma `parse_events([...])`, które czyta wiele
eventów w jednym przejściu. Nie optymalizujemy tego teraz (20 s na demo wystarcza na tym etapie);
wracamy do tego, jeśli czas parsowania zacznie blokować przepływ w fazie 2.
