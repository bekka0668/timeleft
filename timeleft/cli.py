from __future__ import annotations

import argparse
import calendar
import json
import math
import os
import re
import shutil
import string
import sys
import time
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Sequence, Tuple

from . import __version__
from .core import (
    ALL_PERIODS,
    BAR_STYLES,
    PERIODS,
    build_report,
    format_duration,
    render_bar,
    span_for,
)

DEFAULT_WIDTH = 25
ROW_FIXED_WIDTH = 31
ANSI_GREEN = "\033[32m"
ANSI_YELLOW = "\033[33m"
ANSI_RED = "\033[31m"
ANSI_RESET = "\033[0m"
MAX_WATCH_SECONDS = 86400
WEEKDAY_NAMES = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
WEEK_STARTS = {name: index for index, name in enumerate(WEEKDAY_NAMES)}
WEEK_STARTS.update({name[:3]: index for index, name in enumerate(WEEKDAY_NAMES)})
WEEK_STARTS.update({"tues": 1, "weds": 2, "thur": 3, "thurs": 3})
WEEK_START_NUMBERS = {str(index + 1): index for index in range(7)}
WEEK_START_CHOICES = {**WEEK_STARTS, **WEEK_START_NUMBERS}
PERIOD_ALIASES = {period[0]: period for period in ALL_PERIODS}
PERIOD_ALIASES.update(
    {
        "hr": "hour", "hrs": "hour",
        "wk": "week", "wks": "week",
        "mo": "month", "mos": "month",
        "qtr": "quarter", "qtrs": "quarter",
        "yr": "year", "yrs": "year",
        "min": "minute", "mins": "minute",
    }
)
PERIOD_CHOICES = ", ".join(
    "%s (%s)"
    % (
        period,
        ", ".join(alias for alias, target in PERIOD_ALIASES.items() if target == period),
    )
    for period in ALL_PERIODS
)
FORMAT_PLACEHOLDERS = (
    "period", "start", "end", "total_seconds", "total", "fraction",
    "percent", "percent_left", "elapsed_seconds", "elapsed",
    "remaining_seconds", "remaining",
)
RELATIVE_UNITS = {
    "s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800,
    "fortnight": 1209600, "fortnights": 1209600,
}
WATCH_UNITS = {"": 1.0, "s": 1.0, "m": 60.0, "h": 3600.0}
WATCH_PART = re.compile(r"(\d+(?:\.\d+)?)([smh])")
CALENDAR_UNITS = {
    "mo": 1, "mon": 1, "month": 1, "months": 1,
    "q": 3, "qtr": 3, "qtrs": 3, "quarter": 3, "quarters": 3,
    "y": 12, "yr": 12, "year": 12, "years": 12,
}
CLOCK_FORMATS = ("%H:%M:%S", "%H:%M", "%H.%M")
TWELVE_HOUR = re.compile(
    r"^(\d{1,2})(?:[.:](\d{2}))?(?:[.:](\d{2}))?\s*([ap])(?:\.?m\.?)?$", re.IGNORECASE
)
OCLOCK = re.compile(r"^(\d{1,2})\s*o\s*'?\s*clock\s*([ap])?\.?m?\.?$", re.IGNORECASE)
CLOCK_IN_DAYPART = re.compile(
    r"^(\d{1,2})(?:[.:](\d{2}))?(?::(\d{2}))?\s+(?:in\s+the|at)\s+"
    r"(morning|afternoon|evening|night)$",
    re.IGNORECASE,
)
BARE_HOUR = re.compile(r"^(\d{1,2})$")
WORD_NUMBER = re.compile(
    r"\b(twenty|thirty|forty|fifty|one|two|three|four|five|six|seven|eight|nine|ten"
    r"|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen)"
    r"(?:[\s-]+(one|two|three|four|five|six|seven|eight|nine))?\b",
    re.IGNORECASE,
)
WORD_NUMBERS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
    "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
}
TWELVE_NAMED = re.compile(
    r"^12(?::00)?\s+(noon|midday|midnight)$", re.IGNORECASE
)
CLOCK_PHRASE = re.compile(
    r"^(half|(?:a\s+)?quarter|(\d{1,2}))\s+(past|after|to)\s+(\d{1,2})(?::(\d{2}))?\s*([ap])?\.?m?\.?"
    r"(?:\s+(?:in\s+the|at)\s+(morning|afternoon|evening|night))?$",
    re.IGNORECASE,
)
CLOCK_PHRASE_NAMED = re.compile(
    r"^(half|(?:a\s+)?quarter|(\d{1,2}))\s+(past|after|to)\s+(noon|midday|midnight)$",
    re.IGNORECASE,
)
DAY_BOUNDARY = re.compile(r"^(start|end|middle)\s+of\s+(.+)$", re.IGNORECASE)
MIDDLE_PERIOD = re.compile(
    r"^middle\s+of\s+(?:(the|this|next|last)\s+)?([a-z]+)$", re.IGNORECASE
)
SIGNED_OFFSET = re.compile(
    r"^([+-])((?:\d+(?:\.\d+)?[a-z]+\s*)+)$", re.IGNORECASE
)
SIGNED_TOKEN = re.compile(r"(\d+(?:\.\d+)?)([a-z]+)", re.IGNORECASE)
NATURAL_PART = re.compile(
    r"(?:(\d+(?:\.\d+)?)\s*([a-z]+)|(an?|one)\s+([a-z]+))", re.IGNORECASE
)
NATURAL_PHRASES = (
    (
        re.compile(
            r"\b(\d+(?:\.\d+)?)\s+and\s+a\s+half\s+(hours?|minutes?|days?|weeks?|fortnights?)\b",
            re.IGNORECASE,
        ),
        r"\1.5 \2",
    ),
    (
        re.compile(
            r"\b(?:an?|one)\s+and\s+a\s+half\s+(hours?|minutes?|days?|weeks?|fortnights?)\b",
            re.IGNORECASE,
        ),
        r"1.5 \1",
    ),
    (
        re.compile(
            r"\b(?:an?|one)\s+(hours?|minutes?|days?|weeks?|fortnights?)\s+and\s+a\s+half\b",
            re.IGNORECASE,
        ),
        r"1.5 \1",
    ),
    (
        re.compile(
            r"\b(\d+)\s+(hours?|minutes?|days?|weeks?|fortnights?)\s+and\s+a\s+half\b",
            re.IGNORECASE,
        ),
        r"\1.5 \2",
    ),
    (
        re.compile(
            r"\b(?:an?\s+)?half\s+(?:an?\s+)?(hours?|minutes?|days?|weeks?|fortnights?)\b",
            re.IGNORECASE,
        ),
        r"0.5 \1",
    ),
    (
        re.compile(
            r"\b(?:a\s+)?couple\s+(?:of\s+)?(hours?|minutes?|days?|weeks?|fortnights?)\b",
            re.IGNORECASE,
        ),
        r"2 \1",
    ),
    (
        re.compile(
            r"\ba few\s+(hours?|minutes?|days?|weeks?|fortnights?)\b", re.IGNORECASE
        ),
        r"3 \1",
    ),
    (re.compile(r"\ban hour and a half\b", re.IGNORECASE), "90 minutes"),
    (re.compile(r"\b(?:one|1)\s+hours?\s+and\s+a\s+half\b", re.IGNORECASE), "90 minutes"),
    (re.compile(r"\b(?:one|1)\s+and\s+a\s+half\s+hours?\b", re.IGNORECASE), "90 minutes"),
    (re.compile(r"\b(?:three|3) quarters of an hour\b", re.IGNORECASE), "45 minutes"),
    (re.compile(r"\b(?:a )?quarter of an hour\b", re.IGNORECASE), "15 minutes"),
    (re.compile(r"\bhalf an hour\b", re.IGNORECASE), "30 minutes"),
    (re.compile(r"\ba half hour\b", re.IGNORECASE), "30 minutes"),
    (re.compile(r"\bhalf a day\b", re.IGNORECASE), "12 hours"),
)
NATURAL_FILLER = re.compile(r"^(?:\s*(?:,|and)?\s*)*$", re.IGNORECASE)
NATURAL_TAIL = re.compile(r"^[\s,]*$")
NATURAL_UNITS = {
    "s": 1, "sec": 1, "secs": 1, "second": 1, "seconds": 1,
    "m": 60, "min": 60, "mins": 60, "minute": 60, "minutes": 60,
    "h": 3600, "hr": 3600, "hrs": 3600, "hour": 3600, "hours": 3600,
    "d": 86400, "day": 86400, "days": 86400,
    "w": 604800, "week": 604800, "weeks": 604800,
    "fortnight": 1209600, "fortnights": 1209600,
}
DAY_KEYWORDS = {"today": 0, "tomorrow": 1, "yesterday": -1}
DAY_PHRASES = {
    "day after tomorrow": 2,
    "the day after tomorrow": 2,
    "day before yesterday": -2,
    "the day before yesterday": -2,
}
DAY_AFTER_BEFORE = re.compile(r"^(?:the\s+)?day\s+(after|before)\s+(.+)$", re.IGNORECASE)
NAMED_CLOCKS = {"noon": (12, 0, 0), "midday": (12, 0, 0), "midnight": (0, 0, 0)}
DAYPART_CLOCKS = {
    "dawn": (6, 0, 0),
    "lunchtime": (12, 0, 0),
    "lunch": (12, 0, 0),
    "dusk": (18, 0, 0),
    "morning": (9, 0, 0),
    "afternoon": (15, 0, 0),
    "evening": (19, 0, 0),
    "night": (22, 0, 0),
    "tonight": (21, 0, 0),
}
WEEKDAY_MODIFIERS = {"next", "last", "this"}
END_KEYWORDS = {
    "end of minute": "minute",
    "end of day": "day", "eod": "day",
    "end of week": "week", "eow": "week",
    "end of month": "month", "eom": "month",
    "end of quarter": "quarter", "eoq": "quarter",
    "end of year": "year", "eoy": "year",
    "end of hour": "hour", "eoh": "hour",
}
START_KEYWORDS = {"start of %s" % period: period for period in ALL_PERIODS}
START_KEYWORDS.update({"so%s" % period[0]: period for period in ALL_PERIODS})
END_KEYWORDS.update({"last day of %s" % period: period for period in PERIODS})
START_KEYWORDS.update({"first day of %s" % period: period for period in PERIODS})
SHIFTED_PERIOD = re.compile(
    r"^(?:(start|end) of |(first|last) day of )?"
    r"(next|last|this) (hour|day|week|month|quarter|year)$"
)
PERIOD_AFTER_NEXT = re.compile(
    r"^(?:(start|end) of |(first|last) day of )?"
    r"(hour|day|week|month|quarter|year) after next$"
)
MONTH_BOUNDARY = re.compile(
    r"^(end|start|last day|first day)\s+of\s+(?:the\s+)?([a-z]+)(?:\s+(\d{4}))?$",
    re.IGNORECASE,
)
YEAR_BOUNDARY = re.compile(
    r"^(end|start|last day|first day)\s+of\s+(?:the\s+)?(\d{4})$", re.IGNORECASE
)
ISO_DATE_SPACE = re.compile(r"^(\d{4}-\d{2}-\d{2}) (\d{1,2})(?=:|$)")
BASIC_ISO = re.compile(r"^(\d{4})(\d{2})(\d{2})(?:T(\d{2})(\d{2})?(\d{2})?)?([Zz])?$")
BASIC_ISO_MONTH = re.compile(r"^(\d{4})(\d{2})$")
MONTH_NAMES = {
    name: index
    for index, name in enumerate(
        (
            "january", "february", "march", "april", "may", "june",
            "july", "august", "september", "october", "november", "december",
        ),
        start=1,
    )
}
MONTH_NAMES.update({name[:3]: index for name, index in list(MONTH_NAMES.items())})
MONTH_NAMES["sept"] = 9
QUARTER_START_MONTHS = {1: 1, 2: 4, 3: 7, 4: 10}
QUARTER_ORDINALS = {"first": 1, "second": 2, "third": 3, "fourth": 4}
ORDINAL_WORDS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5}
WEEKDAY_OF_PERIOD = re.compile(
    r"(first|second|third|fourth|fifth|last|[1-5](?:st|nd|rd|th))\s+([a-z]+)\s+of\s+"
    r"(?:the\s+)?(?:(next|last|this)\s+)?(month|year|(\d{4}))",
    re.IGNORECASE,
)
RELATIVE_NAMED_DATE = re.compile(r"^(next|last)\s+(.+)$", re.IGNORECASE)
MONTH_MODIFIER = re.compile(r"^(next|last|this)\s+([a-z]+)$", re.IGNORECASE)
FRIDAY_THE_THIRTEENTH = re.compile(
    r"^(?:(next|last)\s+)?friday\s+the\s+13th$", re.IGNORECASE
)
RELATIVE_TARGET = re.compile(r"^(.+?)\s+(after|before|from)\s+(.+)$", re.IGNORECASE)
NAMED_DATE_YEAR = re.compile(
    r"^(?:the\s+)?(.+?)(?:\s+in)?\s+(\d{4})$", re.IGNORECASE
)
WEEKDAY_OF_MONTH = re.compile(
    r"^(?:the\s+)?(first|second|third|fourth|fifth|last|[1-5](?:st|nd|rd|th))\s+([a-z]+)\s+of\s+"
    r"(?:the\s+)?([a-z]+)(?:\s+(\d{4}))?$",
    re.IGNORECASE,
)
WEEKDAY_OF_WEEK = re.compile(
    r"^(?:the\s+)?([a-z]+)\s+(?:of\s+)?(next|last|this)\s+week$", re.IGNORECASE
)
WEEK_WITH_WEEKDAY = re.compile(
    r"^(next|last|this)\s+week(?:'s)?\s+([a-z]+)$", re.IGNORECASE
)
NAMED_DATES = {
    "christmas": (12, 25),
    "christmas day": (12, 25),
    "xmas": (12, 25),
    "new year": (1, 1),
    "new year's": (1, 1),
    "new years": (1, 1),
    "new year's day": (1, 1),
    "new years day": (1, 1),
    "halloween": (10, 31),
    "april fools": (4, 1),
    "april fools day": (4, 1),
    "pi day": (3, 14),
    "juneteenth": (6, 19),
    "boxing day": (12, 26),
    "leap day": (2, 29),
    "valentine's day": (2, 14),
    "valentines day": (2, 14),
    "valentine's": (2, 14),
    "valentines": (2, 14),
    "christmas eve": (12, 24),
    "xmas eve": (12, 24),
    "new year's eve": (12, 31),
    "new years eve": (12, 31),
    "nye": (12, 31),
    "independence day": (7, 4),
    "st patrick's day": (3, 17),
    "st patricks day": (3, 17),
    "saint patrick's day": (3, 17),
    "earth day": (4, 22),
    "cinco de mayo": (5, 5),
    "groundhog day": (2, 2),
    "guy fawkes day": (11, 5),
    "guy fawkes night": (11, 5),
    "bonfire night": (11, 5),
    "bastille day": (7, 14),
}
HOLIDAYS = {
    "thanksgiving": (11, 3, 4),
    "thanksgiving day": (11, 3, 4),
    "mother's day": (5, 6, 2),
    "mothers day": (5, 6, 2),
    "father's day": (6, 6, 3),
    "fathers day": (6, 6, 3),
    "labor day": (9, 0, 1),
    "labour day": (9, 0, 1),
    "memorial day": (5, 0, -1),
    "columbus day": (10, 0, 2),
    "indigenous peoples day": (10, 0, 2),
    "indigenous peoples' day": (10, 0, 2),
    "martin luther king day": (1, 0, 3),
    "martin luther king jr day": (1, 0, 3),
    "mlk day": (1, 0, 3),
    "presidents day": (2, 0, 3),
    "president's day": (2, 0, 3),
}
EASTER_OFFSETS = {
    "easter": 0,
    "easter sunday": 0,
    "easter day": 0,
    "easter monday": 1,
    "easter eve": -1,
    "good friday": -2,
    "holy saturday": -1,
    "palm sunday": -7,
    "maundy thursday": -3,
    "ash wednesday": -46,
    "ascension day": 39,
    "pentecost": 49,
    "whit sunday": 49,
}
MONTH_DAY = re.compile(
    r"^(?:the\s+)?(?:(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?([a-z]+)"
    r"|(?:the\s+)?([a-z]+)\s+(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)?)"
    r"(?:\s+(\d{4}))?$",
    re.IGNORECASE,
)
SPELLED_DAY_WORDS = {
    "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5,
    "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10,
    "eleventh": 11, "twelfth": 12, "thirteenth": 13, "fourteenth": 14,
    "fifteenth": 15, "sixteenth": 16, "seventeenth": 17, "eighteenth": 18,
    "nineteenth": 19, "twentieth": 20, "thirtieth": 30,
}
SPELLED_DAY_WORDS.update(
    {
        "twenty %s" % word: 20 + value
        for word, value in (
            ("first", 1), ("second", 2), ("third", 3), ("fourth", 4),
            ("fifth", 5), ("sixth", 6), ("seventh", 7), ("eighth", 8), ("ninth", 9),
        )
    }
)
SPELLED_DAY_WORDS["thirty first"] = 31
SPELLED_DAY_ALT = "|".join(
    word.replace(" ", r"[\s-]+")
    for word in sorted(SPELLED_DAY_WORDS, key=len, reverse=True)
)
SPELLED_DAY_MONTH = re.compile(
    r"^(?:the\s+)?(" + SPELLED_DAY_ALT + r")\s+of\s+([a-z]+)(?:\s+(\d{4}))?$",
    re.IGNORECASE,
)
ORDINAL_DAY = re.compile(r"^(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)$", re.IGNORECASE)
ORDINAL_SHIFT_MONTH = re.compile(
    r"^(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)\s+of\s+(?:the\s+)?(?:(next|last|this)\s+)?month$",
    re.IGNORECASE,
)
ORDINAL_SHIFT_MONTH_FIRST = re.compile(
    r"^(next|last|this)\s+month[:'s]*\s+(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)?$",
    re.IGNORECASE,
)
SPELLED_SHIFT_MONTH = re.compile(
    r"^(?:the\s+)?(" + SPELLED_DAY_ALT + r")\s+of\s+"
    r"(?:the\s+)?(?:(next|last|this)\s+)?month$",
    re.IGNORECASE,
)
SPELLED_SHIFT_MONTH_FIRST = re.compile(
    r"^(next|last|this)\s+month[:'s]*\s+(?:the\s+)?(" + SPELLED_DAY_ALT + r")$",
    re.IGNORECASE,
)
ISO_SHORT_OFFSET = re.compile(
    r"^(.+T\d{2}:\d{2}(?::\d{2})?(?:\.\d+)?)([+-])(\d{2})(\d{2})?$"
)


