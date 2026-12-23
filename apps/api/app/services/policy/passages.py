"""Cuts the policy documents into passages for the policy search. Pure: no I/O, no AI.

One passage per `##` section (one SoD rule, one role, one checklist step); a `###` section is its own passage,
named after its parent as well, so "3. Các bước thực hiện › 3.2. GitHub" still says what it belongs to.
"""

import hashlib
from collections.abc import Iterable
from dataclasses import dataclass

from app.core.enums import PolicyDocument
from app.schemas.policy import AccessPolicy
from app.services.policy.documents import read_policy_document

TITLE_MARKER = "# "
SECTION_MARKER = "## "
SUBSECTION_MARKER = "### "
HEADING_SEPARATOR = " › "


@dataclass(frozen=True)
class PolicyPassage:
    document: PolicyDocument
    heading: str
    content: str

    @property
    def text_to_embed(self) -> str:
        """The heading carries much of the meaning ("SOD-001 · Tạo hóa đơn..."), so it is embedded too."""
        return f"{self.heading}\n{self.content}"


@dataclass
class _OpenSection:
    heading: str
    lines: list[str]


def _close(document: PolicyDocument, section: _OpenSection | None) -> list[PolicyPassage]:
    if section is None:
        return []
    content = "\n".join(section.lines).strip()
    return [PolicyPassage(document, section.heading, content)] if content else []


def split_into_passages(document: PolicyDocument, text: str) -> list[PolicyPassage]:
    """Text before the first `##` (the title and its preamble) becomes a passage named after the title."""
    passages: list[PolicyPassage] = []
    parent_heading = ""
    section: _OpenSection | None = None
    for line in text.splitlines():
        if line.startswith(SECTION_MARKER):
            passages += _close(document, section)
            parent_heading = line.removeprefix(SECTION_MARKER).strip()
            section = _OpenSection(parent_heading, [])
        elif line.startswith(SUBSECTION_MARKER):
            passages += _close(document, section)
            heading = line.removeprefix(SUBSECTION_MARKER).strip()
            section = _OpenSection(f"{parent_heading}{HEADING_SEPARATOR}{heading}" if parent_heading else heading, [])
        elif section is None and line.startswith(TITLE_MARKER):
            section = _OpenSection(line.removeprefix(TITLE_MARKER).strip(), [])
        elif section is not None:
            section.lines.append(line)
    return passages + _close(document, section)


def build_policy_passages(policy: AccessPolicy) -> list[PolicyPassage]:
    """Every document the agent can read, written out from the rules in force."""
    return [
        passage
        for document in PolicyDocument
        for passage in split_into_passages(document, read_policy_document(document, policy))
    ]


def fingerprint_passages(passages: Iterable[PolicyPassage], embedding_model: str | None) -> str:
    """Changes whenever a passage or the embedding model does: the index is rebuilt exactly when it is stale."""
    digest = hashlib.sha256((embedding_model or "").encode())
    for passage in passages:
        for part in (passage.document, passage.heading, passage.content):
            digest.update(b"\x00" + part.encode())
    return digest.hexdigest()
