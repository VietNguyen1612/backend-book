import pytest
from django.db import IntegrityError, transaction

from tests.factories import BookFactory, ReviewFactory

pytestmark = pytest.mark.django_db


def test_title_and_author():
    book = BookFactory(title="Databases")
    assert str(book) == f"Databases by {book.author.name}"


def test_average():
    book = BookFactory()
    assert book.average_rating is None
    ReviewFactory(book=book, rating=5)
    ReviewFactory(book=book, rating=3)
    book.refresh_from_db()
    assert book.average_rating is None
    del book.average_rating
    assert book.average_rating == 4


def test_constraints():
    book = BookFactory()
    with pytest.raises(IntegrityError), transaction.atomic():
        BookFactory(isbn=book.isbn)
    with pytest.raises(IntegrityError), transaction.atomic():
        BookFactory(price="-1.00")
