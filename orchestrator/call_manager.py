import logging

from orchestrator.sheets import update_row

logger = logging.getLogger(__name__)

def mark_failed(contact: dict, reason: str):
    logger.info("call_manager: marking contact row=%s as FAILED: %s", contact.get("row_index"), reason)
    update_row(
        contact["ws"],
        contact["row_index"],
        {
            "status": "FAILED",
            "notes": reason[:250],
        },
    )
    logger.info("call_manager: contact marked as FAILED successfully")