def extend_iso_offset(match: "re.Match[str]") -> str:
    base, sign, hours, minutes = match.groups()
    return "%s%s%s:%s" % (base, sign, hours, minutes or "00")


def join_iso_date_time(match: "re.Match[str]") -> str:
    return "%sT%02d" % (match.group(1), int(match.group(2)))


def midnight_of(base: datetime, days: int = 0) -> datetime:
    return base.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=days)


def ordinal_number(text: str) -> Optional[int]:
    lowered = text.lower()
    if lowered == "last":
        return -1
    if lowered in ORDINAL_WORDS:
        return ORDINAL_WORDS[lowered]
    match = re.fullmatch(r"([1-5])(?:st|nd|rd|th)", lowered)
    if match is not None:
        return int(match.group(1))
    return None


def weekday_index(text: str) -> Optional[int]:
    lowered = text.lower()
    index = WEEK_STARTS.get(lowered)
    if index is not None:
        return index
    if lowered.endswith("s"):
        return WEEK_STARTS.get(lowered[:-1])
    return None


def weekday_offset(base: datetime, text: str) -> Optional[int]:
    index = weekday_index(text)
    if index is None:
        return None
    return (index - base.weekday()) % 7


def shift_weekday(base: datetime, name: str, modifier: str) -> int:
    index = weekday_index(name)
    if index is None:
        raise ValueError("unknown weekday %r" % name)
    if modifier == "this":
        return index - base.weekday()
    if modifier == "next":
        ahead = (index - base.weekday()) % 7
        return ahead or 7
    behind = (base.weekday() - index) % 7
    return -(behind or 7)


