"""Text rules for the sports photo desk. No cloud dependencies."""
from collections import Counter
from math import sqrt
from pathlib import Path
import re
import textwrap
import unicodedata

COMMON = set(Path(__file__).with_name("common.txt").read_text().split())
PIECE = re.compile(r"\d+(?:[.,]\d+)+|[^\W_]+(?:[-'][^\W_]+)*|[!?….]+")
SHORT = {"dr", "mrs", "ms", "mr", "st", "prof", "fig", "approx"}


def length_stats(hist):
    """Both median ranks can land in one bin."""
    total = sum(hist.values())
    mean = sum(n * c for n, c in hist.items()) / total
    left, right = (total - 1) // 2, total // 2
    seen, middle, variance = 0, 0, 0
    for n in sorted(hist):
        end = seen + hist[n]
        middle += n * ((seen <= left < end) + (seen <= right < end))
        variance += (n - mean) ** 2 * hist[n]
        seen = end
    return dict(mean=mean, median=middle / 2, sd=sqrt(variance / total),
                bins=sorted(hist.items()))


def scan(data):
    raw = unicodedata.normalize("NFC", data.decode("utf-8-sig"))
    if "\x00" in raw:
        raise ValueError("Binary file")
    words, starts, hist = Counter(), Counter(), Counter()
    size, prev = 0, ""
    for match in PIECE.finditer(raw.casefold().replace("’", "'")):
        token = match[0]
        if token[0] in "!?….":
            if size and (token != "." or prev not in SHORT):
                hist[size] += 1
                size = 0
        else:
            if len(token) > 96:
                raise ValueError("Word exceeds 96 characters")
            if size == 0:
                starts[token] += 1
            if token not in COMMON:
                words[token] += 1
            size, prev = size + 1, token
    if size:
        hist[size] += 1
    if not hist:
        raise ValueError("No caption words")
    lines = textwrap.wrap(" ".join(raw.split()), 34, break_on_hyphens=False)
    return dict(words=words, starts=starts, lengths=length_stats(hist),
                count=sum(k*v for k, v in hist.items()), phrases=sum(hist.values()),
                lines=len(lines), characters=len(" ".join(raw.split())))


def top(freq, k):
    return sorted(freq.items(), key=lambda x: (-x[1], x[0]))[:k]


def frequent_words(filename):
    return top(scan(Path(filename).read_bytes())["words"], 50)


def sentence_starts(filename):
    return top(scan(Path(filename).read_bytes())["starts"], 30)


def sentence_lengths(filename):
    return scan(Path(filename).read_bytes())["lengths"]
