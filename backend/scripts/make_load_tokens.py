"""Create N throw-away learner accounts (loadtest_*) and write their access tokens for the load test.
Development databases only. Remove them afterwards with: python scripts/make_load_tokens.py --delete"""
import json
import os
import sys
from pathlib import Path

import django

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from datetime import timedelta  # noqa: E402

from django.conf import settings  # noqa: E402
from django.contrib.auth import get_user_model  # noqa: E402
from rest_framework_simplejwt.tokens import AccessToken  # noqa: E402

User = get_user_model()
OUT = Path(__file__).parent / "load_tokens.json"

if not settings.DEBUG:
    sys.exit("Refusing to run with DEBUG off (production).")
if "--delete" in sys.argv:
    n = User.objects.filter(username__startswith="loadtest_").delete()[0]
    OUT.unlink(missing_ok=True)
    print(f"deleted {n} rows")
    sys.exit(0)

count = int(sys.argv[1]) if len(sys.argv) > 1 else 20
tokens = []
for i in range(count):
    user, _ = User.objects.get_or_create(username=f"loadtest_{i}", defaults={"email": f"loadtest_{i}@example.com"})
    token = AccessToken.for_user(user)
    token.set_exp(lifetime=timedelta(hours=2))
    tokens.append(str(token))
OUT.write_text(json.dumps(tokens))
print(f"{count} tokens -> {OUT}")