def clock_phrase(text: str) -> Optional[Tuple[int, int, int]]:
    match = CLOCK_PHRASE.match(text)
    if match is not None:
        word = match.group(1).lower()
        amount = 30 if word == "half" else int(match.group(2) or 15)
        delta = -amount if match.group(3).lower() == "to" else amount
        hour = int(match.group(4))
        minute = int(match.group(5) or 0)
        marker = match.group(6)
        daypart = match.group(7)
        if not 1 <= hour <= 12 or minute > 59 or not 1 <= amount <= 59:
            return None
        if marker is not None:
            hour = hour % 12 + (12 if marker.lower() == "p" else 0)
        elif daypart is not None:
            daypart = daypart.lower()
            if hour == 12:
                hour = 0 if daypart in ("morning", "night") else 12
            elif daypart != "morning":
                hour += 12
        total = (hour * 60 + minute + delta) % (24 * 60)
        return (total // 60, total % 60, 0)
    match = CLOCK_PHRASE_NAMED.match(text)
    if match is None:
        return None
    word = match.group(1).lower()
    amount = 30 if word == "half" else int(match.group(2) or 15)
    delta = -amount if match.group(3).lower() == "to" else amount
    hour, minute, second = NAMED_CLOCKS[match.group(4).lower()]
    total = (hour * 60 + minute + delta) % (24 * 60)
    return (total // 60, total % 60, second)


def spell_numbers(text: str) -> str:
    def replace(match: "re.Match[str]") -> str:
        tens = WORD_NUMBERS[match.group(1).lower()]
        ones = match.group(2)
        if ones is not None:
            return str(tens + WORD_NUMBERS[ones.lower()])
        return str(tens)

    return WORD_NUMBER.sub(replace, text)


def parse_clock_time(text: str) -> Optional[Tuple[int, int, int]]:
    named = NAMED_CLOCKS.get(text.lower())
    if named is not None:
        return named
    text = spell_numbers(text)
    twelve_named = TWELVE_NAMED.match(text)
    if twelve_named is not None:
        return NAMED_CLOCKS[twelve_named.group(1).lower()]
    in_daypart = CLOCK_IN_DAYPART.match(text)
    if in_daypart is not None:
        hour = int(in_daypart.group(1))
        minute = int(in_daypart.group(2) or 0)
        second = int(in_daypart.group(3) or 0)
        if not 1 <= hour <= 12 or minute > 59 or second > 59:
            return None
        daypart = in_daypart.group(4).lower()
        if hour == 12:
            hour = 0 if daypart in ("morning", "night") else 12
        elif daypart != "morning":
            hour += 12
        return (hour, minute, second)
    oclock = OCLOCK.match(text)
    if oclock is not None:
        hour = int(oclock.group(1))
        if not 1 <= hour <= 12:
            return None
        marker = oclock.group(2)
        if marker is not None:
            hour = hour % 12 + (12 if marker.lower() == "p" else 0)
        return (hour, 0, 0)
    phrase = clock_phrase(text)
    if phrase is not None:
        return phrase
    bare = BARE_HOUR.match(text)
    if bare is not None:
        hour = int(bare.group(1))
        if not 0 <= hour <= 23:
            return None
        return (hour, 0, 0)
    twelve = TWELVE_HOUR.match(text)
    if twelve is not None:
        hour = int(twelve.group(1))
        minute = int(twelve.group(2) or 0)
        second = int(twelve.group(3) or 0)
        if not 1 <= hour <= 12 or minute > 59 or second > 59:
            return None
        hour = hour % 12 + (12 if twelve.group(4).lower() == "p" else 0)
        return (hour, minute, second)
    for pattern in CLOCK_FORMATS:
        try:
            clock = datetime.strptime(text, pattern)
        except ValueError:
            continue
        return (clock.hour, clock.minute, clock.second)
    return None


def parse_natural_offset(text: str) -> Optional[int]:
    value = spell_numbers(text.strip().lower())
    sign = 1
    explicit = None
    if value[:1] in ("+", "-"):
        explicit = -1 if value[0] == "-" else 1
        value = value[1:].strip()
        if value.startswith("in ") or re.search(r"\d\s+[smhdw](?:\s|$|,)", value):
            return None
    starts_ahead = value.startswith("in ") or value.endswith(" from now")
    if value.startswith("in "):
        value = value[3:].strip()
    if value.endswith(" from now"):
        value = value[: -len(" from now")].strip()
    if value.endswith(" ago"):
        if explicit is not None:
            return None
        value = value[: -len(" ago")].strip()
        sign = -1
    if starts_ahead and sign < 0:
        return None
    if explicit is not None:
        sign = explicit
    for pattern, replacement in NATURAL_PHRASES:
        value = pattern.sub(replacement, value)
    total = 0.0
    parts = 0
    end = 0
    for match in NATURAL_PART.finditer(value):
        if not NATURAL_FILLER.match(value[end : match.start()]):
            return None
        word = (match.group(2) or match.group(4)).lower()
        unit = NATURAL_UNITS.get(word)
        if unit is None:
            return None
        amount = match.group(1)
        total += (1.0 if amount is None else float(amount)) * unit
        parts += 1
        end = match.end()
    if not parts or not NATURAL_TAIL.match(value[end:]):
        return None
    return sign * round(total)


CALENDAR_TOKEN = re.compile(
    r"(\d+)\s*(months?|quarters?|years?)|(an?|one)\s+(months?|quarters?|years?)",
    re.IGNORECASE,
)


def parse_calendar_offset(text: str) -> Optional[int]:
    value = spell_numbers(text.strip().lower())
    sign = 1
    starts_ahead = value.startswith("in ") or value.endswith(" from now")
    if value.startswith("in "):
        value = value[3:].strip()
    if value.endswith(" from now"):
        value = value[: -len(" from now")].strip()
    if value.endswith(" ago"):
        value = value[: -len(" ago")].strip()
        sign = -1
    if starts_ahead and sign < 0:
        return None
    months = 0
    found = 0
    end = 0
    for match in CALENDAR_TOKEN.finditer(value):
        if not NATURAL_FILLER.match(value[end : match.start()]):
            return None
        amount = 1 if match.group(1) is None else int(match.group(1))
        unit = (match.group(2) or match.group(4)).lower()
        if unit.startswith("month"):
            months += amount
        elif unit.startswith("quarter"):
            months += amount * 3
        else:
            months += amount * 12
        found += 1
        end = match.end()
    if not found or not NATURAL_TAIL.match(value[end:]):
        return None
    return sign * months


def quarter_start(base: datetime, number: int, year: Optional[int] = None) -> datetime:
    month = QUARTER_START_MONTHS[number]
    moment = datetime(year if year is not None else base.year, month, 1)
    if year is None and moment.date() < base.date():
        moment = datetime(base.year + 1, month, 1)
    return moment


def shifted_month_day(base: datetime, day: int, shift: int) -> datetime:
    moment = shift_months(midnight_of(base), shift)
    last = calendar.monthrange(moment.year, moment.month)[1]
    if day > last:
        raise ValueError(
            "day %d does not exist in %s %d" % (day, moment.strftime("%B"), moment.year)
        )
    return datetime(moment.year, moment.month, day)


def shift_months(moment: datetime, months: int) -> datetime:
    index = moment.month - 1 + months
    year = moment.year + index // 12
    month = index % 12 + 1
    day = min(moment.day, calendar.monthrange(year, month)[1])
    return moment.replace(year=year, month=month, day=day)


def spelled_day_number(text: str) -> int:
    return SPELLED_DAY_WORDS[re.sub(r"[\s-]+", " ", text.lower())]


def weekday_in_relative_week(
    base: datetime, name: str, modifier: str, week_start: int = 0
) -> Optional[datetime]:
    index = weekday_index(name)
    if index is None:
        return None
    span = span_for("week", base, week_start)
    if modifier == "next":
        span = span_for("week", span.end, week_start)
    elif modifier == "last":
        span = span_for("week", span.start - timedelta(seconds=1), week_start)
    return span.start + timedelta(days=(index - week_start) % 7)


def weekday_in_month(
    year: int, month: int, weekday: int, occurrence: int
) -> Optional[datetime]:
    if occurrence < 0:
        last = datetime(year, month, calendar.monthrange(year, month)[1])
        return last - timedelta(days=(last.weekday() - weekday) % 7)
    day = 1 + (weekday - datetime(year, month, 1).weekday()) % 7
    day += 7 * (occurrence - 1)
    if day > calendar.monthrange(year, month)[1]:
        return None
    return datetime(year, month, day)


def next_month_day(
    base: datetime, month: int, day: int, year: Optional[int] = None
) -> datetime:
    if year is not None:
        try:
            return datetime(year, month, day)
        except ValueError:
            raise ValueError(
                "day %d does not exist in %s %d"
                % (day, calendar.month_name[month], year)
            ) from None
    for offset in range(9):
        try:
            moment = datetime(base.year + offset, month, day)
        except ValueError:
            continue
        if moment.date() >= base.date():
            return moment
    raise ValueError("day %d does not exist in %s" % (day, calendar.month_name[month]))


def parse_signed_offset(text: str, base: datetime) -> Optional[datetime]:
    compact = re.sub(
        r"(\d)\s+(?=(?:months?|mon|mo|quarters?|qtrs?|years?|yr|y|fortnights?)\b)",
        r"\1",
        text,
        flags=re.IGNORECASE,
    )
    match = SIGNED_OFFSET.match(compact)
    if match is None:
        return None
    sign = 1 if match.group(1) == "+" else -1
    seconds = 0.0
    months = 0
    for amount_text, unit in SIGNED_TOKEN.findall(match.group(2)):
        unit = unit.lower()
        factor = CALENDAR_UNITS.get(unit)
        if factor is not None:
            if "." in amount_text:
                raise ValueError("calendar offsets need whole months or years")
            months += sign * int(amount_text) * factor
            continue
        factor = RELATIVE_UNITS.get(unit)
        if factor is None:
            return None
        seconds += sign * float(amount_text) * factor
    moment = shift_months(base, months) if months else base
    return (moment + timedelta(seconds=seconds)).replace(microsecond=0)


def easter_sunday(year: int) -> datetime:
    a = year % 19
    b = year // 100
    c = year % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    ell = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * ell) // 451
    month = (h + ell - 7 * m + 114) // 31
    day = (h + ell - 7 * m + 114) % 31 + 1
    return datetime(year, month, day)


def parse_moment(
    text: str, now: Optional[datetime] = None, week_start: int = 0
) -> datetime:
    value = text.strip().rstrip(".")
    epoch = re.fullmatch(r"@(-?\d+(?:\.\d+)?)", value)
    if epoch is not None:
        seconds = float(epoch.group(1))
        if abs(seconds) >= 1e11:
            seconds /= 1000.0
        return datetime.fromtimestamp(seconds).replace(microsecond=0)
    for prefix in ("at ", "on "):
        if value.lower().startswith(prefix):
            value = value[len(prefix):].strip()
    base = now or datetime.now()
    if value.lower() in ("now", "right now"):
        return base.replace(microsecond=0)
    if value.lower() in ("24:00", "24:00:00"):
        return midnight_of(base, 1)
    if re.fullmatch(r"-?\d{10,}", value):
        seconds = float(value)
        if abs(seconds) >= 1e11:
            seconds /= 1000.0
        return datetime.fromtimestamp(seconds).replace(microsecond=0)
    clock_on_day = re.fullmatch(r"(.+?)\s+on\s+(.+)", value, re.IGNORECASE)
    if clock_on_day is not None:
        clock = parse_clock_time(clock_on_day.group(1))
        if clock is not None:
            day = parse_moment(clock_on_day.group(2), now=base, week_start=week_start)
            return day.replace(
                hour=clock[0], minute=clock[1], second=clock[2], microsecond=0
            )
    late_midnight = re.fullmatch(
        r"(.+?)\s+(?:at\s+)?24:00(?::00)?", value, re.IGNORECASE
    )
    if late_midnight is not None:
        return midnight_of(parse_moment(late_midnight.group(1).strip(), now=base), 1)
    parts = re.split(r"\s+at\s+", value, maxsplit=1, flags=re.IGNORECASE)
    if len(parts) == 2 and parts[1].strip() in ("24:00", "24:00:00"):
        return midnight_of(parse_moment(parts[0].strip(), now=base), 1)
    if len(parts) == 2 and parts[0].strip():
        clock = parse_clock_time(parts[1].strip())
        if clock is not None:
            day = parse_moment(parts[0].strip(), now=base, week_start=week_start)
            return day.replace(hour=clock[0], minute=clock[1], second=clock[2])
    signed = parse_signed_offset(value, base)
    if signed is not None:
        return signed
    natural = parse_natural_offset(value)
    if natural is not None:
        return (base + timedelta(seconds=natural)).replace(microsecond=0)
    calendar_offset = parse_calendar_offset(value)
    if calendar_offset is not None:
        return shift_months(base, calendar_offset).replace(microsecond=0)
    keyword = value.lower()
    if keyword == "now":
        return base.replace(microsecond=0)
    if keyword in DAY_KEYWORDS:
        return midnight_of(base, DAY_KEYWORDS[keyword])
    for phrase, days in DAY_PHRASES.items():
        if keyword == phrase:
            return midnight_of(base, days)
        if keyword.startswith(phrase + " "):
            rest = value[len(phrase) :].strip()
            if rest.lower().startswith("at "):
                rest = rest[3:].strip()
            clock = parse_clock_time(rest)
            if clock is None:
                raise ValueError("expected a clock time after %r" % phrase)
            day = midnight_of(base, days)
            return day.replace(hour=clock[0], minute=clock[1], second=clock[2])
    day_shift = DAY_AFTER_BEFORE.match(value)
    if day_shift is not None:
        anchor = parse_moment(day_shift.group(2).strip(), now=base)
        delta = 1 if day_shift.group(1).lower() == "after" else -1
        return anchor + timedelta(days=delta)
    if keyword in NAMED_CLOCKS:
        return midnight_of(base).replace(
            hour=NAMED_CLOCKS[keyword][0],
            minute=NAMED_CLOCKS[keyword][1],
            second=NAMED_CLOCKS[keyword][2],
        )
    if keyword in DAYPART_CLOCKS:
        return midnight_of(base).replace(
            hour=DAYPART_CLOCKS[keyword][0],
            minute=DAYPART_CLOCKS[keyword][1],
            second=DAYPART_CLOCKS[keyword][2],
        )
    if keyword.startswith("this ") and keyword[5:] in DAYPART_CLOCKS:
        hour, minute, second = DAYPART_CLOCKS[keyword[5:]]
        return midnight_of(base).replace(hour=hour, minute=minute, second=second)
    if keyword in ("weekend", "this weekend"):
        return midnight_of(base, (5 - base.weekday()) % 7)
    if keyword == "next weekend":
        return midnight_of(base, (5 - base.weekday()) % 7 + 7)
    if keyword == "last weekend":
        return midnight_of(base, (5 - base.weekday()) % 7 - 7)
    if keyword == "weekend after next":
        return midnight_of(base, (5 - base.weekday()) % 7 + 14)
    if keyword == "weekend before last":
        return midnight_of(base, (5 - base.weekday()) % 7 - 14)
    match = WEEKDAY_OF_WEEK.match(value)
    if match is not None:
        moment = weekday_in_relative_week(
            base, match.group(1), match.group(2).lower(), week_start
        )
        if moment is not None:
            return moment
    match = WEEK_WITH_WEEKDAY.match(value)
    if match is not None:
        moment = weekday_in_relative_week(
            base, match.group(2), match.group(1).lower(), week_start
        )
        if moment is not None:
            return moment
    ahead = weekday_offset(base, keyword)
    if ahead is not None:
        return midnight_of(base, ahead)
    ordinal_weekday = WEEKDAY_OF_PERIOD.fullmatch(value)
    if ordinal_weekday is not None:
        index = weekday_index(ordinal_weekday.group(2))
        if index is None:
            raise ValueError("unknown weekday %r" % ordinal_weekday.group(2))
        ordinal = ordinal_number(ordinal_weekday.group(1))
        modifier = (ordinal_weekday.group(3) or "this").lower()
        unit = ordinal_weekday.group(4).lower()
        shift = 1 if modifier == "next" else -1 if modifier == "last" else 0
        explicit_year = ordinal_weekday.group(5)
        if explicit_year is not None:
            year = int(explicit_year)
            month = 12 if ordinal == -1 else 1
        else:
            anchor = shift_months(base, shift * (12 if unit == "year" else 1))
            year = anchor.year
            if unit == "month":
                month = anchor.month
            else:
                month = 12 if ordinal == -1 else 1
        if ordinal == -1:
            last = datetime(year, month, calendar.monthrange(year, month)[1])
            return last - timedelta(days=(last.weekday() - index) % 7)
        day = 1 + (index - datetime(year, month, 1).weekday()) % 7
        day += 7 * (ordinal - 1)
        if day > calendar.monthrange(year, month)[1]:
            raise ValueError(
                "that weekday does not occur in %s %d"
                % (calendar.month_name[month], year)
            )
        return datetime(year, month, day)
    month_weekday = WEEKDAY_OF_MONTH.fullmatch(value)
    if month_weekday is not None:
        index = weekday_index(month_weekday.group(2))
        month = MONTH_NAMES.get(month_weekday.group(3).lower())
        if index is not None and month is not None:
            occurrence = ordinal_number(month_weekday.group(1))
            explicit_year = month_weekday.group(4)
            years = (
                [int(explicit_year)]
                if explicit_year is not None
                else [base.year + offset for offset in range(9)]
            )
            for year in years:
                moment = weekday_in_month(year, month, index, occurrence)
                if moment is not None and moment.date() >= base.date():
                    return moment
            raise ValueError(
                "that weekday does not occur in %s"
                % (
                    "%s %s" % (calendar.month_name[month], explicit_year)
                    if explicit_year is not None
                    else calendar.month_name[month]
                )
            )
    easter_offset = EASTER_OFFSETS.get(keyword)
    if easter_offset is not None:
        for offset in range(9):
            moment = easter_sunday(base.year + offset) + timedelta(
                days=easter_offset
            )
            if moment.date() >= base.date():
                return moment
        raise ValueError("no such date")
    named_year = NAMED_DATE_YEAR.fullmatch(keyword)
    if named_year is not None:
        name = named_year.group(1)
        year = int(named_year.group(2))
        if name in NAMED_DATES:
            month, day = NAMED_DATES[name]
            try:
                return datetime(year, month, day)
            except ValueError:
                raise ValueError("no such date") from None
        if name in HOLIDAYS:
            month, weekday, occurrence = HOLIDAYS[name]
            moment = weekday_in_month(year, month, weekday, occurrence)
            if moment is None:
                raise ValueError("no such date")
            return moment
        if name in EASTER_OFFSETS:
            return easter_sunday(year) + timedelta(days=EASTER_OFFSETS[name])
    relative_named = RELATIVE_NAMED_DATE.fullmatch(keyword)
    if relative_named is not None:
        modifier = relative_named.group(1)
        name = relative_named.group(2)
        direction = 1 if modifier == "next" else -1
        if name in NAMED_DATES:
            month, day = NAMED_DATES[name]
            for offset in range(9):
                try:
                    moment = datetime(base.year + direction * offset, month, day)
                except ValueError:
                    continue
                if direction * (moment.date() - base.date()).days > 0:
                    return moment
            raise ValueError("no such date")
        if name in HOLIDAYS:
            month, weekday, occurrence = HOLIDAYS[name]
            for offset in range(9):
                moment = weekday_in_month(
                    base.year + direction * offset, month, weekday, occurrence
                )
                if moment is not None and direction * (moment.date() - base.date()).days > 0:
                    return moment
            raise ValueError("no such date")
        if name in EASTER_OFFSETS:
            for offset in range(9):
                moment = easter_sunday(base.year + direction * offset) + timedelta(
                    days=EASTER_OFFSETS[name]
                )
                if direction * (moment.date() - base.date()).days > 0:
                    return moment
            raise ValueError("no such date")
    month_modifier = MONTH_MODIFIER.fullmatch(keyword)
    if month_modifier is not None:
        modifier, name = month_modifier.groups()
        month = MONTH_NAMES.get(name)
        if month is not None:
            if modifier == "this":
                year = base.year
            elif modifier == "next":
                year = base.year if month > base.month else base.year + 1
            else:
                year = base.year if month < base.month else base.year - 1
            return datetime(year, month, 1)
    thirteenth = FRIDAY_THE_THIRTEENTH.fullmatch(keyword)
    if thirteenth is not None:
        modifier = thirteenth.group(1)
        direction = -1 if modifier == "last" else 1
        year, month = base.year, base.month
        for _ in range(48):
            moment = datetime(year, month, 13)
            if moment.weekday() == 4:
                if modifier == "last":
                    if moment.date() < base.date():
                        return moment
                elif modifier == "next":
                    if moment.date() > base.date():
                        return moment
                elif moment.date() >= base.date():
                    return moment
            month += direction
            if month == 13:
                year, month = year + 1, 1
            elif month == 0:
                year, month = year - 1, 12
        raise ValueError("no such date")
    words = value.replace(",", " ").split()
    if len(words) >= 2:
        anchor_word = next(
            (
                word
                for word in words
                if word.lower() in DAY_KEYWORDS
                or weekday_index(word) is not None
            ),
            None,
        )
        if anchor_word is not None:
            lowered = anchor_word.lower()
            modifiers = [
                word.lower() for word in words if word.lower() in WEEKDAY_MODIFIERS
            ]
            clock_words = []
            for index, word in enumerate(words):
                if word.lower() in (lowered,) or word.lower() in WEEKDAY_MODIFIERS:
                    continue
                if word.lower() == "at":
                    following = words[index + 1].lower() if index + 1 < len(words) else ""
                    if following not in DAYPART_CLOCKS:
                        continue
                clock_words.append(word)
            clock = parse_clock_time(" ".join(clock_words)) if clock_words else None
            if clock is None:
                daypart = next(
                    (
                        DAYPART_CLOCKS[word.lower()]
                        for word in clock_words
                        if word.lower() in DAYPART_CLOCKS
                    ),
                    None,
                )
                plain_clock_words = [
                    word
                    for word in clock_words
                    if word.lower() not in DAYPART_CLOCKS and word.lower() != "at"
                ]
                if daypart is not None and plain_clock_words:
                    raise ValueError("expected one clock time next to %r" % anchor_word)
                clock = daypart
                if clock is None and plain_clock_words:
                    clock = parse_clock_time(" ".join(plain_clock_words))
                if plain_clock_words and clock is None:
                    raise ValueError("expected a clock time next to %r" % anchor_word)
            if lowered in DAY_KEYWORDS:
                days = DAY_KEYWORDS[lowered]
            else:
                days = weekday_offset(base, lowered)
                if modifiers:
                    days = shift_weekday(base, lowered, modifiers[-1])
            day = midnight_of(base, days)
            if clock is None:
                return day
            return day.replace(hour=clock[0], minute=clock[1], second=clock[2])
    month_day = MONTH_DAY.match(value)
    if month_day is not None:
        day_text = month_day.group(1) or month_day.group(4)
        month_text = (month_day.group(2) or month_day.group(3)).lower()
        month = MONTH_NAMES.get(month_text)
        if month is not None:
            year = int(month_day.group(5)) if month_day.group(5) is not None else None
            return next_month_day(base, month, int(day_text), year)
    spelled_day = SPELLED_DAY_MONTH.match(value)
    if spelled_day is not None:
        month = MONTH_NAMES.get(spelled_day.group(2).lower())
        if month is not None:
            year = int(spelled_day.group(3)) if spelled_day.group(3) is not None else None
            return next_month_day(base, month, spelled_day_number(spelled_day.group(1)), year)
    quarter = re.fullmatch(r"q([1-4])(?:\s+(\d{4}))?", keyword)
    if quarter is None:
        quarter = re.fullmatch(r"quarter\s+([1-4])(?:\s+(\d{4}))?", keyword)
    if quarter is None:
        ordinal_word = re.fullmatch(
            r"(first|second|third|fourth)\s+quarter(?:\s+(\d{4}))?", keyword
        )
        if ordinal_word is not None:
            quarter = ordinal_word
    if quarter is not None:
        number = int(QUARTER_ORDINALS.get(quarter.group(1), quarter.group(1)))
        year = int(quarter.group(2)) if quarter.group(2) else None
        return quarter_start(base, number, year)
    named = NAMED_DATES.get(keyword)
    if named is not None:
        for offset in range(9):
            try:
                moment = datetime(base.year + offset, *named)
            except ValueError:
                continue
            if moment.date() >= base.date():
                return moment
        raise ValueError("no such date")
    holiday = HOLIDAYS.get(keyword)
    if holiday is not None:
        month, weekday, occurrence = holiday
        for offset in range(9):
            moment = weekday_in_month(base.year + offset, month, weekday, occurrence)
            if moment is not None and moment.date() >= base.date():
                return moment
        raise ValueError("no such date")
    month = MONTH_NAMES.get(keyword)
    if month is not None:
        moment = datetime(base.year, month, 1)
        if moment.date() < base.date():
            moment = datetime(base.year + 1, month, 1)
        return moment
    shift_match = ORDINAL_SHIFT_MONTH.match(value)
    if shift_match is not None:
        day = int(shift_match.group(1))
        shift = {"next": 1, "last": -1, "this": 0}[(shift_match.group(2) or "this").lower()]
        return shifted_month_day(base, day, shift)
    shift_match = ORDINAL_SHIFT_MONTH_FIRST.match(value)
    if shift_match is not None:
        day = int(shift_match.group(2))
        shift = {"next": 1, "last": -1, "this": 0}[shift_match.group(1).lower()]
        return shifted_month_day(base, day, shift)
    shift_match = SPELLED_SHIFT_MONTH.match(value)
    if shift_match is not None:
        day = spelled_day_number(shift_match.group(1))
        shift = {"next": 1, "last": -1, "this": 0}[(shift_match.group(2) or "this").lower()]
        return shifted_month_day(base, day, shift)
    shift_match = SPELLED_SHIFT_MONTH_FIRST.match(value)
    if shift_match is not None:
        day = spelled_day_number(shift_match.group(2))
        shift = {"next": 1, "last": -1, "this": 0}[shift_match.group(1).lower()]
        return shifted_month_day(base, day, shift)
    ordinal = ORDINAL_DAY.match(value)
    if ordinal is not None:
        day = int(ordinal.group(1))
        year, month = base.year, base.month
        for _ in range(13):
            if day <= calendar.monthrange(year, month)[1]:
                moment = datetime(year, month, day)
                if moment.date() >= base.date():
                    return moment
            month += 1
            if month > 12:
                month, year = 1, year + 1
        raise ValueError("day %d does not exist" % day)
    unit = value[-1:].lower()
    if len(value) > 2 and value[0] in "+-" and unit in RELATIVE_UNITS:
        raise ValueError("relative offset needs a number directly followed by a unit, e.g. +90m")
    clock = parse_clock_time(value)
    if clock is not None:
        return base.replace(
            hour=clock[0],
            minute=clock[1],
            second=clock[2],
            microsecond=0,
        )
    week_clock = re.fullmatch(
        r"(\d{4})-[Ww](\d{1,2})(?:-(\d))?T(\d{1,2}):(\d{2})(?::(\d{2}))?", value
    )
    if week_clock is not None:
        year, week, weekday, hour, minute, second = week_clock.groups()
        return datetime.fromisocalendar(
            int(year), int(week), int(weekday or 1)
        ).replace(hour=int(hour), minute=int(minute), second=int(second or 0))
    iso_week = re.fullmatch(
        r"(?:iso\s+)?week\s+(\d{1,2})(?:\s+(?:of\s+)?(\d{4}))?",
        value,
        re.IGNORECASE,
    )
    if iso_week is not None:
        year = int(iso_week.group(2) or base.year)
        return datetime.fromisocalendar(year, int(iso_week.group(1)), 1)
    week_date = re.fullmatch(r"(\d{4})-W(\d{1,2})(?:-(\d))?", value, re.IGNORECASE)
    if week_date is not None:
        year, week, weekday = week_date.groups()
        return datetime.fromisocalendar(int(year), int(week), int(weekday or 1))
    partial = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", value)
    if partial is not None:
        year, month, day = (int(part) for part in partial.groups())
        return datetime(year, month, day)
    partial = re.match(r"^(\d{4})(?:-(\d{1,2}))?$", value)
    if partial is not None:
        year = int(partial.group(1))
        month = int(partial.group(2) or 1)
        if not 1 <= month <= 12:
            raise ValueError("month must be between 1 and 12")
        return datetime(year, month, 1)
    basic = BASIC_ISO.match(value)
    if basic is not None:
        year, month, day, hour, minute, second, zone = basic.groups()
        moment = datetime(
            int(year), int(month), int(day),
            int(hour or 0), int(minute or 0), int(second or 0),
        )
        if zone is not None:
            return moment.replace(tzinfo=timezone.utc).astimezone().replace(tzinfo=None)
        return moment
    basic = BASIC_ISO_MONTH.match(value)
    if basic is not None:
        return datetime(int(basic.group(1)), int(basic.group(2)), 1)
    dated_clock = re.match(r"^(\d{4}-\d{2}-\d{2}) (.+)$", value)
    if dated_clock is not None:
        clock = parse_clock_time(dated_clock.group(2))
        if clock is not None:
            return datetime.fromisoformat(dated_clock.group(1)).replace(
                hour=clock[0], minute=clock[1], second=clock[2]
            )
    iso = ISO_SHORT_OFFSET.sub(
        extend_iso_offset, ISO_DATE_SPACE.sub(join_iso_date_time, value)
    )
    if iso.endswith(("Z", "z")):
        moment = datetime.fromisoformat(iso[:-1]).replace(tzinfo=timezone.utc)
        return moment.astimezone().replace(tzinfo=None)
    moment = datetime.fromisoformat(iso)
    if moment.tzinfo is not None:
        moment = moment.astimezone().replace(tzinfo=None)
    return moment


def target_phrase(text: str) -> str:
    phrase = text.strip().lower()
    if phrase.startswith("the "):
        phrase = phrase[4:]
    if phrase.startswith("beginning of "):
        phrase = "start of " + phrase[len("beginning of ") :]
    return re.sub(r"\bof the\b", "of", phrase)


def shifted_period_target(
    phrase: str, now: datetime, week_start: int
) -> Optional[datetime]:
    match = PERIOD_AFTER_NEXT.match(phrase)
    if match is not None:
        boundary, day_boundary, period = match.groups()
        span = span_for(period, now, week_start)
        span = span_for(period, span.end, week_start)
        span = span_for(period, span.end, week_start)
        if boundary == "end" or day_boundary == "last":
            return span.end
        return span.start
    match = SHIFTED_PERIOD.match(phrase)
    if match is None:
        return None
    boundary, day_boundary, modifier, period = match.groups()
    span = span_for(period, now, week_start)
    if modifier == "next":
        span = span_for(period, span.end, week_start)
    elif modifier == "last":
        span = span_for(period, span.start - timedelta(seconds=1), week_start)
    if boundary == "end" or day_boundary == "last":
        return span.end
    return span.start


def parse_target(text: str, now: datetime, week_start: int = 0) -> datetime:
    parts = re.split(r"\s+at\s+", text.strip(), maxsplit=1, flags=re.IGNORECASE)
    if len(parts) == 2:
        clock = parse_clock_time(parts[1].strip())
        if clock is not None:
            base = parse_target(parts[0], now, week_start)
            return base.replace(hour=clock[0], minute=clock[1], second=clock[2])
    relative = RELATIVE_TARGET.match(text.strip())
    if relative is not None:
        offset = parse_natural_offset(relative.group(1).strip())
        if offset is not None:
            anchor = parse_target(relative.group(3).strip(), now, week_start)
            if relative.group(2).lower() == "before":
                return anchor - timedelta(seconds=offset)
            return anchor + timedelta(seconds=offset)
    phrase = target_phrase(text)
    shifted = shifted_period_target(phrase, now, week_start)
    if shifted is not None:
        return shifted
    month_boundary = MONTH_BOUNDARY.match(phrase)
    if month_boundary is not None:
        boundary, name, explicit_year = month_boundary.groups()
        month = MONTH_NAMES.get(name.lower())
        if month is not None:
            if explicit_year is not None:
                year = int(explicit_year)
            else:
                year = now.year if month >= now.month else now.year + 1
            start = datetime(year, month, 1)
            if boundary in ("end", "last day"):
                return shift_months(start, 1)
            return start
    year_boundary = YEAR_BOUNDARY.match(phrase)
    if year_boundary is not None:
        boundary, explicit_year = year_boundary.groups()
        year = int(explicit_year)
        if boundary in ("end", "last day"):
            return datetime(year + 1, 1, 1)
        return datetime(year, 1, 1)
    period = END_KEYWORDS.get(phrase)
    if period is not None:
        return span_for(period, now, week_start).end
    period = START_KEYWORDS.get(phrase)
    if period is not None:
        return span_for(period, now, week_start).start
    match = MIDDLE_PERIOD.match(phrase)
    if match is not None:
        modifier, name = match.groups()
        period = resolve_period(name)
        if period is not None:
            span = span_for(period, now, week_start)
            if modifier == "next":
                span = span_for(period, span.end, week_start)
            elif modifier == "last":
                span = span_for(period, span.start - timedelta(seconds=1), week_start)
            return span.start + (span.end - span.start) / 2
    match = DAY_BOUNDARY.match(phrase)
    if match is not None:
        modifier, name = match.groups()
        name = re.sub(r"^the\s+", "", name)
        offset = DAY_KEYWORDS.get(name, DAY_PHRASES.get(name))
        if offset is None and name.startswith("day "):
            name = name[4:].strip()
            offset = DAY_KEYWORDS.get(name, DAY_PHRASES.get(name))
        anchor = midnight_of(now, offset) if offset is not None else None
        if anchor is None:
            weekday = re.fullmatch(r"(?:(next|last|this)\s+)?([a-z]+)", name)
            if weekday is not None and weekday_index(weekday.group(2)) is not None:
                if weekday.group(1) is not None:
                    days = shift_weekday(now, weekday.group(2), weekday.group(1))
                else:
                    days = weekday_offset(now, weekday.group(2))
                anchor = midnight_of(now, days)
        if anchor is not None:
            span = span_for("day", anchor, week_start)
            if modifier == "start":
                return span.start
            if modifier == "end":
                return span.end
            return span.start + (span.end - span.start) / 2
    return parse_moment(phrase, now=now, week_start=week_start)


def supports_block_glyphs(stream) -> bool:
    encoding = getattr(stream, "encoding", None) or "utf-8"
    try:
        "\u2588".encode(encoding)
    except (LookupError, UnicodeEncodeError):
        return False
    return True


def resolve_period(name: str) -> Optional[str]:
    lowered = name.lower()
    if lowered in ALL_PERIODS:
        return lowered
    if lowered in PERIOD_ALIASES:
        return PERIOD_ALIASES[lowered]
    if lowered.endswith("s") and lowered[:-1] in ALL_PERIODS:
        return lowered[:-1]
    return None


def color_code(percent: float, warn: float = 50.0, crit: float = 80.0) -> str:
    if percent >= crit:
        return ANSI_RED
    if percent >= warn:
        return ANSI_YELLOW
    return ANSI_GREEN


def format_row(
    row: dict,
    width: int,
    plain: bool,
    bar_style: str = "unicode",
    precision: int = 1,
    partial: bool = False,
    color: bool = False,
    warn: float = 50.0,
    crit: float = 80.0,
) -> str:
    percent = "%.*f%%" % (precision, row["percent"])
    percent_field = "%*s" % (precision + 5, percent)
    if color:
        percent_field = color_code(row["percent"], warn, crit) + percent_field + ANSI_RESET
    if plain:
        return "%-7s %s  %s left" % (
            row["period"],
            percent_field,
            row["remaining"],
        )
    bar = render_bar(row["fraction"], width, bar_style, partial)
    if color:
        bar = color_code(row["percent"], warn, crit) + bar + ANSI_RESET
    return "%-7s [%s] %s  %s left" % (
        row["period"],
        bar,
        percent_field,
        row["remaining"],
    )


class _HelpFormatter(argparse.HelpFormatter):
    def _format_action_invocation(self, action):
        if not action.option_strings:
            return super()._format_action_invocation(action)
        joined = ", ".join(action.option_strings)
        if action.nargs == 0:
            return joined
        default = self._get_default_metavar_for_optional(action)
        return "%s %s" % (joined, self._format_args(action, default))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="timeleft",
        description="Show how much of the day, week, month, quarter or year is left.",
        formatter_class=_HelpFormatter,
    )
    parser.add_argument(
        "periods",
        nargs="*",
        metavar="PERIOD",
        help="one of %s, its first letter or its plural (default: %s)"
        % (", ".join(ALL_PERIODS), ", ".join(PERIODS)),
    )
    parser.add_argument(
        "--at",
        metavar="WHEN",
        help=(
            "ISO 8601 moment, a clock time such as 15:30, a day part such as "
            "\"tomorrow morning\", an offset such as +2h30m or +2mo, one of "
            "now, today, tomorrow, yesterday, noon, midnight, a weekday name "
            "such as friday, a period boundary such as \"end of week\" or "
            "\"first day of next month\", or any of those followed by a clock "
            "time such as \"tomorrow 09:00\""
        ),
    )
    parser.add_argument(
        "-j",
        "--json",
        action="store_true",
        help="print JSON instead of a table",
    )
    parser.add_argument(
        "-p",
        "--plain",
        action="store_true",
        help="omit the progress bar",
    )
    parser.add_argument(
        "-a",
        "--ascii",
        action="store_true",
        help="draw the bar with ASCII characters (# and -)",
    )
    parser.add_argument(
        "--partial",
        action="store_true",
        help="draw the last bar cell as a partial block for a smoother bar",
    )
    parser.add_argument(
        "-b",
        "--bar-style",
        choices=tuple(BAR_STYLES),
        default=None,
        metavar="STYLE",
        help="bar characters: %s (default: unicode)" % ", ".join(BAR_STYLES),
    )
    value_output = parser.add_mutually_exclusive_group()
    value_output.add_argument(
        "-c",
        "--countdown",
        action="store_true",
        help="print only the time left, one period per line",
    )
    value_output.add_argument(
        "-P",
        "--percent",
        action="store_true",
        help="print only the percentage, one period per line",
    )
    value_output.add_argument(
        "--percent-left",
        action="store_true",
        help="print only the percentage still ahead, one period per line",
    )
    value_output.add_argument(
        "--seconds-left",
        action="store_true",
        help="print only the remaining seconds, one period per line",
    )
    value_output.add_argument(
        "--seconds-elapsed",
        action="store_true",
        help="print only the elapsed seconds, one period per line",
    )
    value_output.add_argument(
        "-f",
        "--fraction",
        action="store_true",
        help="print only the elapsed share from 0 to 1, one period per line",
    )
    value_output.add_argument(
        "-e",
        "--elapsed",
        action="store_true",
        help="print only the time already spent, one period per line",
    )
    value_output.add_argument(
        "-t",
        "--total",
        action="store_true",
        help="print only the total length of each period, one period per line",
    )
    value_output.add_argument(
        "--start",
        action="store_true",
        help="print only the moment each period starts, one period per line",
    )
    value_output.add_argument(
        "--end",
        action="store_true",
        help="print only the moment each period ends, one period per line",
    )
    value_output.add_argument(
        "-F",
        "--format",
        metavar="TEMPLATE",
        help=(
            "print each period through TEMPLATE, e.g. "
            "'{period}: {remaining} left ({percent}%%)'"
        ),
    )
    value_output.add_argument(
        "-u",
        "--until",
        metavar="WHEN",
        help=(
            "print only the time left until WHEN, in the same formats as --at "
            "plus end of day/week/month/quarter/year (eod, eow, ...)"
        ),
    )
    value_output.add_argument(
        "-s",
        "--since",
        metavar="WHEN",
        help=(
            "print only the time elapsed since WHEN, in the same formats as "
            "--until"
        ),
    )
    parser.add_argument(
        "-l",
        "--labels",
        action="store_true",
        help="prefix each value-only line with its period name",
    )
    parser.add_argument(
        "-n",
        "--no-color",
        action="store_true",
        help="never color the output (same as --color never)",
    )
    parser.add_argument(
        "--color",
        choices=("auto", "always", "never"),
        default="auto",
        help="color the bar and percentage by elapsed share (default: auto)",
    )
    parser.add_argument(
        "--warn",
        type=float,
        metavar="PERCENT",
        default=50.0,
        help="percent elapsed at which the color turns yellow (default: 50)",
    )
    parser.add_argument(
        "--crit",
        type=float,
        metavar="PERCENT",
        default=80.0,
        help="percent elapsed at which the color turns red (default: 80)",
    )
    parser.add_argument(
        "--precision",
        type=int,
        default=1,
        metavar="N",
        help="decimal places in percentages, 0 to 6 (default: 1)",
    )
    parser.add_argument(
        "-w",
        "--width",
        type=parse_width,
        default=DEFAULT_WIDTH,
        metavar="N|auto",
        help="bar width in characters or auto for the terminal width (default: %d)"
        % DEFAULT_WIDTH,
    )
    parser.add_argument(
        "--week-start",
        type=str.lower,
        choices={**WEEK_STARTS, **WEEK_START_NUMBERS},
        default="monday",
        metavar="DAY",
        help="first day of the week as a weekday name, its first three letters or 1-7 for Monday-Sunday (default: monday)",
    )
    parser.add_argument(
        "--watch",
        type=parse_watch,
        metavar="INTERVAL",
        help="redraw every INTERVAL until interrupted, e.g. 5, 30s, 2m or 1m30s",
    )
    parser.add_argument(
        "--count",
        type=int,
        metavar="N",
        help="stop --watch after N redraws",
    )
    parser.add_argument(
        "-V",
        "--version",
        action="version",
        version="timeleft %s" % __version__,
    )
    return parser


