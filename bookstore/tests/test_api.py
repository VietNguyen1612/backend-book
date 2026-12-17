import hashlib
import hmac
import json
import time
import uuid

import pytest
from django.test import Client
from rest_framework.test import APIClient

from books.models import Inbox, Review
from tests.factories import BookFactory, UserFactory

pytestmark = pytest.mark.django_db


def test_catalog():
    book = BookFactory(title="Databases")
    client = APIClient()
    result = client.get("/api/books/")
    assert result.status_code == 200
    assert result.json()["results"][0]["title"] == book.title
    assert result["X-Request-ID"]
    assert client.post("/api/books/", {}, format="json").status_code == 405


def test_reviews():
    client = APIClient()
    alice, bob = UserFactory(), UserFactory()
    payload = {
        "author": bob.pk,
        "book": BookFactory().pk,
        "text": "A useful guide to concurrency.",
        "rating": 5,
    }
    url = "/api/reviews/"
    assert client.post(url, payload).status_code == 403
    client.force_authenticate(alice)
    assert client.post(url, {**payload, "rating": 6}).status_code == 400
    assert client.post(url, payload).status_code == 201
    assert client.post(url, payload).status_code == 400
    review = Review.objects.get()
    assert review.author == alice
    detail = f"{url}{review.pk}/"
    assert client.patch(detail, {"rating": 3}).status_code == 200
    client.force_authenticate(bob)
    assert client.patch(detail, {"rating": 1}).status_code == 403
    assert client.delete(detail).status_code == 403
    review.refresh_from_db()
    assert review.rating == 3


def test_session():
    client = Client(enforce_csrf_checks=True)
    user = UserFactory()
    password = uuid.uuid4().hex
    user.set_password(password)
    user.save()
    credentials = {"username": user.username, "password": password}
    assert client.post("/login/", credentials).status_code == 403
    token = client.get("/csrf/").json()["token"]
    result = client.post("/login/", credentials, HTTP_X_CSRFTOKEN=token)
    assert result.status_code == 200
    original = client.cookies["sessionid"].value
    assert (
        client.post("/logout/", HTTP_X_CSRFTOKEN=result.json()["token"]).status_code
        == 200
    )
    client.cookies["sessionid"] = original
    assert client.post("/api/reservations/", {}).status_code == 403
    assert "_auth_user_id" not in client.session


def test_webhook(client, monkeypatch):
    secret = uuid.uuid4().hex
    monkeypatch.setenv("WEBHOOK_SECRET", secret)
    data = {
        "id": str(uuid.uuid4()),
        "type": "order.paid",
        "order_id": str(uuid.uuid4()),
    }

    def send(age=0, invalid=False):
        body = json.dumps(data).encode()
        timestamp = str(int(time.time()) - age)
        digest = hmac.new(
            secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256
        )
        header = "" if invalid else f"t={timestamp},v1={digest.hexdigest()}"
        return client.post(
            "/webhooks/orders/",
            body,
            content_type="application/json",
            HTTP_X_WEBHOOK_SIGNATURE=header,
        ).status_code

    assert send(invalid=True) == send(301) == 401
    assert send() == send() == 202
    data["order_id"] = str(uuid.uuid4())
    assert send() == 409
    assert Inbox.objects.count() == 1


def test_replay_and_scope():
    client = APIClient()
    book, other = BookFactory(stock=2), BookFactory()
    key = str(uuid.uuid4())

    def post(item):
        return client.post(
            "/api/reservations/",
            {"book": item.pk},
            format="json",
            HTTP_IDEMPOTENCY_KEY=key,
        )

    assert post(book).status_code == 403
    client.force_authenticate(UserFactory())
    first = post(book)
    assert first.status_code == 201
    assert first.json() == post(book).json()
    assert post(other).status_code == 409
    client.force_authenticate(UserFactory())
    assert post(book).json()["id"] != first.json()["id"]
    book.refresh_from_db()
    assert book.stock == 0


def test_catalog_query_budget(django_assert_num_queries):
    BookFactory.create_batch(10)
    with django_assert_num_queries(2):
        result = APIClient().get("/api/books/")
    assert len(result.json()["results"]) == 10


def test_invalid_credentials_and_throttle():
    client = Client(enforce_csrf_checks=True, REMOTE_ADDR="192.0.2.10")
    token = client.get("/csrf/").json()["token"]
    for _ in range(10):
        result = client.post(
            "/login/",
            {"username": "missing", "password": "wrong"},
            HTTP_X_CSRFTOKEN=token,
        )
        assert result.status_code == 401
    assert client.post("/login/", {}, HTTP_X_CSRFTOKEN=token).status_code == 429
