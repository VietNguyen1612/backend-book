from django.contrib.auth import authenticate, login, logout
from django.core.cache import cache
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_GET, require_POST


@require_GET
@never_cache
def csrf(request):
    return JsonResponse({"token": get_token(request)})


@require_POST
@sensitive_post_parameters("password")
@never_cache
def sign_in(request):
    # Local lab only. Use a shared limiter at the trusted edge across workers.
    key = "login:" + request.META["REMOTE_ADDR"]
    cache.add(key, 0, timeout=60)
    try:
        attempts = cache.incr(key)
    except ValueError:  # expired between add and incr
        return JsonResponse({"detail": "Retry later"}, status=429)
    if attempts > 10:
        return JsonResponse({"detail": "Retry later"}, status=429)
    user = authenticate(
        request,
        username=request.POST.get("username", ""),
        password=request.POST.get("password", ""),
    )
    if user is None:
        return JsonResponse({"detail": "Invalid credentials"}, status=401)
    login(request, user)
    return JsonResponse({"token": get_token(request)})


@require_POST
def sign_out(request):
    logout(request)
    return JsonResponse({"signed_out": True})
