import json
import uuid

from fastapi.testclient import TestClient

from api.config import REPO_ROOT, get_settings
from api.storage import get_s3_client
from api.streams import PARSE_STREAM, get_redis

DEMO_BYTES = b"not a real demo, the API does not look inside"


def upload(client: TestClient, filename: str, content: bytes):
    return client.post("/matches", files={"file": (filename, content)})


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_upload_stores_demo_records_match_and_queues_job(
    client: TestClient, created_matches: list[uuid.UUID]
) -> None:
    response = upload(client, "match.dem", DEMO_BYTES)

    assert response.status_code == 202
    body = response.json()
    match_id = uuid.UUID(body["id"])
    created_matches.append(match_id)
    assert body["filename"] == "match.dem"
    assert body["size_bytes"] == len(DEMO_BYTES)
    assert body["status"] == "uploaded"
    assert body["error"] is None

    stored = get_s3_client().get_object(
        Bucket=get_settings().s3_bucket, Key=f"demos/{match_id}.dem"
    )
    assert stored["Body"].read() == DEMO_BYTES

    jobs = [f for _, f in get_redis().xrange(PARSE_STREAM) if f["match_id"] == str(match_id)]
    assert jobs == [
        {"schema_version": "1", "match_id": str(match_id), "demo_key": f"demos/{match_id}.dem"}
    ]


def test_get_match_returns_status(client: TestClient, created_matches: list[uuid.UUID]) -> None:
    match_id = upload(client, "match.dem", DEMO_BYTES).json()["id"]
    created_matches.append(uuid.UUID(match_id))

    response = client.get(f"/matches/{match_id}")

    assert response.status_code == 200
    assert response.json()["status"] == "uploaded"


def test_get_unknown_match_is_404(client: TestClient) -> None:
    response = client.get(f"/matches/{uuid.uuid4()}")
    assert response.status_code == 404


def test_get_match_with_invalid_id_is_422(client: TestClient) -> None:
    response = client.get("/matches/not-a-uuid")
    assert response.status_code == 422


def test_upload_rejects_other_extensions(client: TestClient) -> None:
    response = upload(client, "match.zip", DEMO_BYTES)
    assert response.status_code == 415


def test_upload_rejects_empty_file(client: TestClient) -> None:
    response = upload(client, "match.dem", b"")
    assert response.status_code == 400


def test_upload_rejects_file_over_limit(client: TestClient) -> None:
    small_limit = get_settings().model_copy(update={"max_upload_mb": 0})
    client.app.dependency_overrides[get_settings] = lambda: small_limit

    response = upload(client, "match.dem", DEMO_BYTES)

    assert response.status_code == 413


def test_parse_message_matches_contract(
    client: TestClient, created_matches: list[uuid.UUID]
) -> None:
    schema = json.loads((REPO_ROOT / "contracts/messages/parse.schema.json").read_text())
    match_id = upload(client, "match.dem", DEMO_BYTES).json()["id"]
    created_matches.append(uuid.UUID(match_id))

    [message] = [f for _, f in get_redis().xrange(PARSE_STREAM) if f["match_id"] == match_id]

    assert set(message) == set(schema["properties"])
    assert set(schema["required"]) <= set(message)
    assert message["schema_version"] == schema["properties"]["schema_version"]["const"]
