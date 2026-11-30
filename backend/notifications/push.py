"""Sending push notifications through the Expo push service (https://exp.host/--/api/v2/push/send).

The Expo push service delivers to Android (FCM) and iOS for apps built with EAS. EXPO_ACCESS_TOKEN is only
needed when "enhanced push security" is enabled for the Expo project.
"""
import json
import logging
import urllib.error
import urllib.request

from django.conf import settings
from django.utils import timezone

from .models import PushDevice, PushMessage

logger = logging.getLogger(__name__)
EXPO_PUSH_URL = "https://exp.host/--/api/v2/push/send"
BATCH = 100  # Expo accepts up to 100 messages per request


def _post(messages: list[dict]) -> list[dict]:
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if settings.EXPO_ACCESS_TOKEN:
        headers["Authorization"] = f"Bearer {settings.EXPO_ACCESS_TOKEN}"
    req = urllib.request.Request(EXPO_PUSH_URL, data=json.dumps(messages).encode(), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310 - fixed https host
        return json.loads(resp.read().decode()).get("data", [])


def send(devices, *, kind: str, title: str, body: str, data: dict | None = None) -> dict:
    """Send one notification to each device. Unregistered tokens are deactivated. Returns counts."""
    devices = list(devices)
    counts = {"sent": 0, "errors": 0, "deactivated": 0}
    for start in range(0, len(devices), BATCH):
        chunk = devices[start:start + BATCH]
        messages = [{"to": d.token, "title": title, "body": body, "data": data or {}, "sound": "default",
                     "channelId": "reminders"} for d in chunk]
        try:
            tickets = _post(messages)
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            logger.warning("Expo push failed: %s", exc)
            for d in chunk:
                PushMessage.objects.create(device=d, kind=kind, title=title, body=body, ticket_status="failed",
                                           error=str(exc)[:200])
            counts["errors"] += len(chunk)
            continue
        for d, ticket in zip(chunk, tickets):
            status = ticket.get("status", "")
            error = (ticket.get("details") or {}).get("error", "") or ticket.get("message", "")
            PushMessage.objects.create(device=d, kind=kind, title=title, body=body, ticket_status=status,
                                       error=str(error)[:200])
            if status == "ok":
                counts["sent"] += 1
            else:
                counts["errors"] += 1
                if "DeviceNotRegistered" in str(error):
                    d.active = False
                    d.save(update_fields=["active"])
                    counts["deactivated"] += 1
    return counts


def reminder_devices():
    """Devices whose owner wants reminders and has not studied today."""
    today = timezone.localdate()
    return (PushDevice.objects.filter(active=True, reminders=True, user__is_active=True)
            .exclude(user__streak__last_active_date=today).select_related("user"))
