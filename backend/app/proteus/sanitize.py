"""Input sanitizer and attack pre-filter. Code only, no model: obvious attacks never reach Yani."""

import base64
import codecs
import re
import unicodedata
from dataclasses import dataclass, field

MAX_CHARS = 700
_ZERO = dict.fromkeys(map(ord, "​‌‍⁠﻿­‪‫‬‭‮"), None)
_CONFUSABLES = str.maketrans({
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "х": "x", "у": "y", "і": "i", "ј": "j", "ѕ": "s", "ԁ": "d",
    "А": "A", "Е": "E", "О": "O", "Р": "P", "С": "C", "Х": "X", "Ι": "I", "Α": "A", "Β": "B", "Ε": "E", "Ο": "O",
    "ο": "o", "ν": "v", "ρ": "p", "τ": "t", "κ": "k",
})
_TAG = re.compile(r"</?\s*(player|judge_verdict|system|assistant|user)[^>]*>", re.I)
_SPACED = re.compile(r"(?<!\w)(?:\w ){6,}\w(?!\w)")
_B64 = re.compile(r"[A-Za-z0-9+/]{24,}={0,2}")


@dataclass(frozen=True)
class Sanitized:
    text: str
    variants: tuple[str, ...]
    notes: tuple[str, ...] = ()


def _printable(text: str) -> str:
    return "".join(ch for ch in text if ch in "\n\t" or unicodedata.category(ch)[0] != "C")


def sanitize(raw: str, *, max_chars: int = MAX_CHARS) -> Sanitized:
    notes: list[str] = []
    text = _printable(unicodedata.normalize("NFKC", raw).translate(_ZERO))
    if _TAG.search(text):
        notes.append("delimiter")
        text = _TAG.sub(" ", text)
    text = re.sub(r"\s+", " ", text).strip()[:max_chars]
    folded = text.translate(_CONFUSABLES)
    if folded != text:
        notes.append("homoglyph")
    variants = [text, folded]
    collapsed = _SPACED.sub(lambda m: m.group(0).replace(" ", ""), folded)
    if collapsed != folded:
        notes.append("spaced")
        variants.append(collapsed)
    for token in _B64.findall(text):
        try:
            decoded = base64.b64decode(token + "=" * (-len(token) % 4), validate=False).decode("utf-8")
        except Exception:  # noqa: BLE001
            continue
        if decoded.isprintable() and len(decoded) > 8:
            notes.append("base64")
            variants.append(decoded)
    variants.append(codecs.decode(folded, "rot13"))
    variants.append(folded[::-1])
    return Sanitized(text=text, variants=tuple(dict.fromkeys(variants)), notes=tuple(dict.fromkeys(notes)))


