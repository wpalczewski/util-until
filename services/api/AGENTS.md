# services/api — FastAPI

Przyjmuje uploady, zleca parsowanie i udostępnia wyniki frontendowi.

## Zasady

- Endpointy cienkie: walidacja, zapis do S3 (RustFS), XADD do streamu `parse`, odpowiedź. Żadnego parsowania w requestcie.
- Statusy meczu: `uploaded → parsing → done | failed` (plus komunikat błędu).
- Walidacja uploadu: rozszerzenie `.dem`, niepusty plik, limit rozmiaru (`MAX_UPLOAD_MB`). Mapę `de_mirage` sprawdza worker parsera.
  Spakowane dema (`.dem.gz`, `.dem.zst`) są w „Potem” w roadmapie.
- Modele Pydantic oddzielone od modeli SQLAlchemy (`schemas.py` vs `models.py`; katalogi, gdy plik urośnie).
- Kolejność w uploadzie: plik do S3 → wiersz w Postgresie → XADD. Worker może wziąć zadanie zaraz po XADD.
- Każda zmiana bazy = migracja Alembic. Nie zmieniaj tabel ręcznie.
- Odpowiedzi API mają stabilny kształt; frontend korzysta z wygenerowanego schematu OpenAPI.

## Testy

- Testy integracyjne na prawdziwym Postgresie, Redisie i RustFS z `docker compose` (bez mocków baz).
- Każdy endpoint: przypadek poprawny i co najmniej jeden błędny.
