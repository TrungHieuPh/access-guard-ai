"""Pure text rules that map a free-text HR message (Vietnamese or English) to a request type, employee and role."""

import re
import unicodedata
from collections.abc import Callable, Sequence

from app.core.enums import RequestType
from app.core.text import normalise_text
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
# "Huy sang Tech Lead": only counts next to the name of a role.
_MOVE_PATTERN = re.compile(r"\b(sang|len|qua|to)\b")
# Runs on text with diacritics: "đừng" without them is also the given name Dũng. Refusing the old access is no refusal.
_NEGATION_PATTERN = re.compile(
    r"\b(?:không|khong|chưa|chua|đừng|hủy|huỷ|not|don't|cancel)\b"
    r"(?! (?:(?:cần|can|được|duoc) )?(?:giữ|giu|keep))([^,.;:]*)"
)
_NEGATION_REACH_IN_WORDS = 8
_KEEP_ACCESS_PATTERN = re.compile(r"\b(giu\b.*\bquyen|keep\w*\b.*\baccess)\b")
_DROP_ACCESS_PATTERN = re.compile(r"\b(khong|dung|not)( can| duoc)? (giu|keep)\b")


def split_words(text: str) -> list[str]:
    return re.findall(r"\w+", unicodedata.normalize("NFC", text))


def _contains_phrase(normalised_text: str, phrase: str) -> bool:
    normalised_phrase = normalise_text(phrase)
    # The plain check first: compiling one pattern per employee is what makes a large directory slow.
    if normalised_phrase not in normalised_text:
        return False
    return re.search(rf"\b{re.escape(normalised_phrase)}\b", normalised_text) is not None


def detect_request_types(message: str) -> list[RequestType]:
    """More than one match means the message is ambiguous; the caller must ask."""
    text = normalise_text(message)
    return [request_type for request_type, pattern in _REQUEST_TYPE_PATTERNS.items() if pattern.search(text)]


def is_moving(message: str) -> bool:
    return _MOVE_PATTERN.search(normalise_text(message)) is not None


def is_refusing_change(message: str) -> bool:
    """ "Hà không nghỉ việc", "đừng chuyển Huy sang Tech Lead"."""
    text = " ".join(unicodedata.normalize("NFC", message).lower().split())
    for refused in _NEGATION_PATTERN.findall(text):
        reach = " ".join(refused.split()[:_NEGATION_REACH_IN_WORDS])
        if detect_request_types(reach) or is_moving(reach):
            return True
    return False


def is_asking_to_keep_old_access(message: str) -> bool:
    text = normalise_text(message)
    return _KEEP_ACCESS_PATTERN.search(text) is not None and _DROP_ACCESS_PATTERN.search(text) is None


def match_employees(query: str, employees: Sequence[EmployeeSchema]) -> list[EmployeeSchema]:
    """Best tier wins: id or email, full name in the text, short query within a name, then given name alone.

    The given name must keep its diacritics and capital ("An", not "an"): short names are common words.
    """
    text = normalise_text(query)
    query_words = set(split_words(text))
    original_words = set(split_words(query))

    def has_id_or_email(employee: EmployeeSchema) -> bool:
        return employee.id.lower() in query_words or employee.email.lower() in text

    def has_full_name(employee: EmployeeSchema) -> bool:
        return _contains_phrase(text, employee.full_name)

    def is_part_of_name(employee: EmployeeSchema) -> bool:
        return bool(query_words) and query_words <= set(split_words(normalise_text(employee.full_name)))

    def has_given_name(employee: EmployeeSchema) -> bool:
        return split_words(employee.full_name)[-1] in original_words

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
