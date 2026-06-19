"""
scripture_parser.py
-------------------
Converts spoken/transcribed text into formatted Bible scripture references.
e.g., "John chapter three verse sixteen" -> "John 3:16"
"""

import re
from typing import Optional

# ---------------------------------------------------------------------------
# Number word mappings
# ---------------------------------------------------------------------------

ONES = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19,
}

TENS = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}

ORDINALS = {
    "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5,
    "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10,
    "eleventh": 11, "twelfth": 12, "thirteenth": 13, "fourteenth": 14,
    "fifteenth": 15, "sixteenth": 16, "seventeenth": 17, "eighteenth": 18,
    "nineteenth": 19, "twentieth": 20, "thirtieth": 30, "fortieth": 40,
    "fiftieth": 50, "sixtieth": 60, "seventieth": 70, "eightieth": 80,
    "ninetieth": 90,
}

def words_to_int(text: str) -> Optional[int]:
    """
    Convert a number-word phrase to an integer.
    Handles: "three", "twenty five", "one hundred and fifty", etc.
    Returns None if conversion fails.
    """
    text = text.strip().lower()

    # Plain digit string
    if text.isdigit():
        return int(text)

    # Check ordinals first
    if text in ORDINALS:
        return ORDINALS[text]

    total = 0
    current = 0
    words = text.replace("-", " ").replace(" and ", " ").split()

    for word in words:
        if word in ONES:
            current += ONES[word]
        elif word in TENS:
            current += TENS[word]
        elif word in ORDINALS:
            current += ORDINALS[word]
        elif word == "hundred":
            current = current * 100 if current else 100
        elif word == "thousand":
            total += (current or 1) * 1000
            current = 0
        elif word.isdigit():
            current += int(word)
        else:
            return None  # Unrecognised token

    return total + current if (total + current) > 0 else None


# ---------------------------------------------------------------------------
# Bible book definitions
# ---------------------------------------------------------------------------

# Each entry: (canonical_name, [spoken variants...])
# Variants are matched case-insensitively. Order matters for ambiguous prefixes.
BIBLE_BOOKS = [
    # Old Testament
    ("Genesis",          ["genesis", "gen"]),
    ("Exodus",           ["exodus", "exo", "exod"]),
    ("Leviticus",        ["leviticus", "lev", "levit"]),
    ("Numbers",          ["numbers", "num", "numb"]),
    ("Deuteronomy",      ["deuteronomy", "deut", "deu"]),
    ("Joshua",           ["joshua", "josh"]),
    ("Judges",           ["judges", "judg"]),
    ("Ruth",             ["ruth"]),
    ("1 Samuel",         ["first samuel", "1st samuel", "1 samuel", "one samuel"]),
    ("2 Samuel",         ["second samuel", "2nd samuel", "2 samuel", "two samuel"]),
    ("1 Kings",          ["first kings", "1st kings", "1 kings", "one kings"]),
    ("2 Kings",          ["second kings", "2nd kings", "2 kings", "two kings"]),
    ("1 Chronicles",     ["first chronicles", "1st chronicles", "1 chronicles", "one chronicles"]),
    ("2 Chronicles",     ["second chronicles", "2nd chronicles", "2 chronicles", "two chronicles"]),
    ("Ezra",             ["ezra"]),
    ("Nehemiah",         ["nehemiah", "neh"]),
    ("Esther",           ["esther", "esth"]),
    ("Job",              ["job"]),
    ("Psalms",           ["psalms", "psalm", "psa", "ps"]),
    ("Proverbs",         ["proverbs", "prov", "pro"]),
    ("Ecclesiastes",     ["ecclesiastes", "eccl", "ecc"]),
    ("Song of Solomon",  ["song of solomon", "song of songs", "song", "sos", "canticles"]),
    ("Isaiah",           ["isaiah", "isa"]),
    ("Jeremiah",         ["jeremiah", "jer"]),
    ("Lamentations",     ["lamentations", "lam"]),
    ("Ezekiel",          ["ezekiel", "ezek", "eze"]),
    ("Daniel",           ["daniel", "dan"]),
    ("Hosea",            ["hosea", "hos"]),
    ("Joel",             ["joel"]),
    ("Amos",             ["amos"]),
    ("Obadiah",          ["obadiah", "obad"]),
    ("Jonah",            ["jonah", "jon"]),
    ("Micah",            ["micah", "mic"]),
    ("Nahum",            ["nahum", "nah"]),
    ("Habakkuk",         ["habakkuk", "hab"]),
    ("Zephaniah",        ["zephaniah", "zeph", "zep"]),
    ("Haggai",           ["haggai", "hag"]),
    ("Zechariah",        ["zechariah", "zech", "zec"]),
    ("Malachi",          ["malachi", "mal"]),
    # New Testament
    ("Matthew",          ["matthew", "matt", "mat"]),
    ("Mark",             ["mark", "mrk"]),
    ("Luke",             ["luke", "luk"]),
    ("John",             ["john", "joh", "jn"]),
    ("Acts",             ["acts", "act"]),
    ("Romans",           ["romans", "rom"]),
    ("1 Corinthians",    ["first corinthians", "1st corinthians", "1 corinthians", "one corinthians"]),
    ("2 Corinthians",    ["second corinthians", "2nd corinthians", "2 corinthians", "two corinthians"]),
    ("Galatians",        ["galatians", "gal"]),
    ("Ephesians",        ["ephesians", "eph"]),
    ("Philippians",      ["philippians", "phil"]),
    ("Colossians",       ["colossians", "col"]),
    ("1 Thessalonians",  ["first thessalonians", "1st thessalonians", "1 thessalonians", "one thessalonians"]),
    ("2 Thessalonians",  ["second thessalonians", "2nd thessalonians", "2 thessalonians", "two thessalonians"]),
    ("1 Timothy",        ["first timothy", "1st timothy", "1 timothy", "one timothy"]),
    ("2 Timothy",        ["second timothy", "2nd timothy", "2 timothy", "two timothy"]),
    ("Titus",            ["titus", "tit"]),
    ("Philemon",         ["philemon", "phlm"]),
    ("Hebrews",          ["hebrews", "heb"]),
    ("James",            ["james", "jas"]),
    ("1 Peter",          ["first peter", "1st peter", "1 peter", "one peter"]),
    ("2 Peter",          ["second peter", "2nd peter", "2 peter", "two peter"]),
    ("1 John",           ["first john", "1st john", "1 john", "one john"]),
    ("2 John",           ["second john", "2nd john", "2 john", "two john"]),
    ("3 John",           ["third john", "3rd john", "3 john", "three john"]),
    ("Jude",             ["jude"]),
    ("Revelation",       ["revelation", "revelations", "rev"]),
]

