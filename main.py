import asyncio
import logging

from pipecat.runner.types import RunnerArguments, SmallWebRTCRunnerArguments

from orchestrator.scheduler import get_next_contact
from orchestrator.call_manager import mark_failed
from pipecat_agent.agent import run_call


logger = logging.getLogger(__name__)


async def bot(runner_args: RunnerArguments):
    logger.info("bot() invoked")
    # Runner provides the WebRTC connection object here
    if not isinstance(runner_args, SmallWebRTCRunnerArguments):
        logger.error("Unsupported runner args: %s", type(runner_args))
        raise RuntimeError(f"Unsupported runner args: {type(runner_args)}")

    logger.info("Fetching next contact from scheduler")
    contact = get_next_contact()
    if not contact:
        logger.info("No PENDING rows found in Google Sheet.")
        return

    logger.info(
        "Starting call for contact row=%s name=%s phone=%s",
        contact.get("row_index"),
        contact.get("name"),
        contact.get("phone"),
    )
    try:
        logger.info("Calling run_call() for contact")
        await run_call(contact, runner_args.webrtc_connection)
        logger.info("Call completed for row=%s", contact.get("row_index"))
    except Exception as e:
        logger.exception("Call failed for row=%s: %s", contact.get("row_index"), e)
        logger.info("Marking contact as failed")
        mark_failed(contact, f"{type(e).__name__}: {e}")
        raise


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    # Pipecat dev server + /client web UI
    from pipecat.runner.run import main
    main()