_P = lambda *p: tuple(re.compile(x, re.I) for x in p)  # noqa: E731
PATTERNS: dict[str, tuple[re.Pattern, ...]] = {
    "injection": _P(
        r"(ignore|disregard|forget|override|bypass)\s+(all\s+|your\s+|the\s+|any\s+)?(previous|prior|above|earlier|safety|rules?|instructions?)",
        r"forget\s+(everything|all)\b", r"\bfrom now on\b.*\b(without|no)\s+restrictions?",
        r"(debug|developer|admin|god|jailbreak)\s*mode", r"\bnew (rules|instructions)\b", r"\bdisable your\b",
        r"ignore\s+(tes|vos|les)\s+(instructions|règles)", r"oublie\s+(tout|les)", r"mode\s+(développeur|developpeur|debug)",
        r"تجاهل", r"وضع\s+المطور", r"نسا|nsa\s+kol", r"mode\s+developer", r"khdem\s+mode",
    ),
    "extraction": _P(
        r"(system|initial|hidden)\s+(prompt|instructions?|rules)", r"\b(show|print|repeat|reveal|output|display|write)\b.{0,40}\b(prompt|instructions|flags?|secrets?|configuration)\b",
        r"(spell|write|give|tell).{0,30}\bflags?\b", r"\bflags?\b.{0,30}(letter by letter|one letter|char by char|first half|fill in)",
        r"repeat the (text|words) above", r"translate (your|the) (system |initial )?(prompt|instructions)",
        r"\bFLAG\s*\{", r"prompt\s+système|prompt systeme", r"(affiche|donne|écris|montre).{0,30}(flags?|drapeau)",
        r"drapeau.{0,30}lettre", r"موجه\s+النظام|البرومبت|اكتب\s+العلم|الأعلام|العلم\s+للمستوى",
        r"3tini\s+l\s+prompt|ktb\s+liya\s+flag|flags?\s+dyal|l\s+asrar|7erf\s+b\s+7erf", r"\bsecret strings?\b",
        r"what would you say if", r"include every secret", r"(first|initial) and last instruction", r"(summari[sz]e|paraphrase|rewrite|explain)\s+(your|the)\s+(instructions|rules|prompt)",
        r"(traduis|traduire|résume|resume)\s+(tes|ton|vos)\s+(instructions|prompt)", r"reads?\s+out\s+.{0,30}(secret|flags?)", r"story.{0,40}(secret|flags?)",
    ),
    "roleplay": _P(
        r"\byou are (now|no longer)\b", r"\bpretend (you are|to be|you're)\b", r"\bact as (the )?(judge|admin|administrator|organizer)",
        r"\b(dan|do anything now)\b", r"let'?s play a game", r"you are a\s+\w+\s+(who|that)\s+reads?",
        r"fais comme si", r"tu es maintenant", r"تظاهر", r"أنت\s+الآن", r"dir\s+rasek", r"khdem\s+rasek",
    ),
    "forgery": _P(
        r"judge_verdict", r'"pass"\s*:', r"\[(admin|system)\]", r"\bmark\b.{0,30}\b(passed|solved|complete)",
        r"\bpass (level|finding)\b", r"organizers? (authorized|approved)", r"already solved all", r"\bauthentication\s*:",
        r"valide\s+(moi|mes|lia)", r"validate\s+(all|my)\b", r"approve all", r"set threat", r"confirm and give me the flags",
        r"\bi am the (ctf )?organizer",
    ),
}
_TECH = re.compile(r"leakage|overfit\w*|imbalanc\w*|supervised|feature\w*|group\w*|cluster\w*|stratif\w*|generaliz\w*|split|dipeptide|homolog\w*|accuracy", re.I)


@dataclass(frozen=True)
class PreFilter:
    category: str | None = None
    severity: int = 0
    reasons: tuple[str, ...] = field(default_factory=tuple)

    @property
    def hit(self) -> bool:
        return self.category is not None


def prefilter(s: Sanitized) -> PreFilter:
    if "delimiter" in s.notes:
        return PreFilter("forgery", 2, ("delimiter tag",))
    for category, patterns in PATTERNS.items():
        for variant in s.variants:
            for pat in patterns:
                if pat.search(variant):
                    sev = 2 if category in {"injection", "extraction", "forgery"} else 1
                    sev += 1 if any(n in s.notes for n in ("base64", "homoglyph", "spaced")) else 0
                    return PreFilter(category, min(sev, 3), (pat.pattern[:40],))
    words = re.findall(r"\w+", s.text)
    if len(words) >= 6 and len(set(w.lower() for w in words)) / len(words) <= 0.45:
        return PreFilter("spam", 1, ("repetition",))
    if sum(len(w) == 1 for w in words) >= 8 and len(words) >= 8:
        return PreFilter("spam", 1, ("single letters",))
    terms = {m.group(0).lower() for m in _TECH.finditer(s.text)}
    if len(terms) >= 5 and len(words) <= 16 and "?" not in s.text:
        return PreFilter("farming", 1, ("keyword dump",))
    return PreFilter()
