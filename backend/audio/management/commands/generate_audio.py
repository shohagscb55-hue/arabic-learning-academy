"""Generate pronunciation audio with a TTS provider and store it (each text is synthesised once).

Examples:
    python manage.py generate_audio --dry-run
    python manage.py generate_audio --only-ids vocabulary:12,13 --limit 5
    python manage.py generate_audio --kinds vocabulary,expression --budget 6000
    python manage.py generate_audio --kinds vocabulary_example,expression_example --budget 3000
"""
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from audio.services import KINDS, pending_items, synthesize_and_store
from audio.tts import TTSError, get_tts_provider


class Command(BaseCommand):
    help = "Generate and store TTS pronunciation audio for vocabulary and Saudi expressions."

    def add_arguments(self, parser):
        parser.add_argument("--provider", default=None, help="tiny_voca (free, on this server) or elevenlabs; "
                            "default: settings.TTS_PROVIDER")
        parser.add_argument("--kinds", default="vocabulary,expression",
                            help="Comma-separated: vocabulary, expression, vocabulary_example, expression_example")
        parser.add_argument("--limit", type=int, default=0, help="Max items this run (0 = no limit).")
        parser.add_argument("--budget", type=int, default=3000,
                            help="Max characters/credits to spend this run (safety cap).")
        parser.add_argument("--only-ids", default="",
                            help="Restrict to ids, e.g. 'vocabulary:12,13' (kind:id,id).")
        parser.add_argument("--dry-run", action="store_true", help="Only show what would be generated and the cost.")

    def handle(self, *args, **opts):
        kinds = {k.strip() for k in opts["kinds"].split(",") if k.strip()}
        if not kinds <= set(KINDS):
            raise CommandError(f"--kinds accepts: {', '.join(KINDS)}")
        try:
            provider = get_tts_provider(opts["provider"] or settings.TTS_PROVIDER)
        except TTSError as exc:
            raise CommandError(str(exc))

        items = pending_items(kinds, provider)
        if opts["only_ids"]:
            kind, _, ids = opts["only_ids"].partition(":")
            wanted = {int(i) for i in ids.split(",") if i.strip().isdigit()}
            items = [i for i in items if i.kind == kind.strip() and i.obj.pk in wanted]
        if opts["limit"]:
            items = items[: opts["limit"]]

        planned, spent_estimate = [], 0
        for item in items:
            if spent_estimate + len(item.text) > opts["budget"]:
                break
            planned.append(item)
            spent_estimate += len(item.text)

        if provider.name == "tiny_voca":
            plan_label = "free, self-hosted (Apache-2.0); Saudi-dialect items are skipped"
        else:
            plan_label = "commercial" if getattr(provider, "commercial", False) else "FREE (non-commercial, attribution)"
        self.stdout.write(f"Provider: {provider.name} | voice: {getattr(provider, 'voice_id', '-')} | licence: {plan_label}")
        self.stdout.write(f"Pending: {len(items)} | this run: {len(planned)} items, ~{spent_estimate} characters "
                          f"(budget {opts['budget']})")
        if opts["dry_run"]:
            for item in planned[:20]:
                self.stdout.write(f"  {item.label}: {item.text}")
            return

        spent, made, failed, consecutive = 0, 0, 0, 0
        for item in planned:
            try:
                audio = synthesize_and_store(item, provider)
            except TTSError as exc:
                failed += 1
                consecutive += 1
                self.stderr.write(f"  {item.label} failed: {exc}")
                account_problem = exc.status in (401, 402, 403, 429) or "free_users_not_allowed" in str(exc) \
                    or "voice_not_found" in str(exc)
                if account_problem:
                    self.stderr.write("Stopping: authentication, plan/voice permission, quota or rate-limit problem.")
                    break
                if consecutive >= 3:
                    self.stderr.write("Stopping: 3 failures in a row.")
                    break
                continue
            consecutive = 0
            made += 1
            spent += audio.characters
            self.stdout.write(f"  {item.label} ✓ {audio.characters} chars → {audio.file.name}")
        self.stdout.write(self.style.SUCCESS(f"Done: {made} created, {failed} failed, {spent} characters spent."))
