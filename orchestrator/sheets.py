import os
import logging
from datetime import datetime, timezone
import gspread
from google.oauth2.service_account import Credentials

from config.env import GOOGLE_SERVICE_ACCOUNT_JSON, GOOGLE_SHEET_NAME

logger = logging.getLogger(__name__)

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive"
]

def _client():
    logger.debug("sheets: creating gspread client")
    creds = Credentials.from_service_account_file(GOOGLE_SERVICE_ACCOUNT_JSON, scopes=SCOPES)
    return gspread.authorize(creds)

def get_first_pending():
    logger.info("sheets: fetching first PENDING row from '%s'", GOOGLE_SHEET_NAME)
    ws = _client().open(GOOGLE_SHEET_NAME).sheet1
    rows = ws.get_all_records()

    for idx, row in enumerate(rows, start=2):  # row 1 is header
        status = str(row.get("status", "")).strip().upper()
        if status == "PENDING":
            logger.info("sheets: found PENDING row index=%s name=%s phone=%s", idx, row.get("name"), row.get("phone"))
            return ws, idx, row

    logger.info("sheets: no PENDING rows found")
    return None, None, None

def update_row(ws, row_index: int, updates: dict):
    logger.info("sheets: updating row %s with keys=%s", row_index, list(updates.keys()))
    header = ws.row_values(1)
    col = {h: i + 1 for i, h in enumerate(header)}

    updates = dict(updates)
    updates["updated_at"] = datetime.now(timezone.utc).isoformat()

    for k, v in updates.items():
        if k in col:
            logger.debug("sheets: updating cell row=%s col=%s (%s) with value='%s'", row_index, col[k], k, v)
            ws.update_cell(row_index, col[k], v)