# Build a flat lookup: variant_lower -> canonical_name
_BOOK_LOOKUP: dict[str, str] = {}
for _canonical, _variants in BIBLE_BOOKS:
    for _v in _variants:
        _BOOK_LOOKUP[_v.lower()] = _canonical

# Sorted variants longest-first so greedy matching works correctly
_SORTED_VARIANTS = sorted(_BOOK_LOOKUP.keys(), key=len, reverse=True)


# ---------------------------------------------------------------------------
# Core parsing
# ---------------------------------------------------------------------------

# Number words pattern (ones + tens + ordinals + digits)
_ALL_NUM_WORDS = (
    list(ORDINALS.keys()) + list(ONES.keys()) + list(TENS.keys()) +
    ["hundred", "thousand", "and", r"\d+"]
)
_NUM_PATTERN = r"(?:" + "|".join(_ALL_NUM_WORDS) + r")(?:[\s\-](?:" + "|".join(_ALL_NUM_WORDS) + r"))*"

# Noise filler words between book and chapter/verse
_FILLER = r"(?:\s+(?:chapter|verse|verses|colon|ch|v|ver|the|of|at|in|from))*\s+"


def _extract_all_numbers(text: str) -> list:
    """
    Extract all numeric values from `text` using maximal-munch on number words.
    Returns a list of integers in left-to-right order.

    E.g. "three sixteen" → could be ambiguous, but "three" then "sixteen" = [3, 16]
    because we consume the longest matching number-word span at each position.
    """
    results = []
    words = text.strip().lower().replace("-", " ").split()
    i = 0
    while i < len(words):
        # Try spans of decreasing length from current position
        found = False
        for length in range(min(8, len(words) - i), 0, -1):
            span = " ".join(words[i:i + length])
            # Skip pure filler words
            if span in {"and", "to", "through", "chapter", "ch", "verse", "ver", "v",
                        "the", "of", "at", "in", "from", "colon"}:
                break
            val = words_to_int(span)
            if val is not None and val > 0:
                results.append(val)
                i += length
                found = True
                break
        if not found:
            i += 1
    return results


def _extract_number(text: str) -> Optional[int]:
    """Try to pull the first numeric reference from a short phrase."""
    text = text.strip()
    # Leading digits
    m = re.match(r"^(\d+)", text)
    if m:
        return int(m.group(1))
    return words_to_int(text)


