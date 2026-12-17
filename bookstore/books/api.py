import json
import logging
import time
import uuid

from django.http import JsonResponse
from django.urls import include, path
from rest_framework import permissions, serializers, viewsets
from rest_framework.response import Response
from rest_framework.routers import SimpleRouter
from rest_framework.views import APIView

from .models import Book, Review
from .session import csrf, sign_in, sign_out
from .webhook import webhook
from .services import Conflict, reserve


def request_log(get_response):
    def handle(request):
        start = time.monotonic()
        request_id = uuid.uuid4().hex
        response = get_response(request)
        response["X-Request-ID"] = request_id
        logging.getLogger("bookstore").info(
            json.dumps(
                {
                    "request_id": request_id,
                    "status": response.status_code,
                    "route": getattr(request.resolver_match, "route", None),
                    "ms": round((time.monotonic() - start) * 1000, 2),
                }
            )
        )
        return response

    return handle


def health(request):
    return JsonResponse({"status": "ok"})


class BookSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.name", read_only=True)

    class Meta:
        model = Book
        fields = ["id", "title", "author_name", "isbn", "price", "stock"]


class Books(viewsets.ReadOnlyModelViewSet):
    queryset = Book.objects.select_related("author")
    serializer_class = BookSerializer
    permission_classes = [permissions.AllowAny]


class ReviewSerializer(serializers.ModelSerializer):
    rating = serializers.IntegerField(min_value=1, max_value=5)
    text = serializers.CharField(min_length=20, max_length=2000)

    class Meta:
        model = Review
        fields = ["id", "author", "book", "rating", "text"]
        read_only_fields = ["author"]

    def validate_book(self, value):
        if self.instance and self.instance.book_id != value.pk:
            raise serializers.ValidationError("Cannot move a review")
        return value


class IsAuthorOrReadOnly(permissions.BasePermission):
    def has_object_permission(self, request, view, obj):
        return (
            request.method in permissions.SAFE_METHODS
            or obj.author_id == request.user.pk
        )


class Reviews(viewsets.ModelViewSet):
    queryset = Review.objects.order_by("-created_at", "-pk")
    serializer_class = ReviewSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly, IsAuthorOrReadOnly]

    def perform_create(self, serializer):
        from django.db import IntegrityError, transaction

        try:
            with transaction.atomic():
                serializer.save(author=self.request.user)
        except IntegrityError:
            if Review.objects.filter(
                author=self.request.user, book=serializer.validated_data["book"]
            ).exists():
                raise serializers.ValidationError({"book": "Already reviewed"})
            raise


class ReservationInput(serializers.Serializer):
    book = serializers.PrimaryKeyRelatedField(queryset=Book.objects.all())
    key = serializers.UUIDField()


class Reservations(APIView):
    def post(self, request):
        data = ReservationInput(
            data={
                "book": request.data.get("book")
                if isinstance(request.data, dict)
                else None,
                "key": request.headers.get("Idempotency-Key"),
            }
        )
        data.is_valid(raise_exception=True)
        try:
            order = reserve(request.user, **data.validated_data)
        except Conflict as exc:
            return Response({"detail": str(exc)}, status=409)
        return Response({"id": order.pk, "book": order.book_id}, status=201)


router = SimpleRouter()
router.register("books", Books)
router.register("reviews", Reviews)
urlpatterns = [
    path("csrf/", csrf),
    path("login/", sign_in),
    path("logout/", sign_out),
    path("webhooks/orders/", webhook),
    path("health/", health),
    path("api/", include(router.urls)),
    path("api/reservations/", Reservations.as_view()),
]
