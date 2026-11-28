# ADR-0002: RustFS jako lokalny magazyn S3 zamiast MinIO

- **Status:** przyjęta
- **Data:** 2026-11-28
- **Faza:** 0

## Kontekst

Architektura zakładała MinIO jako magazyn plików (dema, Parquet). Przy budowie Docker Compose okazało się,
że obraz `minio/minio` nie jest już dostępny w Docker Hub, a `quay.io/minio/minio` wymaga logowania.
Potrzebujemy magazynu zgodnego z API S3, który stawia się jednym kontenerem.

## Rozważane opcje

1. **RustFS** (`rustfs/rustfs`): zgodny z S3, Apache 2.0, wersjonowane wydania (1.0.7), jeden kontener,
   endpoint `/health/ready`; minus: młodszy projekt niż MinIO.
2. **MinIO z obrazu Chainguard**: bez zmian w dokumentacji; minus: darmowo tylko tag `latest`
   (bez przypinania wersji), MinIO w trybie utrzymania.
3. **Garage**: lekki, zgodny z S3; minus: wymaga konfiguracji layoutu i kluczy przez CLI przy starcie.

## Decyzja

Wybieramy RustFS, ponieważ działa jak dawny MinIO (jeden kontener, klucze w zmiennych środowiskowych)
i ma przypinane wersje. Kod rozmawia z magazynem wyłącznie przez API S3 (boto3), więc zmienne nazywamy
`S3_*`, a nie `RUSTFS_*`.

## Konsekwencje

- Dokumentacja mówi o „S3 (RustFS)” zamiast „MinIO”.
- Wymiana magazynu (np. na AWS S3 albo Garage przy wdrożeniu w fazie 7) to zmiana obrazu i zmiennych, nie kodu.
- Retencję dem (30 dni) ustawimy przez lifecycle bucketu; trzeba sprawdzić, czy RustFS ją obsługuje, w fazie 2.
- Wracamy do decyzji, gdy RustFS okaże się niezgodny z czymś, czego używamy z API S3.
