from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from django.db import connections

from books.models import Account, Receipt, Reservation
from books.services import Conflict, issue_receipt, reserve, transfer_funds
from tests.factories import BookFactory, UserFactory

pytestmark = pytest.mark.django_db(transaction=True)


def race(*operations):
    barrier = Barrier(len(operations), timeout=10)

    def run(operation):
        try:
            barrier.wait()
            return operation()
        except (Conflict, ValueError):
            return "rejected"
        finally:
            connections.close_all()

    with ThreadPoolExecutor(len(operations)) as pool:
        return list(pool.map(run, operations))


def test_transfer():
    a, b = [Account.objects.create(balance_cents=n).pk for n in (100, 0)]
    for dest, amount in [(a, 10), (b, 0), (b, -1), (b, 101)]:
        with pytest.raises(ValueError):
            transfer_funds(a, dest, amount)
    with pytest.raises(Account.DoesNotExist):
        transfer_funds(a, -1, 10)

    def withdraw():
        transfer_funds(a, b, 80)

    assert race(withdraw, withdraw).count("rejected") == 1
    assert list(
        Account.objects.order_by("id").values_list("balance_cents", flat=True)
    ) == [20, 80]


@pytest.mark.parametrize("retry", [True, False])
def test_last_copy(retry):
    book, buyer, key = BookFactory(), UserFactory(), uuid4()
    other_key = key if retry else uuid4()
    results = race(
        lambda: reserve(buyer, key, book).pk, lambda: reserve(buyer, other_key, book).pk
    )
    assert results.count("rejected") == (0 if retry else 1)
    assert Reservation.objects.count() == 1
    book.refresh_from_db()
    assert book.stock == 0
    assert issue_receipt() and not issue_receipt()
    assert Receipt.objects.count() == 1
