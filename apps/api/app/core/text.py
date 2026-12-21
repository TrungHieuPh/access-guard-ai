"""Pure text helpers shared by the list search and the agent."""

import unicodedata


def normalise_text(text: str) -> str:
    """Lower case, no diacritics, single spaces: "Đỗ  Thu Hà" -> "do thu ha"."""
    decomposed = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    without_marks = "".join(char for char in decomposed if unicodedata.category(char) != "Mn")
    return " ".join(without_marks.split())