def parse_watch(value: str) -> float:
    text = value.strip().lower()
    if re.fullmatch(r"\d+(?:\.\d+)?", text):
        return float(text)
    total = 0.0
    position = 0
    for match in WATCH_PART.finditer(text):
        if text[position:match.start()].strip():
            break
        total += float(match.group(1)) * WATCH_UNITS[match.group(2)]
        position = match.end()
    if position == 0 or position != len(text):
        raise argparse.ArgumentTypeError(
            "expected seconds such as 30, 30s, 2m or 1m30s"
        )
    return total


def parse_width(value: str):
    if value.strip().lower() == "auto":
        return "auto"
    try:
        return int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(
            "expected a whole number of characters or 'auto'"
        ) from None


def auto_width(columns: int, precision: int) -> int:
    return max(1, columns - ROW_FIXED_WIDTH - precision)


def resolve_width(value, precision: int) -> int:
    if value != "auto":
        return value
    if not sys.stdout.isatty():
        return DEFAULT_WIDTH
    columns = shutil.get_terminal_size((DEFAULT_WIDTH, 24)).columns
    return auto_width(columns, precision)


def parse_reason(error: ValueError, fallback: str) -> str:
    reason = str(error).strip()
    if not reason or reason.startswith("Invalid isoformat string"):
        return fallback
    return reason