def parse_scripture(text: str) -> Optional[str]:
    """
    Main entry point. Given a raw transcription string, return a formatted
    scripture reference like "John 3:16" or None if nothing is found.

    Handles patterns such as:
      - "John chapter three verse sixteen"
      - "First Corinthians thirteen one"
      - "Romans 8 28"
      - "Psalm 23:1"
      - "Genesis chapter one verse one to three"  (returns first verse only)
    """
    original = text
    text_lower = text.lower().strip()

    # ---- 1. Identify book name ------------------------------------------------
    book_canonical = None
    remainder = text_lower

    for variant in _SORTED_VARIANTS:
        if variant in text_lower:
            idx = text_lower.index(variant)
            book_canonical = _BOOK_LOOKUP[variant]
            remainder = text_lower[idx + len(variant):]
            break

    if not book_canonical:
        return None

    # ---- 2. Clean up the remainder after book name ----------------------------
    # Remove filler words at the start
    remainder = re.sub(
        r"^\s*(?:chapter|ch|verse|ver|v|colon|the|of|at|in|from|says?|,|:|-)*\s*",
        " ", remainder
    ).strip()

    # ---- 3. Extract chapter and verse numbers ---------------------------------
    # Try to find two numeric tokens (chapter then verse)
    # Pattern: <number-phrase> [filler] <number-phrase>
    chapter: Optional[int] = None
    verse: Optional[int] = None

    # ---- Strategy A: direct digit patterns ("3:16", "3 16") -----------------
    direct = re.search(r"\b(\d+)\s*[:\s]\s*(\d+)\b", remainder)
    if direct:
        chapter = int(direct.group(1))
        verse = int(direct.group(2))
    else:
        # ---- Strategy B: look for explicit "chapter … verse …" markers -------
        # This avoids greedy number-word splitting ("sixteen" → "six"+"teen")
        ch_match = re.search(
            r"(?:chapter|ch)\s+([\w\s\-]+?)(?:\s+(?:verse|ver|v)\s+|$)",
            remainder, re.IGNORECASE
        )
        vs_match = re.search(
            r"(?:verse|ver|v)\s+([\w\s\-]+?)(?:\s+(?:and|to|through|,|$))?$",
            remainder, re.IGNORECASE
        )
        if ch_match:
            chapter = _extract_number(ch_match.group(1).strip())
        if vs_match:
            verse = _extract_number(vs_match.group(1).strip())

        # ---- Strategy C: fallback — tokenise number words left-to-right ------
        if chapter is None:
            # Build a list of (start, end, value) for each numeric token found
            # Uses a maximal-munch approach: longest matching number phrase first
            tokens = _extract_all_numbers(remainder)
            if len(tokens) >= 2:
                chapter = tokens[0]
                verse   = tokens[1]
            elif len(tokens) == 1:
                chapter = tokens[0]

    if chapter is None:
        return None

    if verse is None:
        # Return chapter-level reference
        return f"{book_canonical} {chapter}"

    return f"{book_canonical} {chapter}:{verse}"


# ---------------------------------------------------------------------------
# Rolling buffer helper
# ---------------------------------------------------------------------------

class ScriptureBuffer:
    """
    Maintains a rolling window of recent transcription text and checks for
    scripture references. Avoids re-triggering the same reference within a
    cooldown window.
    """

    def __init__(self, max_words: int = 40, cooldown_seconds: float = 5.0):
        self.max_words = max_words
        self.cooldown_seconds = cooldown_seconds
        self._words: list[str] = []
        self._last_triggered: Optional[str] = None
        self._last_trigger_time: float = 0.0

    def feed(self, new_text: str) -> Optional[str]:
        """
        Feed new transcription text. Returns a formatted scripture string if
        one is freshly detected, otherwise None.
        """
        import time

        words = new_text.strip().split()
        self._words.extend(words)
        # Keep rolling window
        if len(self._words) > self.max_words:
            self._words = self._words[-self.max_words:]

        combined = " ".join(self._words)
        result = parse_scripture(combined)

        if result is None:
            return None

        now = time.monotonic()
        # Cooldown: don't re-trigger the same reference rapidly
        if (result == self._last_triggered and
                now - self._last_trigger_time < self.cooldown_seconds):
            return None

        self._last_triggered = result
        self._last_trigger_time = now
        # Clear buffer after successful parse to avoid double-trigger
        self._words.clear()
        return result

    def clear(self):
        self._words.clear()


# ---------------------------------------------------------------------------
# Quick self-test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    tests = [
        ("John chapter three verse sixteen",         "John 3:16"),
        ("First Corinthians chapter thirteen verse one", "1 Corinthians 13:1"),
        ("Romans 8 28",                              "Romans 8:28"),
        ("Genesis chapter one verse one",            "Genesis 1:1"),
        ("Revelation twenty two verse twenty one",   "Revelation 22:21"),
        ("Psalm 23:1",                               "Psalms 23:1"),
        ("Second Timothy chapter three verse sixteen", "2 Timothy 3:16"),
        ("Proverbs three verse five",                "Proverbs 3:5"),
        ("Acts chapter two verse thirty eight",      "Acts 2:38"),
        ("Ephesians 2 8",                            "Ephesians 2:8"),
    ]

    print(f"{'Input':<50} {'Expected':<25} {'Got':<25} {'Pass'}")
    print("-" * 110)
    all_pass = True
    for inp, expected in tests:
        got = parse_scripture(inp)
        ok = got == expected
        if not ok:
            all_pass = False
        print(f"{inp:<50} {expected:<25} {str(got):<25} {'PASS' if ok else 'FAIL'}")
    print()
    print("All tests passed!" if all_pass else "Some tests FAILED — check mappings.")