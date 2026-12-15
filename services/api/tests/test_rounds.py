import io
import uuid

import pyarrow as pa
import pyarrow.parquet as pq
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from api.config import get_settings
from api.db import get_engine
from api.models import Match, MatchStatus
from api.parquet import parquet_key
from api.storage import get_s3_client


def _put_parquet(match_id: uuid.UUID, table: str, rows: dict[str, list]) -> None:
    buf = io.BytesIO()
    pq.write_table(pa.table(rows), buf)
    buf.seek(0)
    get_s3_client().put_object(
        Bucket=get_settings().s3_bucket,
        Key=parquet_key(match_id, table),
        Body=buf.getvalue(),
    )


def _create_done_match(created_matches: list[uuid.UUID]) -> uuid.UUID:
    match_id = uuid.uuid4()
    created_matches.append(match_id)
    with Session(get_engine()) as session:
        session.add(
            Match(
                id=match_id,
                filename="mirage.dem",
                size_bytes=1234,
                demo_key=f"demos/{match_id}.dem",
                status=MatchStatus.DONE,
            )
        )
        session.commit()

    _put_parquet(
        match_id,
        "rounds",
        {
            "round": pa.array([1, 2], type=pa.int32()),
            "start_tick": pa.array([100, 1000], type=pa.int32()),
            "freeze_end_tick": pa.array([200, 1100], type=pa.int32()),
            "end_tick": pa.array([900, 1900], type=pa.int32()),
            "official_end_tick": pa.array([950, None], type=pa.int32()),
            "winner": ["CT", "T"],
            "reason": ["ct_killed", "bomb_exploded"],
        },
    )
    _put_parquet(
        match_id,
        "players",
        {
            "steamid": ["76561198000000001"],
            "name": ["apEX"],
            "team_name": ["Vitality"],
            "first_side": ["T"],
        },
    )
    _put_parquet(
        match_id,
        "grenades",
        {
            "grenade_id": pa.array([1, 2], type=pa.int32()),
            "round": pa.array([1, 2], type=pa.int32()),
            "grenade_type": ["smoke", "flash"],
            "thrower_steamid": ["76561198000000001", "76561198000000001"],
            "thrower_name": ["apEX", "apEX"],
            "throw_tick": pa.array([300, 1200], type=pa.int32()),
            "throw_x": pa.array([100.0, 200.0], type=pa.float32()),
            "throw_y": pa.array([200.0, 300.0], type=pa.float32()),
            "throw_z": pa.array([10.0, 10.0], type=pa.float32()),
            "detonate_tick": pa.array([400, 1250], type=pa.int32()),
            "detonate_x": pa.array([-400.0, 250.0], type=pa.float32()),
            "detonate_y": pa.array([-700.0, 350.0], type=pa.float32()),
            "detonate_z": pa.array([20.0, 20.0], type=pa.float32()),
        },
    )
    _put_parquet(
        match_id,
        "events",
        {
            "tick": pa.array([500], type=pa.int32()),
            "round": pa.array([1], type=pa.int32()),
            "event_type": ["kill"],
            "actor_steamid": ["76561198000000001"],
            "actor_name": ["apEX"],
            "actor_x": pa.array([150.0], type=pa.float32()),
            "actor_y": pa.array([250.0], type=pa.float32()),
            "actor_z": pa.array([10.0], type=pa.float32()),
            "victim_steamid": ["76561198000000002"],
            "victim_name": ["siuhy"],
            "victim_x": pa.array([-300.0], type=pa.float32()),
            "victim_y": pa.array([-600.0], type=pa.float32()),
            "victim_z": pa.array([10.0], type=pa.float32()),
            "weapon": ["ak47"],
            "headshot": [True],
            "through_smoke": [False],
            "attacker_blind": [False],
            "assisted_flash": [False],
            "bomb_site_id": pa.array([None], type=pa.int32()),
        },
    )
    _put_parquet(
        match_id,
        "ticks",
        {
            "tick": pa.array([496, 1200], type=pa.int32()),
            "round": pa.array([1, 2], type=pa.int32()),
            "steamid": ["76561198000000001", "76561198000000001"],
            "x": pa.array([150.0, 200.0], type=pa.float32()),
            "y": pa.array([250.0, 300.0], type=pa.float32()),
            "z": pa.array([10.0, 10.0], type=pa.float32()),
            "yaw": pa.array([90.0, 45.0], type=pa.float32()),
            "side": ["T", "T"],
            "is_alive": [True, True],
            "health": pa.array([100, 100], type=pa.int32()),
        },
    )
    return match_id


def test_list_matches_includes_created(
    client: TestClient, created_matches: list[uuid.UUID]
) -> None:
    match_id = _create_done_match(created_matches)
    response = client.get("/matches")
    assert response.status_code == 200
    ids = [m["id"] for m in response.json()]
    assert str(match_id) in ids


def test_list_rounds_and_get_round_detail(
    client: TestClient, created_matches: list[uuid.UUID]
) -> None:
    match_id = _create_done_match(created_matches)

    rounds_resp = client.get(f"/matches/{match_id}/rounds")
    assert rounds_resp.status_code == 200
    rounds = rounds_resp.json()
    assert [r["round"] for r in rounds] == [1, 2]

    detail_resp = client.get(f"/matches/{match_id}/rounds/1")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert detail["round"] == 1
    assert len(detail["players"]) == 1
    assert [g["grenade_id"] for g in detail["grenades"]] == [1]
    assert [e["event_type"] for e in detail["events"]] == ["kill"]
    assert [t["tick"] for t in detail["ticks"]] == [496]


def test_rounds_409_when_match_not_done(
    client: TestClient, created_matches: list[uuid.UUID]
) -> None:
    upload_resp = client.post("/matches", files={"file": ("m.dem", b"demo bytes")})
    match_id = uuid.UUID(upload_resp.json()["id"])
    created_matches.append(match_id)

    assert client.get(f"/matches/{match_id}/rounds").status_code == 409
    assert client.get(f"/matches/{match_id}/rounds/1").status_code == 409


def test_round_detail_404_for_missing_round(
    client: TestClient, created_matches: list[uuid.UUID]
) -> None:
    match_id = _create_done_match(created_matches)
    assert client.get(f"/matches/{match_id}/rounds/99").status_code == 404
