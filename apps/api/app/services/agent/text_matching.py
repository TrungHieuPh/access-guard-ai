"""Pure text rules that map a free-text HR message (Vietnamese or English) to a request type, employee and role."""

import re
import unicodedata
from collections.abc import Callable, Sequence

from app.core.enums import RequestType
from app.schemas.agent import JobRoleOptionSchema
from app.schemas.request import EmployeeSchema

# Patterns run on normalised text: lower case, no diacritics.
_REQUEST_TYPE_PATTERNS: dict[RequestType, re.Pattern[str]] = {
    RequestType.OFFBOARDING: re.compile(
        r"\b(nghi viec|thoi viec|nghi lam|cham dut hop dong|roi cong ty|sa thai|offboard\w*|resign\w*|leaving)\b"
    ),
    RequestType.ONBOARDING: re.compile(
        r"\b(nhan vien moi|nhan su moi|vao lam|nhan viec|gia nhap|onboard\w*|new hire|joining|joins)\b"
    ),
    RequestType.INTERNAL_TRANSFER: re.compile(
        r"\b(thang chuc|bo nhiem|dieu chuyen|len lam|chuyen\b.*\b(sang|len|qua)|transfer\w*|promot\w*|moves? to)\b"
    ),
}
_KEEP_ACCESS_PATTERN = re.compile(r"\b(giu\b.*\bquyen|keep\w*\b.*\baccess)\b")
_DROP_ACCESS_PATTERN = re.compile(r"\b(khong|dung|not)( can| duoc)? (giu|keep)\b")


def normalise_text(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    without_marks = "".join(char for char in decomposed if unicodedata.category(char) != "Mn")
    return " ".join(without_marks.split())


def _words(text: str) -> list[str]:
    return re.findall(r"\w+", unicodedata.normalize("NFC", text))


def _contains_phrase(normalised_text: str, phrase: str) -> bool:
    return re.search(rf"\b{re.escape(normalise_text(phrase))}\b", normalised_text) is not None


def detect_request_types(message: str) -> list[RequestType]:
    """More than one match means the message is ambiguous; the caller must ask."""
    text = normalise_text(message)
    return [request_type for request_type, pattern in _REQUEST_TYPE_PATTERNS.items() if pattern.search(text)]


def is_asking_to_keep_old_access(message: str) -> bool:
    text = normalise_text(message)
    return _KEEP_ACCESS_PATTERN.search(text) is not None and _DROP_ACCESS_PATTERN.search(text) is None


def match_employees(query: str, employees: Sequence[EmployeeSchema]) -> list[EmployeeSchema]:
    """Best tier wins: id or email, full name in the text, short query within a name, then given name alone.

    The given name must keep its diacritics and capital ("An", not "an"): short names are common words.
    """
    text = normalise_text(query)
    query_words = set(_words(text))
    original_words = set(_words(query))

    def has_id_or_email(employee: EmployeeSchema) -> bool:
        return employee.id.lower() in query_words or employee.email.lower() in text

    def has_full_name(employee: EmployeeSchema) -> bool:
        return _contains_phrase(text, employee.full_name)

    def is_part_of_name(employee: EmployeeSchema) -> bool:
        return bool(query_words) and query_words <= set(_words(normalise_text(employee.full_name)))

    def has_given_name(employee: EmployeeSchema) -> bool:
        return _words(employee.full_name)[-1] in original_words

    tiers: tuple[Callable[[EmployeeSchema], bool], ...] = (
        has_id_or_email,
        has_full_name,
        is_part_of_name,
        has_given_name,
    )
    for is_match in tiers:
        if matches := [employee for employee in employees if is_match(employee)]:
            return matches
    return []


def match_job_roles(message: str, roles: Sequence[JobRoleOptionSchema]) -> list[JobRoleOptionSchema]:
    text = normalise_text(message)
    return [role for role in roles if any(_contains_phrase(text, name) for name in (role.title, *role.aliases))]
