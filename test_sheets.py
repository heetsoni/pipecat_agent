import gspread
from google.oauth2.service_account import Credentials

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive"
]

creds = Credentials.from_service_account_file(
    "service_account.json",
    scopes=SCOPES
)

client = gspread.authorize(creds)

sheet = client.open("callagent").sheet1

sheet.update_cell(1, 1, "Hello from Pipecat 🤖")
print("Success!")

from orchestrator.sheets import get_first_pending, update_row

ws, idx, row = get_first_pending()
print("FOUND:", idx, row)

if not row:
    raise SystemExit("No PENDING row found")

update_row(ws, idx, {
    "status": "TESTED",
    "notes": "Sheets update test OK"
})

print("Updated row", idx)
