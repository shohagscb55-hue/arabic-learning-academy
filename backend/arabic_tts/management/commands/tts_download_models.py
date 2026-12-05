"""Download the free TTS model files into TTS_MODEL_DIR and check their sha256 (safe to run again)."""
import io
import shutil
import tempfile
import urllib.request
import zipfile
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from arabic_tts.engines.tiny_voca import FILES, sha256_file


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "arabic-tts-model-download"})
    with urllib.request.urlopen(req, timeout=300) as resp:  # noqa: S310 - fixed https hosts from FILES
        return resp.read()


class Command(BaseCommand):
    help = "Download Tiny-Voca Arabic and the CATT diacritizer (≈ 110 MB) and verify their checksums."

    def add_arguments(self, parser):
        parser.add_argument("--check", action="store_true", help="Only verify what is there.")

    def handle(self, *args, check, **opts):
        root = Path(settings.TTS_MODEL_DIR)
        zips: dict[str, bytes] = {}
        bad = []
        for name, (url, digest) in FILES.items():
            target = root / name
            if target.is_file() and sha256_file(target) == digest:
                self.stdout.write(f"ok       {name}")
                continue
            if check:
                bad.append(name)
                self.stdout.write(f"MISSING  {name}" if not target.is_file() else f"CHANGED  {name}")
                continue
            self.stdout.write(f"download {name} …")
            base, _, member = url.partition("#")
            if member:
                if base not in zips:
                    zips[base] = fetch(base)
                with zipfile.ZipFile(io.BytesIO(zips[base])) as z:
                    entry = next((n for n in z.namelist() if n.endswith("/" + member) or n == member), None)
                    if entry is None:
                        raise CommandError(f"{member} not in {base}")
                    data = z.read(entry)
            else:
                data = fetch(base)
            target.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as tmp:
                tmp.write(data)
            tmp_path = Path(tmp.name)
            if sha256_file(tmp_path) != digest:
                tmp_path.unlink()
                raise CommandError(f"{name}: checksum does not match — file not installed")
            shutil.move(tmp_path, target)
            self.stdout.write(self.style.SUCCESS(f"ok       {name}"))
        if bad:
            raise CommandError(f"{len(bad)} file(s) missing or changed in {root}")
