# ADR-0004: Parquet jako kontrakt między parserem a resztą systemu

- **Status:** proponowana
- **Data:** 2026-12-01
- **Faza:** 1

## Kontekst

Parser zamienia demo na dane, z których korzystają analityka (DuckDB), API, frontend, a w fazie 7
drugi parser w Go musi dawać identyczny wynik. Potrzebujemy formatu, który czytają wszystkie te języki,
jest mały na dysku i ma opisane typy, oraz sposobu, żeby zmiana po jednej stronie nie psuła drugiej po cichu.

## Rozważane opcje

1. **Pliki Parquet + schematy JSON w `contracts/`**: kolumnowy, kompresowany, typowany; DuckDB, Polars,
   pyarrow i Go czytają go natywnie. Minus: plik binarny (nie podejrzysz go w edytorze), schemat trzeba
   pilnować osobnymi testami.
2. **Zapis prosto do Postgresa**: jedno miejsce na dane; minus: setki tysięcy wierszy ticków na mecz
   w bazie transakcyjnej, parser musiałby znać schemat bazy, trudniej porównać dwa parsery.
3. **CSV / JSON**: czytelne dla człowieka; minus: brak typów, wielokrotnie większe pliki, wolniejsze odczyty.

## Decyzja

Wybieramy Parquet z kontraktem w `contracts/parquet/*.schema.json`, ponieważ jest typowany, mały
(cały mecz to ~4,7 MB przy demie 327 MB) i czytany bez konwersji przez DuckDB w analityce.
Kontrakt egzekwuje kod: `write_parquet` przy zapisie (kolejność, typy, `null`) i `check_file` w testach,
a każdy plik ma w metadanych `schema_version`.

## Konsekwencje

- Parser i analityka są niezależne: parser nie zna metryk, analityka nie zna dema.
- Parser w Go (faza 7) przechodzi te same testy kontraktowe na swoich plikach.
- Każda zmiana kontraktu to zmiana pliku schematu + wpis w `contracts/CHANGELOG.md`; od fazy 2 także
  podbicie `schema_version`.
- Do podejrzenia pliku potrzeba narzędzia (DuckDB, Polars, notebook).
- Wracamy do decyzji, gdy pojedyncze zapytania analityki po wielu meczach zaczną trwać zbyt długo
  na samych plikach (wtedy rozważamy partycjonowanie albo bazę analityczną).
