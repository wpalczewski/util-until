# services/api — FastAPI

Przyjmuje uploady, zleca parsowanie i udostępnia wyniki frontendowi.

## Zasady

- Endpointy cienkie: walidacja, zapis do S3 (RustFS), XADD do streamu `parse`, odpowiedź. Żadnego parsowania w requestcie.
- Statusy meczu: `uploaded → parsing → done | failed` (plus komunikat błędu).
- Walidacja uploadu: rozszerzenie (`.dem`, `.dem.gz`, `.dem.zst`), limit rozmiaru, mapa `de_mirage` (sprawdzana po parsowaniu).
- Modele Pydantic oddzielone od modeli SQLAlchemy (`schemas/` vs `models/`).
- Każda zmiana bazy = migracja Alembic. Nie zmieniaj tabel ręcznie.
- Odpowiedzi API mają stabilny kształt; frontend korzysta z wygenerowanego schematu OpenAPI.

## Testy

- Testy integracyjne na prawdziwym Postgresie, Redisie i RustFS z `docker compose` (bez mocków baz).
- Każdy endpoint: przypadek poprawny i co najmniej jeden błędny.
