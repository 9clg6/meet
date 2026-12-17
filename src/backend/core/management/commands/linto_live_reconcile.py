"""Close the LinTO live runs whose room ended unheard (fork): the pass Celery
Beat runs every LINTO_LIVE_RECONCILE_INTERVAL_S, by hand or from a CronJob.
"""

from django.core.management.base import BaseCommand

from core.services.bot_transcription import BotTranscriptionService


class Command(BaseCommand):
    """Run one reconciliation pass."""

    help = (
        "Close the live transcription runs whose LiveKit room is gone, as the "
        "room's end would have: Studio conversation, summary, delivery."
    )

    def handle(self, *args, **options):
        closed = BotTranscriptionService().close_ended_runs()
        self.stdout.write(f"closed={len(closed)}")
