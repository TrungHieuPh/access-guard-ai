"""Finds the people a message talks about. Pure text rules: the list of people never depends on the LLM.

A name that matches nobody is reported too (without candidates), so that no one the user wrote is dropped silently.
"""

import re
import unicodedata
from collections import defaultdict
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, replace
from enum import Enum, auto

from app.core.text import normalise_text
from app.schemas.agent import JobRoleOptionSchema
from app.schemas.request import EmployeeSchema


def _word_set(words: str) -> frozenset[str]:
    return frozenset(words.split())


COMMON_SURNAMES = _word_set(
    "nguyễn trần lê phạm hoàng huỳnh phan vũ võ đặng bùi đỗ hồ ngô dương lý đinh đoàn trịnh trương lương tạ tô"
)
# How people call a department when they tell namesakes apart. Department names themselves come from the policy.
DEPARTMENT_ALIASES: dict[str, tuple[str, ...]] = {
    "Engineering": ("kỹ thuật", "phát triển"),
    "Finance": ("tài chính", "kế toán"),
    "HR": ("nhân sự",),
    "Procurement": ("mua hàng", "thu mua"),
    "Sales": ("kinh doanh", "bán hàng"),
    "Audit": ("kiểm toán",),
}
MAX_WORKPLACE_WORDS = 6
MAX_TAGGED_WORDS = 5

_NOT_A_NAME = _word_set(
    "chuyển cho đưa điều thăng bổ nhiệm nghỉ thôi nhân viên mới anh chị bạn em ông bà và còn cùng với từ vào lên sang "
    "qua giữ không cả thứ tháng ngày hai ba tư năm sáu bảy offboard offboarding onboard onboarding promote transfer "
    "move and the from to google workspace github jira erp hr it"
)
_ACTION_AFTER_NAME = _word_set("sang lên qua nghỉ thôi vào chuyển cũng leaves moves joins")
_CONNECTORS = _word_set("và va and cùng còn")

_WORD = re.compile(r"\w+")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_ID_LETTERS = re.compile(r"[a-z]+(?=\d+$)")
_TAG_SIGN = re.compile(r"(?<![\w.+-])@(?=\w)")
# "An, Huy và Châu": nothing but this between two people means that they share one action.
_LISTING_GAP = re.compile(r"(?:[\s,;&/()\-–:•*.]|\b(?:và|va|and|cùng|với|anh|chị|bạn|em|ông|bà)\b)*", re.IGNORECASE)
_SAME_PERSON_GAP = re.compile(r"[ \t]*[(\-–:]?[ \t]*")  # "Châu (E002)", "E002 - Châu"
_WORKPLACE_PREFIX = re.compile(
    r"\s*(?:\(\s*|,?\s*(?:b[êe]n|ph[òo]ng ban|ph[òo]ng|b[ộo] ph[ậa]n|thu[ộo]c|[ởo]|team|kh[ốo]i|from|in)\s+)+",
    re.IGNORECASE,
)


class _Kind(Enum):
    NAME = auto()
    IDENTIFIER = auto()
    NAME_WITH_IDENTIFIER = auto()


@dataclass(frozen=True)
class Mention:
    """One person as written in the message. No candidates: nobody in the directory matches."""

    label: str
    start: int
    end: int
    candidates: tuple[EmployeeSchema, ...] = ()
    is_contradictory: bool = False
    """The name and the id next to it belong to different people, so the user must decide."""
    kind: _Kind = _Kind.NAME


@dataclass(frozen=True)
class _Word:
    text: str
    start: int
    end: int

    @property
    def lower(self) -> str:
        return self.text.lower()

    @property
    def is_capitalised(self) -> bool:
        return self.text[0].isupper()


def clean_message(message: str) -> str:
    """NFC, and without the @ of a tagged person (an email keeps its own)."""
    return _TAG_SIGN.sub("", unicodedata.normalize("NFC", message))


def find_tags(message: str) -> list[int]:
    """Where the tagged people start in the text of `clean_message`: every @ before them has been taken out."""
    matches = _TAG_SIGN.finditer(unicodedata.normalize("NFC", message))
    return [match.start() - removed for removed, match in enumerate(matches)]