def template_values(row, precision: int):
    return {
        "period": row["period"],
        "start": row["start"],
        "end": row["end"],
        "total_seconds": "%d" % row["total_seconds"],
        "total": row["total"],
        "fraction": "%.6f" % row["fraction"],
        "percent": "%.*f" % (precision, row["percent"]),
        "percent_left": "%.*f" % (precision, row["percent_left"]),
        "elapsed_seconds": "%d" % row["elapsed_seconds"],
        "elapsed": row["elapsed"],
        "remaining_seconds": "%d" % row["remaining_seconds"],
        "remaining": row["remaining"],
    }


def render_template(template: str, row, precision: int) -> str:
    return template.format_map(template_values(row, precision))


def check_template(template: str) -> None:
    if not template:
        raise ValueError("template must not be empty")
    try:
        parsed = list(string.Formatter().parse(template))
    except ValueError as exc:
        raise ValueError("malformed template %r: %s" % (template, exc)) from None
    for _, name, _spec, _conversion in parsed:
        if name is None:
            continue
        if not name:
            raise ValueError("empty placeholder {} (use {{}} for a literal brace)")
        if name not in FORMAT_PLACEHOLDERS:
            raise ValueError(
                "unknown placeholder {%s} (choose from %s)"
                % (name, ", ".join("{%s}" % field for field in FORMAT_PLACEHOLDERS))
            )


