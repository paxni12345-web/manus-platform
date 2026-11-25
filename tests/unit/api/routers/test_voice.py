"""Unit tests for apps/api/routers/voice.py (IDOR and consent enforcement)."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.voice import router


def test_voice_router_idor_and_recording_consent() -> None:
    """Reject recording without granted consent and block cross-user IDOR."""
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)

    current_user = {"user": AuthenticatedUser(id="user_a", email="a@test", name="A")}
    app.dependency_overrides[get_current_user] = lambda: current_user["user"]
    client = TestClient(app)

    # Creating session with record_audio=True and denied consent must be refused
    r_denied = client.post(
        "/v1/voice/sessions",
        json={
            "task_id": "task_1",
            "consent": "denied",
            "record_audio": True,
        },
    )
    assert r_denied.status_code == 403

    # Creating non-recorded session with denied consent succeeds
    r_ok = client.post(
        "/v1/voice/sessions",
        json={
            "task_id": "task_1",
            "consent": "denied",
            "record_audio": False,
        },
    )
    assert r_ok.status_code == 200
    session_id = r_ok.json()["session_id"]
    assert r_ok.json()["webrtc_token"].startswith("rtc.")
    assert r_ok.json()["recording_active"] is False

    # Trying to start recording without consent fails
    r_rec_fail = client.post(
        f"/v1/voice/sessions/{session_id}/recording",
        json={"consent": "denied"},
    )
    assert r_rec_fail.status_code == 403

    # Granting consent starts recording
    r_rec_ok = client.post(
        f"/v1/voice/sessions/{session_id}/recording",
        json={"consent": "granted"},
    )
    assert r_rec_ok.status_code == 200
    assert r_rec_ok.json()["recording_active"] is True

    # Append transcript as owner
    r_add = client.post(
        f"/v1/voice/sessions/{session_id}/transcripts",
        json={"speaker": "user", "text": "สวัสดีครับ"},
    )
    assert r_add.status_code == 200

    # IDOR: user_b cannot read or delete user_a's transcripts or start recording
    current_user["user"] = AuthenticatedUser(id="user_b", email="b@test", name="B")
    assert client.get(f"/v1/voice/sessions/{session_id}/transcripts").status_code == 403
    assert (
        client.delete(f"/v1/voice/sessions/{session_id}/transcripts").status_code == 403
    )
    assert (
        client.post(
            f"/v1/voice/sessions/{session_id}/recording",
            json={"consent": "granted"},
        ).status_code
        == 403
    )

    # Owner can read and delete transcripts
    current_user["user"] = AuthenticatedUser(id="user_a", email="a@test", name="A")
    r_list = client.get(f"/v1/voice/sessions/{session_id}/transcripts")
    assert r_list.status_code == 200
    assert len(r_list.json()["transcripts"]) == 1

    r_del = client.delete(f"/v1/voice/sessions/{session_id}/transcripts")
    assert r_del.status_code == 200
    assert r_del.json()["deleted"] == 1
    assert (
        client.get(f"/v1/voice/sessions/{session_id}/transcripts").json()["transcripts"]
        == []
    )
