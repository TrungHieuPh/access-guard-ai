"""Display ids of stored records. Shared by every storage backend so ids look the same whichever one runs."""

FIRST_REQUEST_NUMBER = 1001
FIRST_ALERT_NUMBER = 1
FIRST_RUN_NUMBER = 1


def format_request_id(number: int) -> str:
    return f"REQ-{number}"


def format_alert_id(number: int) -> str:
    return f"ALT-{number:02d}"


def format_run_id(number: int) -> str:
    return f"RUN-{number:04d}"
