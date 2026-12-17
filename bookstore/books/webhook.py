import hashlib
import hmac
import json
import os
import re
import time
from uuid import UUID

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .models import Inbox


@csrf_exempt  # Machine endpoint. Only the signed request authenticates the sender.
@require_POST
def webhook(request):
    secret = os.getenv("WEBHOOK_SECRET")
    if not secret:
        return JsonResponse({"detail": "Webhook disabled"}, status=503)
    header = request.headers.get("X-Webhook-Signature", "")
    match = re.fullmatch(r"t=([0-9]{10}),v1=([0-9a-f]{64})", header)
    if not match:
        return JsonResponse({"detail": "Invalid signature"}, status=401)
    timestamp, supplied = match.groups()
    signed = timestamp.encode() + b"." + request.body
    expected = hmac.new(secret.encode(), signed, hashlib.sha256).hexdigest()
    if (
        not hmac.compare_digest(expected, supplied)
        or abs(time.time() - int(timestamp)) > 300
    ):
        return JsonResponse({"detail": "Invalid signature"}, status=401)
    try:
        data = json.loads(request.body)
        if not isinstance(data, dict) or data.get("type") != "order.paid":
            raise ValueError
        event_id = UUID(str(data["id"]))
        order_id = UUID(str(data["order_id"]))
    except (KeyError, ValueError, RecursionError):
        return JsonResponse({"detail": "Invalid event"}, status=400)
    payload = {"type": "order.paid", "order_id": str(order_id)}
    event, _ = Inbox.objects.get_or_create(pk=event_id, defaults={"payload": payload})
    if event.payload != payload:
        return JsonResponse({"detail": "Conflicting event"}, status=409)
    return JsonResponse({"accepted": True}, status=202)
