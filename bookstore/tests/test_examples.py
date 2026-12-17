"""Exercise published Python blocks against disposable services only."""

import os
import re
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import jwt
import pytest
import redis
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from sqlalchemy import URL, create_engine

ROOT = Path(__file__).resolve().parents[2]


def page(name):
    return next((ROOT / "chapters").glob(f"*/{name}.md")).read_text()


def example(name, marker):
    blocks = re.findall(r"^```python\n(.*?)^```", page(name), re.M | re.S)
    (block,) = [code for code in blocks if marker in code]
    scope = {}
    exec(compile(block, name, "exec"), scope)
    return scope


def test_published_sources():
    for path, section in [
        ("books/session.py", "authentication-and-authorization"),
        ("books/webhook.py", "beyond-rest"),
        ("tests/factories.py", "testing-practices"),
        ("tests/test_book_model.py", "testing-practices"),
    ]:
        assert (ROOT / "bookstore" / path).read_text().strip() in page(section)
    service = (ROOT / "bookstore/books/services.py").read_text()
    assert service.split("class Conflict")[0].strip() in page("relational-databases")
    assert service[
        service.index("class Conflict") : service.index(
            "@transaction.atomic\ndef issue_receipt"
        )
    ].strip() in page("restful-apis")


def test_patch():
    client = TestClient(example("restful-apis", "# app.py -- FastAPI")["app"])
    user = client.post(
        "/users", json={"name": "Ada", "email": "ada@example.org"}
    ).json()
    assert client.patch("/users/1", json={"name": None}).status_code == 422
    assert client.get("/users/1").json() == user


def test_pagination():
    client = TestClient(example("restful-apis", "after_id = 0")["app"])
    url = "/api/v1/users?limit=3"
    cursor = client.get(url).json()["pagination"]["next_cursor"]
    last = client.get(url, params={"limit": 3, "cursor": cursor}).json()
    assert [item["id"] for item in last["data"]] == [4, 5]
    assert last["pagination"] == {"has_more": False, "next_cursor": None}
    for invalid in ("!", "e30=", "W10=", ""):
        assert client.get(url, params={"cursor": invalid}).status_code == 400


def test_limit():
    scope = example("restful-apis", "# limiter.py")
    scope["LIMIT"] = 1
    with TestClient(scope["app"], client=(uuid4().hex, 1234)) as client:
        assert client.get("/").status_code == 200
        response = client.get("/")
        assert response.status_code == 429
        assert int(response.headers["Retry-After"]) > 0


def test_abac():
    scope = example("authentication-and-authorization", "# abac.py")

    def allowed(action, level, hour):
        request = scope["AccessRequest"](
            {"department": "IT", "clearance": 2},
            {"department": "IT", "classification": level},
            action,
            {"time": datetime(2025, 1, 1, hour)},
        )
        return scope["is_allowed"](request)

    assert allowed("read", 2, 20)
    assert allowed("write", 2, 9)
    assert not allowed("read", 3, 9)
    assert not allowed("write", 1, 18)
    assert not allowed("delete", 1, 12)
    assert not allowed("read", None, 9)


def test_jwt():
    verify = example("authentication-and-authorization", "# access_token.py")[
        "verify_access"
    ]
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    claims = dict(
        iss="https://auth.example.com",
        aud="https://api.example.com",
        sub="reader",
        roles=["user"],
        type="access",
        iat=int(time.time()),
        exp=int(time.time()) + 120,
    )

    def check(payload):
        return verify(jwt.encode(payload, key, algorithm="RS256"), key.public_key())

    assert check(claims)["sub"] == "reader"
    for change in ({"type": "refresh"}, {"roles": "admin"}, {"exp": 0}):
        with pytest.raises(jwt.InvalidTokenError):
            check({**claims, **change})
    del claims["exp"]
    with pytest.raises(jwt.MissingRequiredClaimError):
        check(claims)


def test_cache_lease():
    scope = example("scalability", "class StampedeProtectedCache")
    conn = redis.Redis.from_url(os.environ["REDIS_URL"], decode_responses=True)
    scope["redis_client"] = conn
    cache = scope["StampedeProtectedCache"](None)
    key = uuid4().hex
    assert cache.get_with_lock(key, lambda: 3) == 3
    assert cache.get_with_lock(key, lambda: 4) == 3
    key = uuid4().hex

    def lose_lease():
        conn.set("lock:" + key, "new-owner", ex=10)
        return 5

    cache.get_with_lock(key, lose_lease)
    assert conn.get(key) is None
    assert conn.get("lock:" + key) == "new-owner"


def test_rls():
    # A temporary table in a disposable PostgreSQL connection. The role and
    # all DDL roll back together, including on assertion failure.
    query = example("authentication-and-authorization", "# rls_example.py")[
        "query_orders"
    ]
    policy = (
        page("authentication-and-authorization")
        .split("-- Enable RLS on the orders table")[1]
        .split("```")[0]
    )
    engine = create_engine(
        URL.create("postgresql+psycopg", database=os.environ["PGDATABASE"])
    )
    role = "reader_" + uuid4().hex
    with engine.connect() as conn:
        conn.exec_driver_sql(f"CREATE ROLE {role}")
        conn.exec_driver_sql("CREATE TEMP TABLE orders(id int,user_id int,status text)")
        conn.exec_driver_sql("INSERT INTO orders VALUES (1,1,'a'), (2,2,'b')")
        conn.exec_driver_sql(policy)
        conn.exec_driver_sql(f"GRANT SELECT ON orders TO {role}")
        conn.exec_driver_sql(f"SET LOCAL ROLE {role}")
        nested = SimpleNamespace(begin=lambda: context(conn))
        for uid in (1, 2):
            rows = query(nested, SimpleNamespace(user_id=uid, role="reader"))
            assert [r["user_id"] for r in rows] == [uid]
            assert conn.exec_driver_sql("SELECT * FROM orders").all() == []
    engine.dispose()


@contextmanager
def context(conn):
    savepoint = conn.begin_nested()
    try:
        yield conn
    finally:
        savepoint.rollback()


def test_partner_key():
    scope = example("authentication-and-authorization", "# api_key_auth.py")
    client = TestClient(scope["app"])
    key, digest = scope["generate_api_key"]()
    scope["active_clients"][digest] = {"name": "partner"}
    headers = {"X-API-Key": key}
    assert client.get("/api/v1/data", headers=headers).status_code == 200
    scope["active_clients"].clear()
    assert client.get("/api/v1/data", headers=headers).status_code == 401


def test_chapter_zero(tmp_path):
    import subprocess
    import sys

    text = (ROOT / "start.md").read_text()
    starter = tmp_path / "first.py"
    starter.write_text(text.split("```python\n")[1].split("```")[0])
    env = os.environ.copy()
    env.pop("DJANGO_SETTINGS_MODULE", None)
    subprocess.run(
        [sys.executable, "-m", "pytest", "-c", os.devnull, str(starter)],
        cwd=tmp_path,
        env=env,
        check=True,
    )
