"""Splits a message about several people into one task per person, each with the part of the text about them. Pure."""

import re
from collections.abc import Sequence
from dataclasses import dataclass, replace

from app.core.text import normalise_text
from app.schemas.request import EmployeeSchema
from app.services.agent.mentions import Mention, is_listing_gap
from app.services.agent.text_matching import detect_request_types, is_asking_to_keep_old_access, is_moving

_SEPARATOR = re.compile(r"[,;\n]|\.(?=\s|$)|\b(?:và|còn|rồi|and|then)\b", re.IGNORECASE)
# Matched at the end of the normalised text in front of a person who is only named, not changed.
_BYSTANDER_PREFIX = re.compile(
    r"(\b(ban giao|chuyen giao|giao lai|hand(ed|ing)? ?over|handover)\b[^,;.]*\b(cho|sang|to)"
    r"|\b(yeu cau|de nghi|de xuat|chi dao|request(ed)?) (cua|tu|of|from|by)"
    r"|\b(theo|thay|thay the|thay cho|thay the cho|bao cao|bao cao cho|reports? to|replac\w+))"
    r"( (anh|chi|ban|em|ong|ba))?$"
)
_EVERYONE = re.compile(
    r"\b(moi nguoi|tat ca deu|ca hai|ca \w+ nguoi|deu (duoc )?giu|everyone|everybody|all of them|both)\b"
)


@dataclass(frozen=True)
class PersonTask:
    """What the message says about one person."""

    label: str
    """The person as written by the user."""
    candidates: tuple[EmployeeSchema, ...]
    text: str
    """The user's own words about this person; becomes the reason of the request."""
    action_text: str
    """The same text without the people in it, so that a name is never read as a role."""
    is_contradictory: bool = False
    is_bystander: bool = False
    """Named as recipient of a handover, requester...: no access changes for them."""
    is_keeping_old_access: bool = False

    @property
    def is_identified(self) -> bool:
        return len(self.candidates) == 1 and not self.is_contradictory


def _group_by_shared_action(message: str, mentions: Sequence[Mention]) -> list[list[Mention]]:
    groups: list[list[Mention]] = []
    for mention in mentions:
        if groups and is_listing_gap(message[groups[-1][-1].end : mention.start]):
            groups[-1].append(mention)
        else:
            groups.append([mention])
    return groups


def _find_cuts(message: str, groups: Sequence[Sequence[Mention]]) -> list[int]:
    """Where each group's text starts: after the last separator between it and the group before, else at its name."""
    cuts = [0]
    for previous, group in zip(groups, groups[1:], strict=False):
        gap_start, gap_end = previous[-1].end, group[0].start
        separators = list(_SEPARATOR.finditer(message, gap_start, gap_end))
        cuts.append(separators[-1].end() if separators else gap_end)
    return [*cuts, len(message)]


def _hide_people(message: str, start: int, end: int, mentions: Sequence[Mention]) -> str:
    pieces: list[str] = []
    for mention in mentions:
        if start <= mention.start < end:
            pieces.append(message[start : mention.start])
            start = mention.end
    return " ".join([*pieces, message[start:end]])


def _is_bystander_group(message: str, groups: Sequence[Sequence[Mention]], index: int) -> bool:
    previous_end = groups[index - 1][-1].end if index > 0 else 0
    prefix = normalise_text(message[previous_end : groups[index][0].start])
    return _BYSTANDER_PREFIX.search(prefix) is not None


def _build_tasks(message: str, mentions: Sequence[Mention]) -> list[PersonTask]:
    groups = _group_by_shared_action(message, mentions)
    cuts = _find_cuts(message, groups)
    tasks: list[PersonTask] = []
    first_of_last_target = 0
    for index, group in enumerate(groups):
        text = message[cuts[index] : cuts[index + 1]].strip(" ,;\n")
        action_text = _hide_people(message, cuts[index], cuts[index + 1], mentions)
        is_bystander = _is_bystander_group(message, groups, index)
        if is_bystander:
            # "Châu lên Finance Manager, bàn giao cho An, giữ quyền cũ": the end of the text is still about Châu.
            for position in range(first_of_last_target, len(tasks)):
                if not tasks[position].is_bystander:
                    tasks[position] = _extend(tasks[position], text, action_text)
        else:
            first_of_last_target = len(tasks)
        tasks += [
            PersonTask(
                label=mention.label,
                candidates=mention.candidates,
                text=text,
                action_text=action_text,
                is_contradictory=mention.is_contradictory,
                is_bystander=is_bystander,
            )
            for mention in group
        ]
    return tasks


def _extend(task: PersonTask, text: str, action_text: str) -> PersonTask:
    if text == task.text:
        return task
    return replace(task, text=f"{task.text}, {text}", action_text=f"{task.action_text}, {action_text}")


def _names_a_change(task: PersonTask) -> bool:
    return bool(detect_request_types(task.action_text)) or is_moving(task.action_text)


def _is_same_person(known: PersonTask, task: PersonTask) -> bool:
    """A shared name with a change of its own each time is about two people: "Quân lên Tech Lead, Quân nghỉ việc"."""
    if known.candidates != task.candidates:
        return False
    if not task.candidates:
        return normalise_text(known.label) == normalise_text(task.label)
    return known.is_identified or not (_names_a_change(known) and _names_a_change(task))


def _merge_same_person(tasks: Sequence[PersonTask]) -> list[PersonTask]:
    """ "Châu lên Finance Manager. Châu được giữ quyền cũ" is one task."""
    merged: list[PersonTask] = []
    for task in tasks:
        # The latest one: "Quân ... nghỉ việc, Quân ... Tech Lead, Quân được giữ quyền cũ" goes on about the second.
        index = next((i for i in reversed(range(len(merged))) if _is_same_person(merged[i], task)), None)
        if index is None:
            merged.append(task)
        elif merged[index].is_bystander and not task.is_bystander:
            merged[index] = task
        elif not task.is_bystander:
            merged[index] = _extend(merged[index], task.text, task.action_text)
    return merged


def _wants_old_access(task: PersonTask, message: str) -> bool:
    if is_asking_to_keep_old_access(task.action_text):
        return True
    is_for_everyone = _EVERYONE.search(normalise_text(message)) is not None
    return is_for_everyone and is_asking_to_keep_old_access(message)


def split_by_person(message: str, mentions: Sequence[Mention]) -> list[PersonTask]:
    """One task per person in reading order. `message` is the text the mentions were found in."""
    if not mentions:
        return []
    tasks = _merge_same_person(_build_tasks(message, mentions))
    if all(task.is_bystander for task in tasks):
        tasks = [replace(task, is_bystander=False) for task in tasks]
    if len(tasks) == 1:
        tasks = [replace(tasks[0], text=message)]
    return [replace(task, is_keeping_old_access=_wants_old_access(task, message)) for task in tasks]