def is_listing_gap(text: str) -> bool:
    return _LISTING_GAP.fullmatch(text) is not None


def _split_words(text: str) -> list[_Word]:
    return [_Word(match.group(), match.start(), match.end()) for match in _WORD.finditer(text)]


def _build_vocabulary(roles: Sequence[JobRoleOptionSchema]) -> frozenset[str]:
    """Words of a role, a department or an action: capitalised or not, they are not part of a person's name."""
    phrases = [phrase for role in roles for phrase in (role.department, role.title, *role.aliases)]
    return _NOT_A_NAME | {word.lower() for phrase in phrases for word in _WORD.findall(phrase)}


class _DirectoryIndex:
    """Keeps the few employees whose id, email or given name occurs in the message."""

    def __init__(self, words: Sequence[_Word], text: str, employees: Sequence[EmployeeSchema]) -> None:
        plain_words = {normalise_text(word.text) for word in words}
        lower_text = text.lower()
        self.by_identifier: dict[str, EmployeeSchema] = {}
        self.id_prefixes: set[str] = set()
        self.surnames = set(COMMON_SURNAMES)
        self.namesakes: dict[str, list[EmployeeSchema]] = defaultdict(list)
        for employee in employees:
            employee_id, email = employee.id.lower(), employee.email.lower()
            name = unicodedata.normalize("NFC", employee.full_name).split()
            self.surnames.add(name[0].lower())
            if letters := _ID_LETTERS.match(employee_id):
                self.id_prefixes.add(letters.group())
            if employee_id in plain_words or email in lower_text:
                self.by_identifier |= {employee_id: employee, email: employee}
            if (given_name := normalise_text(name[-1])) in plain_words:
                self.namesakes[given_name].append(employee)


