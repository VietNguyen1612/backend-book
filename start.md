# Chapter 0. Build your first backend

[Book index](README.md) · [Search](search.md) · [Project files](https://github.com/VietNguyen1612/backend-book/tree/master/bookstore)

You can write a function. Now give another program a way to call it. You'll start with one HTTP request, then follow a bookstore order through authentication, a stock update and a receipt. Each checkpoint has a failure you can reproduce locally.

## 1. Serve JSON

Use Python 3.12, Git and a Unix shell. You'll need Docker Compose v2 from step 3. Run these commands from the parent directory where you want your clone.

```bash
git clone https://github.com/VietNguyen1612/backend-book.git
cd backend-book/bookstore
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r test-requirements.txt
```

Save this **runnable starter** as `first.py` in `bookstore/`.

```python
import secrets
from django.conf import settings
import django

settings.configure(
    SECRET_KEY=secrets.token_hex(32),
    ROOT_URLCONF=__name__,
    ALLOWED_HOSTS=["127.0.0.1"],
)
django.setup()

from django.http import JsonResponse
from django.urls import path
from django.test import Client


def health(request):
    return JsonResponse({"status": "ok"})


urlpatterns = [path("health/", health)]


def test_health():
    result = Client(HTTP_HOST="127.0.0.1").get("/health/")
    assert result.status_code == 200
    assert result.json() == {"status": "ok"}


if __name__ == "__main__":
    from django.core.management import execute_from_command_line
    execute_from_command_line(["first.py", "runserver", "--noreload"])
```

Run `python first.py`. In another terminal, run `curl -i http://127.0.0.1:8000/health/`. Find the 200 status, the JSON content type and the body. Change the URL to `/missing/` and expect 404. Stop the server with Ctrl+C.

```text
curl → HTTP request → URL match → health(request)
curl ← HTTP 200     ← JSON      ← {"status": "ok"}
```

Read [HTTP basics](chapters/01-cs-fundamentals/networking.md) when you want to see how the bytes travel.

## 2. Make a test fail

Run `python -m pytest -c /dev/null first.py` in the project directory. This independent starter configures Django itself. Change the expected status in the test to 201 and read the failure. Restore 200 and rerun. Create a local branch with `git switch -c my-bookstore` and save your work with `git add first.py` and `git commit -m "Serve a health response"`.

Now compare your function with `books/api.py`. Django REST Framework (DRF) adds serialization, permissions and pagination. Trace `GET /api/books/` from the router to the Books class. [Django request lifecycle](chapters/11-django-web-frameworks/django-specifics.md) explains what happens around it.

## 3. Run the project with PostgreSQL

From here on use the completed reference code in the clone. Run commands in `bookstore/`. Keep the generated local passwords in the ignored .env file across restarts. These commands create it only once.

```bash
python - <<'PY'
import os
import secrets
os.umask(0o077)
with open(".env", "x") as output:
    for key in ("SECRET_KEY", "PGPASSWORD", "APP_PASSWORD"):
        print(key, secrets.token_hex(32), sep="=", file=output)
PY
docker compose run --build --rm web python manage.py migrate
docker compose up -d web
curl -i http://127.0.0.1:8000/api/books/
```

Expect `count` zero and empty `results` on a fresh database. A migration turns the model definitions in `books/models.py` into tables. The local application role owns these tables. Use a separate migration role and restricted runtime grants when deploying outside this lab.

## 4. Add persistent data

```bash
docker compose exec web python manage.py shell -c '
from books.models import Author, Book
author, _ = Author.objects.get_or_create(name="Ada")
Book.objects.get_or_create(isbn="9780132350884", defaults=dict(
    title="Backend Lab", author=author, price="12.50",
    published_date="2025-01-01", stock=2))
'
docker compose restart web
```

Request the catalog again once the server is ready. The book should survive the restart. Try changing the title in the command and repeating it. Explain why get_or_create uses the existing record. Read [constraints and transactions](chapters/04-databases-and-data/relational-databases.md).

## 5. Validate a review

In `books/api.py`, find the allowed rating range. Follow `test_reviews` in `tests/test_api.py`. An anonymous POST gets 403. A signed-in reader submitting 6 gets 400. A valid review gets 201. Add a case for a one-character review and assert that no row was inserted.

```bash
docker compose run --rm --build tests python -m pytest tests/test_api.py -k reviews
```

Use `--build` after changing files. The tests service uses disposable test data and a privileged **local lab** database user to create the test database and temporary roles. Never point it at a shared or production database.

## 6. Authenticate and authorize

Create a normal reader with a password prompt. Run the client from the activated virtual environment. Use a local practice password.

```bash
docker compose exec web python manage.py shell -c '
from django.contrib.auth.models import User
from getpass import getpass
User.objects.create_user("reader", password=getpass("Local password: "))
'
python try_store.py
```

Enter `reader`, your password and a listed book ID. The client obtains a CSRF token, submits the form, updates its token after login, makes two requests and logs out. Inspect `books/session.py`. Remove the CSRF header in a local copy of the client and verify that login fails. Restore it. See [sessions and authorization](chapters/05-api-design/authentication-and-authorization.md).

**Expiry and recovery drill.** Sessions last one hour. On the lab database an administrator can reset a forgotten password with `docker compose exec web python manage.py changepassword reader`. Sign in with the new password and verify that the old one fails. A public recovery flow also needs generic responses, throttling and short-lived, single-use links sent to a verified address.

## 7. Test the entire application

```bash
docker compose run --build --rm tests
```

Run this before and after each change. It covers database constraints, owner permissions, session handling, webhook delivery, simultaneous requests and selected examples from the reference chapters. Find the assertion that stops Bob editing Alice's review. Temporarily remove the owner permission, watch the test fail and restore it. See [API tests](chapters/09-testing-strategy/testing-pyramid.md).

## 8. Sell the final copy once

Compare the two reservation responses printed by `try_store.py`. Expect the same reservation ID and two distinct request IDs. Check that stock decreased by one. A second run uses a new key. Once stock reaches zero, fresh keys get 409.

```text
Buyer A → reserve → lock book → stock 1 to 0 → commit
Buyer B → reserve → wait      → stock 0      → rollback
Retry A → find prior reservation             → same reservation ID
```

Read `books/services.py` and run `docker compose run --rm tests python -m pytest tests/test_services.py`. The barrier starts two database clients together. Explain why the unique key and row lock solve different problems. See [idempotency](chapters/05-api-design/restful-apis.md#idempotency).

## 9. Process a receipt twice

Run this after one successful reservation.

```bash
docker compose exec web python manage.py shell -c '
from books.services import issue_receipt
from books.models import Receipt
while issue_receipt():
    print("Issued one receipt")
print(Receipt.objects.count())
'
```

Repeat it. Expect the same count. Pending work lives in the reservation table, so stopping the worker before a commit leaves it available to retry. The lab creates a local record. Sending an email introduces a separate failure boundary. Read [background work](chapters/11-django-web-frameworks/framework-agnostic-patterns.md) and design a retry strategy for that case.

## 10. Deploy locally and recover

Inspect the [container build](chapters/07-infrastructure-devops/containerization.md) in `Dockerfile`. Rebuild with `docker compose up -d --build web`. The service listens on localhost. Do not expose this training setup publicly. Before a public deployment configure TLS, HTTPS=1, trusted hosts, shared throttling, a managed secret store and separate runtime grants. Run `python manage.py check --deploy` with deployment settings and resolve its findings.

Restore a backup into a **new** database. Pick another unused name if `rehearsal` exists.

```bash
docker compose exec -T db pg_dump -U postgres -Fc bookstore > rehearsal.dump
docker compose exec db createdb -U postgres rehearsal &&
  docker compose exec -T db pg_restore -U postgres -d rehearsal < rehearsal.dump
docker compose exec db psql -U postgres -d rehearsal -c 'SELECT count(*) FROM books_book'
```

Compare with the catalog count. Protect backups like production data. For a schema exercise, add a nullable field, deploy a reader that tolerates missing data, backfill, then enforce the constraint after old writers are retired. Verify the previous reader still works before switching traffic.

## 11. Diagnose a failed request

Run `docker compose logs -f web` and repeat a sold-out purchase. Match the printed request ID with the JSON log's route, duration and 409 status. Which event would be more urgent, a sold-out item or a database timeout? Design separate counters for expected conflicts and unexpected failures. Never put request IDs in metric labels. Follow [observability](chapters/07-infrastructure-devops/observability.md) to graph error ratio and latency.

## 12. Measure before scaling

Add ten books and measure queries for the catalog. In a test, use `django_assert_num_queries(2)` around an anonymous paginated GET. Expect one count and one joined query. Remove `select_related("author")` and measure again. Restore it before experimenting with [caching](chapters/06-system-design/caching-and-cdn.md). Decide how stale a title may be and why inventory still needs a database check.

Stop the local services with `docker compose --profile test down`. This preserves the catalog volume. Keep the matching .env file.

**Finish line.** Demonstrate a working purchase, a retry, a forbidden edit, a concurrency test, a matching log entry and a restored database. Then choose a [reference chapter](README.md) or try the [optional interview exercises](chapters/01-cs-fundamentals/practical-implementation-interviews.md).

## Tested stack and example labels

The lab uses Python 3.12, Django 5.2, DRF 3.18, psycopg 3, PostgreSQL 16 and Redis 7. The test image also includes FastAPI, Pydantic 2, PyJWT and SQLAlchemy. Check `requirements.txt` and `test-requirements.txt` for exact direct dependencies.

**Runnable** examples include their startup instructions. **Project excerpts** use the surrounding files in the repository. **Pseudocode** describes a decision or protocol. Treat unmarked reference snippets as excerpts that require the surrounding setup. Alternative frameworks, Celery workers and cloud examples are independent of the bookstore test environment.
