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


_LATIN_WORD = re.compile(r"[A-Za-z][A-Za-z'-]+")
# Units / codes that are normal to keep in Latin script inside Bengali text
_ALLOWED_LATIN = {"gb", "mb", "kb", "bdt", "tk", "sms", "pm", "am", "km", "ussd", "pin", "otp", "sim",
                  "id", "mms", "app", "wifi", "wi-fi", "internet"}


def leftover_english(text: str) -> list[str]:
    """English words left untranslated in a Bengali output (ignoring common units/codes)."""
    return [w for w in _LATIN_WORD.findall(text or "") if w.lower() not in _ALLOWED_LATIN]


def output_issues(original: str, output: str, want_lang: str) -> list[str]:
    """Problems worth one automatic retry: wrong language, dropped numbers, untranslated words."""
    issues = []
    if want_lang == "bn" and detect_language(output) != "bn":
        issues.append("The answer must be written in Bengali (Bangla script), not English.")
    if want_lang == "bn":
        left = leftover_english(output)
        if left:
            issues.append("Translate these English words into Bengali: " + ", ".join(sorted(set(left))[:10]) + ".")
    foreign = sorted(set(_FOREIGN_SCRIPT.findall(output or "")))
    if foreign:
        issues.append("Remove characters from other scripts (" + " ".join(foreign[:8]) + "). Use only Bengali script.")
    issues.extend(time_of_day_issues(original, output))
    fc = fact_check(original, output)
    if fc["missing_numbers"]:
        issues.append("These numbers from the message are missing and must be included exactly: "
                      + ", ".join(fc["missing_numbers"]) + ".")
    if fc["unexpected_numbers"]:
        issues.append("These numbers are NOT in the message and must be removed or corrected: "
                      + ", ".join(fc["unexpected_numbers"]) + ". Copy numbers exactly using digits 0-9.")
    return issues


# Anything that is not Bengali, Latin, digits, whitespace, common punctuation or the danda (U+0964/0965,
# which Unicode places in the Devanagari block but Bengali uses) is a script leak (e.g. Hindi, Korean).
_FOREIGN_SCRIPT = re.compile(r"[^\u0980-\u09FF\u0964\u0965\u0000-\u024F\u2000-\u206F\u20B9\u09F3\s]")

_PM_EN = re.compile(r"\b(p\.?m\.?|evening|night|afternoon|tonight)\b", re.IGNORECASE)
_AM_EN = re.compile(r"\b(a\.?m\.?|morning|dawn)\b", re.IGNORECASE)
_PM_BN = re.compile(r"বিকাল|বিকেল|সন্ধ্যা|রাত|\bPM\b", re.IGNORECASE)
_AM_BN = re.compile(r"সকাল|ভোর|\bAM\b", re.IGNORECASE)


def time_of_day_issues(original: str, output: str) -> list[str]:
    """Catch AM/PM flips (e.g. '6 PM' -> 'সকাল ৬টা'), which number checks cannot see."""
    o, n = original or "", output or ""
    if _PM_EN.search(o) and not _AM_EN.search(o) and _AM_BN.search(n) and not _PM_BN.search(n):
        return ["The message says PM/evening, but your answer says morning (সকাল/ভোর). Use বিকাল/সন্ধ্যা/রাত or PM."]
    if _AM_EN.search(o) and not _PM_EN.search(o) and _PM_BN.search(n) and not _AM_BN.search(n):
        return ["The message says AM/morning, but your answer says evening/night. Use সকাল/ভোর or AM."]
    return []

# Rule-based safety floor: these signals always mean CRITICAL, whatever the model says.
_CRITICAL_SIGNALS = re.compile(
    r"evacuat|shelter|tsunami|life[- ]threatening|danger signal|great danger|"
    r"আশ্রয়কেন্দ্র|সরে যান|বিপদ সংকেত|মহাবিপদ", re.IGNORECASE)


def safety_urgency(original: str, model_urgency: str) -> str:
    """Never let the model downgrade an evacuation-type message below CRITICAL."""
    return "CRITICAL" if _CRITICAL_SIGNALS.search(original or "") else model_urgency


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