class _MentionScanner:
    def __init__(self, text: str, employees: Sequence[EmployeeSchema], roles: Sequence[JobRoleOptionSchema]) -> None:
        self._text = text
        self._words = _split_words(text)
        self._plain = [normalise_text(word.text) for word in self._words]
        self._index = _DirectoryIndex(self._words, text, employees)
        self._vocabulary = _build_vocabulary(roles)

    def scan(self, tags: Sequence[int]) -> list[Mention]:
        mentions = self._add([], self._find_identifiers())
        mentions = self._add(mentions, self._find_names())
        mentions = self._add(mentions, self._find_unknown_full_names())
        while len(more := self._add(mentions, self._find_unknown_given_names(mentions))) > len(mentions):
            mentions = more  # "Huy, Khoa và Bảo": Bảo is recognised next to Khoa
        return self._add(mentions, self._find_tagged(tags, mentions))

    @staticmethod
    def _add(mentions: Sequence[Mention], more: Iterable[Mention]) -> list[Mention]:
        """The longest text wins where two overlap."""
        accepted = list(mentions)
        for item in sorted(more, key=lambda mention: mention.start - mention.end):
            if all(item.end <= known.start or item.start >= known.end for known in accepted):
                accepted.append(item)
        return sorted(accepted, key=lambda mention: mention.start)

    def _mention(self, first: int, last: int, candidates: Sequence[EmployeeSchema] = ()) -> Mention:
        start, end = self._words[first].start, self._words[last].end
        return Mention(self._text[start:end], start, end, tuple(candidates))

    def _is_followed_closely(self, position: int) -> bool:
        """Only blanks between this word and the next one."""
        if not 0 <= position < len(self._words) - 1:
            return False
        return not self._text[self._words[position].end : self._words[position + 1].start].strip(" ")

    def _is_name_like(self, position: int) -> bool:
        word = self._words[position]
        return word.is_capitalised and not word.text.isupper() and word.lower not in self._vocabulary

    def _find_identifiers(self) -> Iterator[Mention]:
        spans = [(match.group(), match.start(), match.end()) for match in _EMAIL.finditer(self._text)]
        for word in self._words:
            letters = _ID_LETTERS.match(word.lower)
            if letters and letters.group() in self._index.id_prefixes:
                spans.append((word.text, word.start, word.end))
        for label, start, end in spans:
            employee = self._index.by_identifier.get(label.lower())
            yield Mention(label, start, end, (employee,) if employee else (), kind=_Kind.IDENTIFIER)

    # ---- names in the directory ----------------------------------------------------
    def _find_names(self) -> Iterator[Mention]:
        """The longest ending of a name counts: "Lê Minh Châu", else "Minh Châu", else "Châu"."""
        for last, plain in enumerate(self._plain):
            by_length: dict[int, list[EmployeeSchema]] = defaultdict(list)
            for employee in self._index.namesakes.get(plain, ()):
                by_length[self._match_length(last, employee)].append(employee)
            length = max(by_length, default=0)
            if length > 0 and (found := self._confirm_name(last, length, by_length[length])):
                yield found

    def _match_length(self, last: int, employee: EmployeeSchema) -> int:
        name = normalise_text(employee.full_name).split()
        length = 1
        while (
            length < len(name)
            and self._is_followed_closely(last - length)
            and self._plain[last - length] == name[-1 - length]
        ):
            length += 1
        # Alone, a given name must keep its diacritics and capital ("An", not "an"): short names are common words.
        given_name = unicodedata.normalize("NFC", employee.full_name).split()[-1]
        return length if length > 1 or self._words[last].text == given_name else 0

    def _confirm_name(self, last: int, length: int, employees: Sequence[EmployeeSchema]) -> Mention | None:
        first = last - length + 1
        if any(len(employee.full_name.split()) == length for employee in employees):
            return self._mention(first, last, employees)
        if self._is_followed_closely(last) and self._is_name_like(last + 1):
            return None  # "Hà Văn Khoa" is not Hà
        start = first
        while self._is_followed_closely(start - 1) and self._belongs_to_name(start - 1, first):
            start -= 1
        # "Trần Văn Bình" is not "Lê Văn Bình": report the name as written, with nobody attached.
        return self._mention(start, last, employees if start == first else ())

    def _belongs_to_name(self, position: int, first: int) -> bool:
        word = self._words[position]
        has_same_case = word.is_capitalised or not self._words[first].is_capitalised
        if has_same_case and word.lower in self._index.surnames:
            return True
        # The first word of a sentence is capitalised anyway, so it says nothing.
        return self._is_name_like(position) and self._is_followed_closely(position - 1)

    # ---- names that are not in the directory -------------------------------------------
    def _find_unknown_full_names(self) -> Iterator[Mention]:
        for first, word in enumerate(self._words):
            if not word.is_capitalised or word.lower not in self._index.surnames:
                continue
            last = first
            while self._is_followed_closely(last) and self._is_name_like(last + 1):
                last += 1
            if last > first:
                yield self._mention(first, last)

    def _find_unknown_given_names(self, mentions: Sequence[Mention]) -> Iterator[Mention]:
        """ "Huy và Khoa nghỉ việc", "..., Khoa sang Tech Lead": a capitalised word where a person is expected."""
        for position in range(len(self._words)):
            is_part_of_more = self._is_followed_closely(position) and self._is_name_like(position + 1)
            if not self._is_name_like(position) or is_part_of_more:
                continue
            if self._is_listed_with_someone(position, mentions) or self._is_subject(position):
                yield self._mention(position, position)

    def _is_listed_with_someone(self, position: int, mentions: Sequence[Mention]) -> bool:
        word = self._words[position]
        gaps = [self._text[mention.end : word.start] for mention in mentions if mention.end <= word.start]
        gaps += [self._text[word.end : mention.start] for mention in mentions if mention.start >= word.end]
        return any(gap.strip() and is_listing_gap(gap) for gap in gaps)

    def _is_subject(self, position: int) -> bool:
        starts_clause = not self._is_followed_closely(position - 1) or self._words[position - 1].lower in _CONNECTORS
        next_word = self._words[position + 1].lower if self._is_followed_closely(position) else ""
        return starts_clause and next_word in _ACTION_AFTER_NAME

    # ---- tagged with @ --------------------------------------------------------------------
    def _find_tagged(self, tags: Sequence[int], mentions: Sequence[Mention]) -> Iterator[Mention]:
        """The @ says that a person is meant, so what follows is reported even when it looks like no name at all."""
        taken = [range(mention.start, mention.end) for mention in mentions]
        for first, word in enumerate(self._words):
            if word.start in tags and not any(word.start in span for span in taken):
                yield self._read_tag(first, taken)

    def _read_tag(self, first: int, taken: Sequence[range]) -> Mention:
        last = first
        while (
            last - first + 1 < MAX_TAGGED_WORDS
            and self._is_followed_closely(last)
            and self._words[last + 1].lower not in self._vocabulary
            and not any(self._words[last + 1].start in span for span in taken)
        ):
            last += 1
        for end in range(last, first - 1, -1):
            if employees := self._find_by_name_ending(self._plain[first : end + 1]):
                return self._mention(first, end, employees)
        return self._mention(first, last)

    def _find_by_name_ending(self, words: Sequence[str]) -> list[EmployeeSchema]:
        namesakes = self._index.namesakes.get(words[-1], ())
        return [item for item in namesakes if normalise_text(item.full_name).split()[-len(words) :] == list(words)]


