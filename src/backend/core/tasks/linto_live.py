"""Tasks of the LinTO live transcription (fork)."""

# The service imports the recording mediator, which would be a circular import
# at module scope: it is imported in the task.
# ruff: noqa: PLC0415
# pylint: disable=import-outside-toplevel

import logging

from core.tasks._task import task

logger = logging.getLogger(__name__)


@task
def reconcile_linto_live_runs():
    """Close the live runs whose room ended unheard (Celery Beat)."""
    from core.services.bot_transcription import BotTranscriptionService

    try:
        closed = BotTranscriptionService().close_ended_runs()
    except Exception:  # pylint: disable=broad-exception-caught
        logger.exception("LinTO live reconciliation failed")
        return None
    if closed:
        logger.info("LinTO live reconciliation: %d runs closed", len(closed))
    return closed
