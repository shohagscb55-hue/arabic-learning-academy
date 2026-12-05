"""The text-to-speech worker: loads the model once and speaks queued texts one at a time.

Run as its own service (systemd), never inside gunicorn. It handles learners' requests (arabic_tts) first and
then, when idle, lesson audio jobs for words and phrases (audio app, provider tiny_voca).
"""
import signal
import time

from django.core.management.base import BaseCommand
from django.db import close_old_connections

from arabic_tts import service
from arabic_tts.providers import get_provider
from audio.jobs import run_jobs
from audio.tts import TinyVocaProvider


class Command(BaseCommand):
    help = "Process queued Arabic TTS (one process, one thread; stop with SIGTERM)."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Empty the queue once and exit.")
        parser.add_argument("--idle-sleep", type=float, default=2.0)
        parser.add_argument("--no-lessons", action="store_true", help="Skip lesson audio jobs.")

    def handle(self, *args, once, idle_sleep, no_lessons, **opts):
        self.stop = False
        signal.signal(signal.SIGTERM, self._stop)
        signal.signal(signal.SIGINT, self._stop)
        provider = get_provider("tiny_voca")
        provider.engine.load()  # fail early (and visibly) when the model files are missing
        lessons = None if no_lessons else TinyVocaProvider()
        self.stdout.write(f"TTS worker ready ({provider.version}, {provider.engine.threads} thread)")
        service.requeue_stale()
        last_stale_check = time.monotonic()
        while not self.stop:
            close_old_connections()
            service.heartbeat("busy")
            audio = service.process_next()
            if audio is not None:
                self.stdout.write(f"{audio.status:6} {audio.pk} {audio.duration_s or 0}s {audio.text[:40]}")
                continue
            if lessons is not None:
                counts = run_jobs(limit=5, budget=10_000, provider=lessons)
                if counts["done"] or counts["failed"] or counts["skipped"]:
                    self.stdout.write(f"lesson audio: {counts}")
                    continue
            if once:
                break
            service.heartbeat("idle")
            if time.monotonic() - last_stale_check > 300:
                service.requeue_stale()
                last_stale_check = time.monotonic()
            time.sleep(idle_sleep)
        self.stdout.write("TTS worker stopped")

    def _stop(self, *args):
        self.stop = True
