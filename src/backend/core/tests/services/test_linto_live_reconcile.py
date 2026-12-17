"""The live runs whose room ended unheard are closed (fork)."""

# pylint: disable=redefined-outer-name,unused-argument

from io import StringIO
from unittest import mock

from django.core.management import call_command

import pytest

from core.factories import RoomFactory
from core.services.bot_transcription import BotTranscriptionService
from core.services.room_management import RoomManagementException
from core.tasks.linto_live import reconcile_linto_live_runs

pytestmark = pytest.mark.django_db

LIST_ROOMS = "core.services.bot_transcription.RoomManagement.list_room_names"


@pytest.fixture
def teardown():
    """BotTranscriptionService.teardown, mocked."""
    with mock.patch.object(BotTranscriptionService, "teardown") as mocked:
        yield mocked


def _running(**configuration):
    """A room whose configuration says a live run is going."""
    return RoomFactory(
        configuration={"linto": {"session_id": "sess-1"}, **configuration}
    )


def test_a_run_whose_room_is_gone_is_closed(teardown):
    """Meet missed the room's end: the pass closes the run as the end would."""
    gone = _running()
    open_room = _running()
    RoomFactory(configuration={})
    with mock.patch(LIST_ROOMS, return_value={str(open_room.id)}):
        closed = BotTranscriptionService().close_ended_runs()
    assert closed == [str(gone.id)]
    teardown.assert_called_once_with(gone)


def test_without_a_run_livekit_is_not_asked(teardown):
    """No run going: nothing to check."""
    RoomFactory(configuration={})
    with mock.patch(LIST_ROOMS) as list_rooms:
        assert not BotTranscriptionService().close_ended_runs()
    list_rooms.assert_not_called()
    teardown.assert_not_called()


def test_livekit_out_of_reach_closes_nothing(teardown):
    """No answer from LiveKit is no proof the room ended."""
    _running()
    with (
        mock.patch(LIST_ROOMS, side_effect=RoomManagementException("down")),
        pytest.raises(RoomManagementException),
    ):
        BotTranscriptionService().close_ended_runs()
    teardown.assert_not_called()


def test_a_run_that_fails_to_close_leaves_the_others(teardown):
    """One failing close does not hold the rest back."""
    first, second = _running(), _running()
    teardown.side_effect = [RuntimeError("studio down"), None]
    with mock.patch(LIST_ROOMS, return_value=set()):
        closed = BotTranscriptionService().close_ended_runs()
    assert len(closed) == 1
    assert closed[0] in {str(first.id), str(second.id)}
    assert teardown.call_count == 2


def test_the_beat_task_survives_livekit_out_of_reach(teardown):
    """The Celery Beat task logs the failure and waits for the next pass."""
    _running()
    with mock.patch(LIST_ROOMS, side_effect=RoomManagementException("down")):
        assert reconcile_linto_live_runs() is None
    teardown.assert_not_called()


def test_the_command_runs_one_pass(teardown):
    """The CronJob's command closes the runs and says how many."""
    _running()
    out = StringIO()
    with mock.patch(LIST_ROOMS, return_value=set()):
        call_command("linto_live_reconcile", stdout=out)
    assert out.getvalue().strip() == "closed=1"
