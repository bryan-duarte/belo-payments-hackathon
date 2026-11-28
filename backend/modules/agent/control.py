import asyncio

from pydantic import ValidationError

from clients.realtime import RealtimeSubscription
from contracts.agent import RunControlAction, RunControlCommand
from core.logging_config import get_logger
from modules.agent.state import RunState, StopRequest

logger = get_logger(__name__)


async def follow_run_controls(
    subscription: RealtimeSubscription, state: RunState, run_task: asyncio.Task[object]
) -> None:
    """Applies the stop and steer commands that humans publish on the run's control channel.

    A stop waits for an in-flight payment to finish first, so it never cuts one in half.
    """
    async for realtime_event in subscription:
        try:
            command = RunControlCommand.model_validate(realtime_event.payload)
        except ValidationError:
            logger.warning("run_control_ignored", run_id=str(state.run_id))
            continue
        if command.action is RunControlAction.STEER and command.message:
            state.steering.put(command.message)
            continue
        is_stoppable = state.stop_request is None and not state.is_finishing
        if command.action is RunControlAction.STOP and is_stoppable:
            state.stop_request = StopRequest(actor=command.actor, reason=command.message)
            async with state.payment_lock:
                if not state.is_finishing:
                    run_task.cancel()
            return