def validate_template(template: str, precision: int) -> None:
    check_template(template)
    sample = {
        "period": "day",
        "start": "2026-11-09T00:00:00",
        "end": "2026-11-10T00:00:00",
        "total_seconds": 86400,
        "total": "1d 00h",
        "fraction": 0.5,
        "percent": 50.0,
        "percent_left": 50.0,
        "elapsed_seconds": 43200,
        "elapsed": "12h 00m",
        "remaining_seconds": 43200,
        "remaining": "12h 00m",
    }
    try:
        render_template(template, sample, precision)
    except (KeyError, IndexError, ValueError) as exc:
        raise ValueError("invalid template %r: %s" % (template, exc)) from None


def emit_report(
    args: argparse.Namespace,
    periods: List[str],
    week_start: int,
    now: datetime,
    parser: argparse.ArgumentParser,
) -> int:
    if args.since is not None:
        try:
            target = parse_target(args.since, now, week_start)
        except ValueError as exc:
            parser.error(
                "--since could not parse %r: %s"
                % (
                    args.since,
                    parse_reason(exc, "expected the same formats as --at"),
                )
            )
        elapsed = max(0.0, (now - target).total_seconds())
        if args.json:
            json.dump(
                {
                    "now": now.isoformat(),
                    "since": target.isoformat(),
                    "elapsed_seconds": round(elapsed),
                    "elapsed": format_duration(elapsed),
                },
                sys.stdout,
                indent=2,
            )
            sys.stdout.write("\n")
            return 0
        print(format_duration(elapsed))
        return 0

    if args.until is not None:
        try:
            target = parse_target(args.until, now, week_start)
        except ValueError as exc:
            parser.error(
                "--until could not parse %r: %s"
                % (
                    args.until,
                    parse_reason(exc, "expected the same formats as --at"),
                )
            )
        remaining = max(0.0, (target - now).total_seconds())
        if args.json:
            json.dump(
                {
                    "now": now.isoformat(),
                    "until": target.isoformat(),
                    "remaining_seconds": round(remaining),
                    "remaining": format_duration(remaining),
                },
                sys.stdout,
                indent=2,
            )
            sys.stdout.write("\n")
            return 0
        print(format_duration(remaining))
        return 0

    rows = build_report(
        periods, now, week_start=week_start, precision=args.precision
    )

    if args.json:
        json.dump({"now": now.isoformat(), "periods": rows}, sys.stdout, indent=2)
        sys.stdout.write("\n")
        return 0

    if args.format is not None:
        for row in rows:
            try:
                print(render_template(args.format, row, args.precision))
            except (KeyError, IndexError, ValueError) as exc:
                parser.error(
                    "--format: template %r could not be rendered: %s"
                    % (args.format, exc)
                )
        return 0

    if (
        args.countdown
        or args.percent
        or args.percent_left
        or args.fraction
        or args.elapsed
        or args.seconds_left
        or args.seconds_elapsed
        or args.total
        or args.start
        or args.end
    ):
        for row in rows:
            if args.countdown:
                value = row["remaining"]
            elif args.percent:
                value = "%.*f%%" % (args.precision, row["percent"])
            elif args.percent_left:
                value = "%.*f%%" % (args.precision, 100.0 - row["percent"])
            elif args.seconds_left:
                value = "%d" % row["remaining_seconds"]
            elif args.seconds_elapsed:
                value = "%d" % row["elapsed_seconds"]
            elif args.fraction:
                value = "%.6f" % row["fraction"]
            elif args.total:
                value = row["total"]
            elif args.start:
                value = row["start"]
            elif args.end:
                value = row["end"]
            else:
                value = row["elapsed"]
            print("%s %s" % (row["period"], value) if args.labels else value)
        return 0

    bar_style = args.bar_style or (
        "ascii" if args.ascii or not supports_block_glyphs(sys.stdout) else "unicode"
    )
    color = (args.color == "always" and not args.no_color) or (
        args.color == "auto" and not args.no_color
        and sys.stdout.isatty()
        and os.environ.get("TERM") != "dumb"
        and not os.environ.get("NO_COLOR")
    )
    for row in rows:
        print(
            format_row(
                row,
                args.width,
                args.plain,
                bar_style,
                precision=args.precision,
                partial=args.partial,
                color=color,
                warn=args.warn,
                crit=args.crit,
            )
        )
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    args.width = resolve_width(args.width, args.precision)
    if args.width < 1:
        parser.error("--width must be at least 1")
    if not 0 <= args.precision <= 6:
        parser.error("--precision must be between 0 and 6")
    if args.format is not None and not args.json:
        if args.labels:
            parser.error(
                "--labels cannot be combined with --format "
                "(use {period} in the template)"
            )
        try:
            validate_template(args.format, args.precision)
        except ValueError as exc:
            parser.error("--format: %s" % exc)
    if args.watch is not None:
        if not math.isfinite(args.watch) or args.watch <= 0:
            parser.error("--watch must be a positive number of seconds")
        if args.watch > MAX_WATCH_SECONDS:
            parser.error("--watch must be at most %d seconds" % MAX_WATCH_SECONDS)
    if args.watch is not None and args.json:
        parser.error("--watch cannot be combined with --json")
    if args.count is not None:
        if args.watch is None:
            parser.error("--count only works with --watch")
        if args.count < 1:
            parser.error("--count must be at least 1")
    if args.bar_style is not None and args.ascii:
        parser.error("--bar-style cannot be combined with --ascii")
    if args.partial and args.ascii:
        parser.error("--partial cannot be combined with --ascii")
    if args.partial and args.bar_style not in (None, "unicode"):
        parser.error("--partial needs the unicode bar")
    if not 0.0 <= args.warn < args.crit <= 100.0:
        parser.error("--warn and --crit need 0 <= warn < crit <= 100")

    week_start = WEEK_START_CHOICES[args.week_start]
    selected = args.periods or list(PERIODS)
    periods: List[str] = []
    for group in selected:
        for name in group.split(","):
            name = name.strip()
            period = resolve_period(name) if name else None
            if period is None:
                parser.error(
                    "invalid period %r (choose from %s)" % (name, PERIOD_CHOICES)
                )
            if period not in periods:
                periods.append(period)

    anchor = None
    if args.at is not None:
        try:
            anchor = parse_target(args.at, datetime.now(), week_start)
        except ValueError as exc:
            parser.error(
                "--at could not parse %r: %s"
                % (
                    args.at,
                    parse_reason(
                        exc,
                        "expected an ISO timestamp, a clock time, a day name, "
                        "or an offset like +90m",
                    ),
                )
            )

    def current_moment() -> datetime:
        return anchor if anchor is not None else datetime.now().replace(microsecond=0)

    try:
        if args.watch is not None:
            frames = 0
            try:
                while True:
                    if not args.json and sys.stdout.isatty():
                        sys.stdout.write("\033[H\033[J")
                    emit_report(args, periods, week_start, current_moment(), parser)
                    sys.stdout.flush()
                    frames += 1
                    if args.count is not None and frames >= args.count:
                        return 0
                    time.sleep(args.watch)
            except KeyboardInterrupt:
                return 0

        return emit_report(args, periods, week_start, current_moment(), parser)
    except BrokenPipeError:
        silence_broken_pipe()
        return 0


def silence_broken_pipe() -> None:
    try:
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())
        os.close(devnull)
    except (OSError, ValueError):
        pass
