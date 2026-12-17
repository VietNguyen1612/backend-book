from django.utils.functional import cached_property
from django.conf import settings
from django.db import models
from django.utils.text import slugify


class Author(models.Model):
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    bio = models.TextField(blank=True)
    birth_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Publisher(models.Model):
    name = models.CharField(max_length=300)
    website = models.URLField(blank=True)

    def __str__(self):
        return self.name


class Book(models.Model):
    class Genre(models.TextChoices):
        FICTION = "FIC", "Fiction"
        NON_FICTION = "NF", "Non-Fiction"
        SCIENCE = "SCI", "Science"
        TECHNOLOGY = "TECH", "Technology"
        BIOGRAPHY = "BIO", "Biography"

    title = models.CharField(max_length=500)
    author = models.ForeignKey(
        Author,
        on_delete=models.CASCADE,
        related_name="books",
    )
    publisher = models.ForeignKey(
        Publisher,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="books",
    )
    isbn = models.CharField(max_length=13, unique=True)
    genre = models.CharField(
        max_length=4,
        choices=Genre.choices,
        default=Genre.FICTION,
    )
    published_date = models.DateField()
    page_count = models.PositiveIntegerField(default=0)
    stock = models.PositiveIntegerField(default=0)
    price = models.DecimalField(max_digits=8, decimal_places=2)
    is_available = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-published_date", "id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(price__gte=0), name="valid_price"
            ),
        ]
        indexes = [
            models.Index(fields=["genre", "is_available"]),
        ]

    @cached_property
    def average_rating(self):
        return self.reviews.aggregate(avg=models.Avg("rating"))["avg"]

    def __str__(self):
        return f"{self.title} by {self.author.name}"


class Review(models.Model):
    book = models.ForeignKey(
        Book,
        on_delete=models.CASCADE,
        related_name="reviews",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reviews",
    )
    rating = models.PositiveSmallIntegerField()  # 1-5
    text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("book", "author")  # one review per user per book
        ordering = ["-created_at"]

    def __str__(self):
        return f"Review of {self.book.title} by {self.author.username}"


class Account(models.Model):
    balance_cents = models.BigIntegerField()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(balance_cents__gte=0), name="positive_balance"
            )
        ]


class Reservation(models.Model):
    buyer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    key = models.UUIDField()
    book = models.ForeignKey(Book, on_delete=models.PROTECT)
    notified = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["buyer", "key"], name="one_reservation_per_key"
            )
        ]


class Receipt(models.Model):
    reservation = models.OneToOneField(Reservation, on_delete=models.PROTECT)


class Inbox(models.Model):
    event_id = models.UUIDField(primary_key=True)
    payload = models.JSONField()
