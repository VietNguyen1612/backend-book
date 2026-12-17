from django.db import transaction

from .models import Account, Book, Receipt, Reservation


@transaction.atomic
def transfer_funds(sender_id: int, receiver_id: int, amount_cents: int):
    if type(amount_cents) is not int or amount_cents <= 0:
        raise ValueError("Expected a positive amount in cents")
    if sender_id == receiver_id:
        raise ValueError("Choose two different accounts")

    accounts = {
        row.pk: row
        for row in Account.objects.select_for_update()
        .filter(pk__in=[sender_id, receiver_id])
        .order_by("pk")
    }
    if len(accounts) != 2:
        raise Account.DoesNotExist
    sender, receiver = accounts[sender_id], accounts[receiver_id]
    if sender.balance_cents < amount_cents:
        raise ValueError("Insufficient funds")

    sender.balance_cents -= amount_cents
    receiver.balance_cents += amount_cents
    sender.save(update_fields=["balance_cents"])
    receiver.save(update_fields=["balance_cents"])


class Conflict(Exception):
    pass


@transaction.atomic
def reserve(buyer, key, book):
    reservation, created = Reservation.objects.get_or_create(
        buyer=buyer, key=key, defaults={"book": book}
    )
    if reservation.book_id != book.pk:
        raise Conflict("Key already used for a different book")
    if created:
        current = Book.objects.select_for_update().get(pk=book.pk)
        if current.stock == 0:
            raise Conflict("Sold out")
        current.stock -= 1
        current.save(update_fields=["stock"])
    return reservation


@transaction.atomic
def issue_receipt():
    order = (
        Reservation.objects.filter(notified=False)
        .select_for_update(skip_locked=True)
        .first()
    )
    if order is None:
        return False
    Receipt.objects.get_or_create(reservation=order)
    order.notified = True
    order.save(update_fields=["notified"])
    return True
