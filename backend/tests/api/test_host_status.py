"""GET /moderation/host is staff-only and does not leak through public health."""

from __future__ import annotations

from typing import Generator

import pytest
from fastapi.testclient import TestClient

from app.core.database import SessionLocal
from app.main import app
from app.models.app_user import AppUser
from app.repositories.user_repository import UserRepository
from app.services.passwords import hash_password


@pytest.fixture()
def api_client() -> Generator[TestClient, None, None]:
    with TestClient(app) as client:
        yield client


def _login(api_client: TestClient, email: str, password: str) -> dict[str, str]:
    tokens = api_client.post("/auth/login", json={"email": email, "password": password}).json()
    return {"Authorization": f"Bearer {tokens['access_token']}"}


@pytest.fixture()
def moderator_headers(api_client: TestClient) -> dict[str, str]:
    email: str = "ops-host-test@example.com"
    password: str = "correct horse battery staple"
    with SessionLocal() as db:
        repo: UserRepository = UserRepository(db)
        existing: AppUser | None = repo.get_by_email(email)
        if existing is None:
            repo.create_staff_user(
                email=email,
                password_hash=hash_password(password),
                can_moderate=True,
                can_run_pipeline=False,
            )
        else:
            repo.grant_staff_privileges(existing, can_moderate=True, can_run_pipeline=False)
    return _login(api_client, email, password)


@pytest.fixture()
def reader_headers(api_client: TestClient) -> dict[str, str]:
    email: str = "reader-host-test@example.com"
    password: str = "correct horse battery staple"
    with SessionLocal() as db:
        repo: UserRepository = UserRepository(db)
        existing: AppUser | None = repo.get_by_email(email)
        if existing is None:
            repo.create_staff_user(
                email=email,
                password_hash=hash_password(password),
                can_moderate=False,
                can_run_pipeline=False,
            )
        else:
            repo.grant_staff_privileges(existing, can_moderate=False, can_run_pipeline=False)
    return _login(api_client, email, password)


def test_host_status_requires_auth(api_client: TestClient) -> None:
    response = api_client.get("/moderation/host")
    assert response.status_code == 401


def test_host_status_rejects_account_without_moderation(
    api_client: TestClient,
    reader_headers: dict[str, str],
) -> None:
    response = api_client.get("/moderation/host", headers=reader_headers)
    assert response.status_code == 403


def test_host_status_returns_snapshot_for_moderator(
    api_client: TestClient,
    moderator_headers: dict[str, str],
) -> None:
    response = api_client.get("/moderation/host", headers=moderator_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["disk"]["total_bytes"] > 0
    assert "low_space" in body["disk"]
    assert body["memory"]["total_bytes"] > 0
    assert "low_memory" in body["memory"]
    assert isinstance(body["uptime_seconds"], int)
