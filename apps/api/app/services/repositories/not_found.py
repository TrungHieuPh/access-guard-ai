"""The NotFoundError of each stored record, worded once for every storage backend."""

from app.core.exceptions import NotFoundError


def employee_not_found(employee_id: str) -> NotFoundError:
    return NotFoundError(f"Không tìm thấy nhân sự {employee_id}")


def request_not_found(request_id: str) -> NotFoundError:
    return NotFoundError(f"Không tìm thấy yêu cầu {request_id}")


def snapshot_not_found(request_id: str) -> NotFoundError:
    return NotFoundError(f"Không có snapshot để rollback yêu cầu {request_id}")


def alert_not_found(alert_id: str) -> NotFoundError:
    return NotFoundError(f"Không tìm thấy cảnh báo {alert_id}")


def run_not_found(run_id: str) -> NotFoundError:
    return NotFoundError(f"Không tìm thấy lượt chạy {run_id}")


def policy_version_not_found(number: int) -> NotFoundError:
    return NotFoundError(f"Không tìm thấy phiên bản luật {number}")
