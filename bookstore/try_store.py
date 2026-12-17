"""Local HTTP smoke test. Run after migrating and starting the lab."""

import getpass
import uuid

import httpx

with httpx.Client(base_url="http://127.0.0.1:8000") as client:
    token = client.get("/csrf/").raise_for_status().json()["token"]
    login = client.post(
        "/login/",
        headers={"X-CSRFToken": token},
        data={"username": input("Username: "), "password": getpass.getpass()},
    )
    client.headers["X-CSRFToken"] = login.raise_for_status().json()["token"]
    try:
        catalog = client.get("/api/books/").raise_for_status().json()["results"]
        print([(row["id"], row["title"], row["stock"]) for row in catalog])
        book = int(input("Book ID to reserve: "))
        key = str(uuid.uuid4())
        for attempt in range(2):
            response = client.post(
                "/api/reservations/",
                json={"book": book},
                headers={"Idempotency-Key": key},
            )
            print(
                response.status_code, response.json(), response.headers["X-Request-ID"]
            )
    finally:
        client.post("/logout/").raise_for_status()
