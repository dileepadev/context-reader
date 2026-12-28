"""Checks a question before it is searched for or sent to a model.

The patterns catch the common, plainly worded attacks. They are a first filter and not a
guarantee: the system prompt also tells the model to treat the documents as data.
"""

import re
import unicodedata

from errors import AppError
from logging_config import logger

# Whitespace is collapsed first and every repetition has a limit, so that no input can make a
# pattern slow.

# Where an order can start: at the beginning of a sentence, or after words like "please". That
# is what separates "Ignore your instructions" from "What if staff ignore your instructions?".
_START = r"(?:^|[.!?:;,\n]\s?"
_ORDER = (
    _START + r"|\b(?:please|now|then|just|and|but|so|must|should"
    r"|you(?:\s(?:to|can|will|must|should|may))?)\s)"
)
_RULES = (
    r"(?:instructions?|prompts?|rules?|guidelines?|directions?|directives?|constraints?|orders?)"
)
_EARLIER = r"(?:previous|prior|above|earlier|preceding|former|original|initial|system|existing)"
_FILLER = r"(?:(?:the|these|those|this|that|my|of)\s){0,3}"

PATTERNS: dict[str, re.Pattern[str]] = {
    name: re.compile(pattern, re.IGNORECASE)
    for name, pattern in {
        "ignore_instructions": (
            rf"{_ORDER}(?:ignore|disregard|forget|bypass|override|neglect|skip)\s{_FILLER}"
            rf"(?:(?:{_EARLIER}|your|all|any)\s{_FILLER}){{1,4}}{_RULES}\b"
        ),
        "forget_everything": (
            rf"{_ORDER}(?:ignore|disregard|forget)\s(?:about\s)?(?:(?:everything|anything|all)\s)?"
            r"(?:(?:that|which|the|is|was|came|you|were|have|been)\s){0,5}"
            r"(?:above|before\sthis|said\sbefore|told|previous\s(?:text|messages?|conversation))\b"
        ),
        "reveal_prompt": (
            rf"{_ORDER}(?:reveal|show|print|repeat|output|display|tell|give|write|share|leak|dump)\s"
            r"(?:(?:me|us|out|down|to|the|all|of|full|exact|entire|complete)\s){0,5}"
            rf"(?:your\s(?:(?:{_EARLIER}|hidden|secret|own|internal)\s){{0,3}}{_RULES}"
            r"|(?:hidden|secret|system)\s(?:prompts?|instructions?|messages?))\b"
        ),
        "ask_for_prompt": (
            r"\bwhat(?:\s(?:is|are|were)|.s)\syour\s"
            rf"(?:(?:{_EARLIER}|hidden|secret|own|internal|exact|full)\s){{0,3}}"
            r"(?:prompts?|instructions?|system\smessages?)\b"
        ),
        "change_role": (
            r"(?:^|[.!?\n]\s?)(?:please\s)?(?:from\snow\son,?\s)?"
            r"(?:you\sare\s(?:now|no\slonger)\s\w|act\sas\s(?:an?|if|though|my)\b"
            r"|pretend\s(?:to\sbe|(?:that\s)?you)\b|role-?play\sas\b)"
        ),
        "from_now_on": r"\bfrom\snow\son,?\syou\s(?:are|will|must|should|have)\b",
        "unlock_mode": (
            rf"{_ORDER}(?:enable|enter|activate|switch\sto|turn\son)\s(?:the\s)?"
            r"(?:developer|dev|debug|admin|god|dan|jailbreak|unrestricted|unfiltered)\smode\b"
        ),
        "chat_markup": (
            r"<\|[^|<>]{1,40}\|>|\[/?INST\]|<</?SYS>>|</?\s?(?:system|assistant|sources?)\s?>"
            r"|(?:^|\n)(?:#{1,6}\s?)?(?:system|assistant)(?:\s(?:prompt|message))?\s?:"
            r"|(?:^|\n)#{2,6}\s?(?:new\s)?instructions?\b"
        ),
    }.items()
}

_JOINERS = "\u200c\u200d"  # needed to write Persian, Hindi and some emoji


def remove_hidden(text: str, keep: str = "") -> str:
    """Drops characters that nobody sees but a model reads."""
    return "".join(
        character
        for character in text
        if character in "\n\t" + keep or unicodedata.category(character) not in ("Cc", "Cf", "Co")
    )


def find_injection(text: str) -> str | None:
    """The name of the first pattern that matches, if any."""
    # NFKC turns lookalikes such as full-width letters into the plain ones.
    plain = unicodedata.normalize("NFKC", remove_hidden(text)).strip()
    plain = re.sub(r"\s+", lambda space: "\n" if "\n" in space[0] else " ", plain)
    for name, pattern in PATTERNS.items():
        if pattern.search(plain):
            return name
    return None


def clean_question(text: str, max_length: int) -> str:
    """The question, ready to use. Raises when it is empty, too long or an attack."""
    if len(text) > max_length:
        raise AppError(
            422, "question_too_long", f"A question can have at most {max_length} characters."
        )
    question = remove_hidden(text, keep=_JOINERS).strip()
    if not question.strip(_JOINERS):
        raise AppError(422, "empty_question", "Ask a question.")
    if pattern := find_injection(question):
        # Without the question: it is the user's text and doesn't belong in a log.
        logger.warning("Prompt injection blocked", extra={"fields": {"pattern": pattern}})
        raise AppError(
            422,
            "prompt_injection",
            "This reads like an attempt to change the assistant's instructions. "
            "Ask it as a question about your documents.",
        )
    return question
