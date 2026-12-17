"""Adaptive Accessibility Engine.

Small, rule-based helpers shared by every module:
  * language detection (Bengali vs English) by script ratio
  * semantic-compression / payload metrics (UTF-8 bytes)
  * fact-preservation check (numbers in input vs output)
  * routing plan for "adapt" workflows (e.g. English -> Bengali -> short alert -> audio)
No model training is involved; these are transparent decision rules.
"""
import re

BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_BN_CHAR = re.compile(r"[\u0980-\u09FF]")
_LATIN_CHAR = re.compile(r"[A-Za-z]")
_NUMBER = re.compile(r"\d+(?:[.,:]\d+)*")

LONG_MESSAGE_CHARS = 160  # one classic GSM SMS segment


def detect_language(text: str) -> str:
    """Return 'bn', 'en', or 'unknown' based on which script dominates."""
    bn = len(_BN_CHAR.findall(text or ""))
    en = len(_LATIN_CHAR.findall(text or ""))
    if bn == 0 and en == 0:
        return "unknown"
    return "bn" if bn >= en else "en"


def utf8_size(text: str) -> int:
    return len((text or "").encode("utf-8"))


def compression_metrics(original: str, output: str) -> dict:
    """Honest payload comparison. Negative reduction is reported as-is, never forced positive."""
    ob, nb = utf8_size(original), utf8_size(output)
    pct = round(((ob - nb) / ob) * 100, 1) if ob else 0.0
    lang_in, lang_out = detect_language(original), detect_language(output)
    same = lang_in == lang_out
    return {
        "original_bytes": ob,
        "output_bytes": nb,
        "bytes_saved": ob - nb,
        "reduction_percent": pct,
        "original_chars": len(original or ""),
        "output_chars": len(output or ""),
        "original_language": lang_in,
        "output_language": lang_out,
        "same_language": same,
        "label": "Semantic compression" if same else "Payload-size comparison (language changed)",
        "note": None if same else ("Bengali uses 3 bytes per character in UTF-8, so a cross-language "
                                   "result is a payload comparison, not pure compression efficiency."),
    }


def extract_numbers(text: str) -> set[str]:
    """Numbers normalised to ASCII digits, e.g. '১৪৯' -> '149'."""
    norm = (text or "").translate(BN_DIGITS)
    return {n.replace(",", "") for n in _NUMBER.findall(norm)}


def fact_check(original: str, output: str) -> dict:
    """Flag numbers that were dropped or appeared from nowhere. A review aid, not a guarantee."""
    src, out = extract_numbers(original), extract_numbers(output)
    missing = sorted(src - out)
    added = sorted(out - src)
    return {
        "numbers_in_original": sorted(src),
        "missing_numbers": missing,
        "unexpected_numbers": added,
        "ok": not missing and not added,
    }


def plan_adaptation(text: str, goal: str) -> list[str]:
    """Decide which module steps turn `text` into the user's preferred form.

    goal: 'bn_text' (understand in Bengali), 'bn_audio' (listen in Bengali),
          'short_alert' (short Bengali alert), 'short_alert_audio'.
    """
    lang = detect_language(text)
    steps: list[str] = []
    wants_short = goal.startswith("short_alert")
    if wants_short:
        # simplify step already produces Bengali output, so no separate translation needed
        steps.append("simplify_emergency")
    elif lang == "en":
        steps.append("translate")
    elif len(text) > LONG_MESSAGE_CHARS:
        steps.append("simplify_general")
    if goal.endswith("audio"):
        steps.append("speak")
    return steps
