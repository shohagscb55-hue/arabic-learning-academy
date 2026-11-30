"""Operational checks: the readiness endpoint for uptime monitors and `manage.py ops_check` for cron alerts."""
import os
import shutil
import time
from datetime import datetime, timedelta
from pathlib import Path

from django.conf import settings
from django.core.cache import cache
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.http import JsonResponse
from django.utils import timezone


def _check_db():
    with connection.cursor() as cur:
        cur.execute("SELECT 1")
    executor = MigrationExecutor(connection)
    pending = executor.migration_plan(executor.loader.graph.leaf_nodes())
    return (not pending), f"{len(pending)} unapplied migration(s)" if pending else "ok"


def _check_cache():
    key = f"ops:ping:{time.time()}"
    cache.set(key, "1", 10)
    ok = cache.get(key) == "1"
    cache.delete(key)
    return ok, "ok" if ok else "cache not answering"


def _check_disk(min_free_gb: float = 1.0):
    path = Path(settings.MEDIA_ROOT)
    path.mkdir(parents=True, exist_ok=True)
    free_gb = shutil.disk_usage(path).free / 1024 ** 3
    return free_gb >= min_free_gb, f"{free_gb:.1f} GB free"


READINESS = {"database": _check_db, "cache": _check_cache, "disk": _check_disk}


def ready(request):
    """GET /api/v1/health/ready/ — 200 when the database, migrations, cache and disk are fine, else 503.
    Only names and ok/fail are returned (no versions, paths or hostnames)."""
    results = {}
    for name, fn in READINESS.items():
        try:
            results[name] = fn()[0]
        except Exception:  # noqa: BLE001 - any failure means "not ready"
            results[name] = False
    ok = all(results.values())
    return JsonResponse({"status": "ok" if ok else "fail", "checks": results}, status=200 if ok else 503)


def run_all(*, backup_dir: str | None = None, max_backup_age_hours: int = 30) -> list[tuple[str, bool, str]]:
    """Everything an operator should hear about (used by `manage.py ops_check`)."""
    out = []
    for name, fn in READINESS.items():
        try:
            ok, detail = fn()
        except Exception as exc:  # noqa: BLE001
            ok, detail = False, str(exc)[:200]
        out.append((name, ok, detail))

    backup_dir = backup_dir or os.getenv("BACKUP_DIR", "")
    if backup_dir:
        files = sorted(Path(backup_dir).glob("db-*"), key=lambda p: p.stat().st_mtime) if Path(backup_dir).exists() else []
        if not files:
            out.append(("backup", False, f"no backups in {backup_dir}"))
        else:
            age = (time.time() - files[-1].stat().st_mtime) / 3600
            out.append(("backup", age <= max_backup_age_hours, f"newest {files[-1].name}, {age:.0f} h old"))

    from audio.models import TTSJob
    failed = TTSJob.objects.filter(status="failed", updated_at__gte=timezone.now() - timedelta(days=1)).count()
    out.append(("tts_queue", failed == 0, f"{failed} job(s) failed in the last 24 h"))

    from culture.models import CulturalTopic
    overdue = [t.slug for t in CulturalTopic.objects.filter(kind="legal") if t.review_status == "review_due"]
    out.append(("legal_review", not overdue, f"overdue: {', '.join(overdue)}" if overdue else "ok"))

    from ai_teacher.usage import quota_status
    from django.contrib.auth import get_user_model
    some_user = get_user_model().objects.order_by("id").first()
    if some_user and settings.AI_MONTHLY_BUDGET_USD:
        q = quota_status(some_user)
        used = float(q.month_cost) / float(q.month_budget) if q.month_budget else 0
        out.append(("ai_budget", used < 0.8, f"{used:.0%} of the monthly AI budget used"))

    n = recent_errors(Path(settings.LOG_DIR) / "errors.log")
    out.append(("error_log", n == 0, f"{n} ERROR line(s) in the last hour"))
    return out


def recent_errors(path: Path, *, within_seconds: int = 3600) -> int:
    """ERROR (not WARNING: every 404 is a warning) lines logged within the last hour."""
    if not path.exists():
        return 0
    with path.open("rb") as f:
        f.seek(max(0, path.stat().st_size - 512 * 1024))
        lines = f.read().decode("utf-8", "replace").splitlines()
    since = timezone.localtime() - timedelta(seconds=within_seconds)
    count = 0
    for line in lines:
        if " ERROR " not in line[:40]:
            continue
        try:
            stamp = timezone.make_aware(datetime.strptime(line[:19], "%Y-%m-%d %H:%M:%S"))
        except ValueError:
            continue
        count += stamp >= since
    return count
