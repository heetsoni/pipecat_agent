import logging

from orchestrator.sheets import get_first_pending

logger = logging.getLogger(__name__)

def get_next_contact():
    logger.info("scheduler: get_next_contact() called")
    ws, idx, row = get_first_pending()
    if not row:
        logger.info("scheduler: no pending rows found")
        return None

    contact = {
        "ws": ws,
        "row_index": idx,
        "name": row.get("name", "there"),
        "phone": row.get("phone", ""),
        "event_title": row.get("event_title", "our event"),
        "event_date": row.get("event_date", "soon"),
        "event_city": row.get("event_city", "your city"),
        "raw": row,
    }
    logger.info(
        "scheduler: selected contact row=%s name=%s phone=%s event=%s",
        idx,
        contact["name"],
        contact["phone"],
        contact["event_title"],
    )
    return contact