def _merge_pair(first: Mention, second: Mention, text: str) -> Mention:
    """ "Lê Minh Châu (E002)" is one person: the id decides, unless it belongs to somebody else."""
    shared = tuple(item for item in first.candidates if item in second.candidates)
    end = second.end + (text[second.end : second.end + 1] == ")")
    return Mention(
        label=text[first.start : end],
        start=first.start,
        end=end,
        candidates=shared or (*first.candidates, *second.candidates),
        is_contradictory=not shared,
        kind=_Kind.NAME_WITH_IDENTIFIER,
    )


def _merge_names_with_identifiers(mentions: Sequence[Mention], text: str) -> list[Mention]:
    merged: list[Mention] = []
    for mention in mentions:
        previous = merged[-1] if merged else None
        if (
            previous is not None
            and {previous.kind, mention.kind} == {_Kind.NAME, _Kind.IDENTIFIER}
            and _SAME_PERSON_GAP.fullmatch(text[previous.end : mention.start])
        ):
            merged[-1] = _merge_pair(previous, mention, text)
        else:
            merged.append(mention)
    return merged


def _list_workplace_phrases(roles: Sequence[JobRoleOptionSchema]) -> dict[str, tuple[str, str | None]]:
    """Normalised text -> the department, or the department and title, that it stands for."""
    phrases: dict[str, tuple[str, str | None]] = {}
    for role in roles:
        for name in (role.department, *DEPARTMENT_ALIASES.get(role.department, ())):
            phrases[normalise_text(name)] = (role.department, None)
    for role in roles:
        for name in (role.title, *role.aliases):
            phrases.setdefault(normalise_text(name), (role.department, role.title))
    return phrases


def _narrow_by_workplace(mention: Mention, text: str, phrases: dict[str, tuple[str, str | None]]) -> Mention:
    """ "Quân bên Finance", "Quân (Accountant)": tells who is meant, not where the person is going."""
    prefix = _WORKPLACE_PREFIX.match(text, mention.end)
    if prefix is None:
        return mention
    words = _split_words(text[prefix.end() :])[:MAX_WORKPLACE_WORDS]
    for count in range(len(words), 0, -1):
        workplace = phrases.get(" ".join(normalise_text(word.text) for word in words[:count]))
        if workplace is None:
            continue
        department, title = workplace
        end = prefix.end() + words[count - 1].end
        end += text[end : end + 1] == ")"
        fitting = tuple(
            item for item in mention.candidates if item.department == department and title in (None, item.title)
        )
        candidates = fitting or mention.candidates
        return replace(mention, label=text[mention.start : end], end=end, candidates=candidates)
    return mention


def find_mentions(
    message: str,
    employees: Sequence[EmployeeSchema],
    roles: Sequence[JobRoleOptionSchema],
    tags: Sequence[int] = (),
) -> list[Mention]:
    """In reading order. Give it the text of `clean_message` and its `find_tags`: positions refer to that text."""
    mentions = _merge_names_with_identifiers(_MentionScanner(message, employees, roles).scan(tags), message)
    phrases = _list_workplace_phrases(roles)
    return [_narrow_by_workplace(mention, message, phrases) for mention in mentions]
