import factory
from django.contrib.auth.models import User

from books.models import Author, Book, Review


class UserFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = User

    username = factory.Sequence(lambda n: f"reader{n}")


class AuthorFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Author

    name = factory.Sequence(lambda n: f"Writer {n}")


class BookFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Book

    title = factory.Faker("sentence", nb_words=4)
    isbn = factory.Sequence(lambda n: f"{n:013}")
    price = "12.50"
    stock = 1
    author = factory.SubFactory(AuthorFactory)
    published_date = "2025-01-01"


class ReviewFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Review

    book = factory.SubFactory(BookFactory)
    author = factory.SubFactory(UserFactory)
    rating = 4
    text = "An engaging introduction to databases."
