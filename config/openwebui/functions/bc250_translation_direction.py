"""Apply BC-250 translation direction and bounded translation integrity checks."""

import logging
import re
import unicodedata
from collections import Counter
from datetime import date
from decimal import Decimal, InvalidOperation

DE_FR_MODEL = "bc250-office-translation-de-fr"
FR_DE_MODEL = "bc250-office-translation-fr-de"

WRAPPERS = {
    DE_FR_MODEL: (
        "Translate from German to French. Translate every ordinary-language source word "
        "and preserve the document structure. Preserve legal/contractual modality without "
        "strengthening or weakening obligations, permissions, recommendations or prohibitions. "
        "German sollte/sollten/solltest/solltet must stay recommendations (for example sollte -> devrait and plural sollten -> devraient), never obligation forms doit/doivent; true muss/müssen <-> doit/doivent obligations must remain obligations. "
        "Return only the translation.\n\n"
        "[CURRENT_SOURCE]\n"
    ),
    FR_DE_MODEL: (
        "Translate from French to German. Translate every ordinary-language source word "
        "and preserve the document structure. Preserve legal/contractual modality without "
        "strengthening or weakening obligations, permissions, recommendations or prohibitions. "
        "French devrais/devrait/devrions/devriez/devraient must stay recommendations (for example devrait -> sollte and plural devraient -> sollten), never obligation forms muss/müssen; true doit/doivent <-> muss/müssen obligations must remain obligations. "
        "Return only the translation.\n\n"
        "[CURRENT_SOURCE]\n"
    ),
}


def _latest_text(messages: object, role: str) -> str:
    if not isinstance(messages, list):
        return ""
    for message in reversed(messages):
        if isinstance(message, dict) and message.get("role") == role and isinstance(message.get("content"), str):
            return message["content"]
    return ""


def _source_text(content: str, wrapper: str) -> str:
    return content.removeprefix(wrapper)


def _split_clauses(text: str) -> list[str]:
    """Split text into bounded sentence/clause units for local modality checks."""
    return [part.strip() for part in re.split(r"(?:[.!?;]+|\n+)", text) if part.strip()]


def _modal_candidates(clause: str, token_re: re.Pattern[str]) -> list[re.Match[str]]:
    """Return protected modal spans in source order for bounded polarity checks."""
    return list(token_re.finditer(clause))


def _modal_contexts(
    clause: str, candidates: list[re.Match[str]]
) -> list[tuple[re.Match[str], str, str]]:
    """Bound each modal's context by the neighboring protected modal spans."""
    contexts: list[tuple[re.Match[str], str, str]] = []
    for index, match in enumerate(candidates):
        previous_end = candidates[index - 1].end() if index else 0
        next_start = candidates[index + 1].start() if index + 1 < len(candidates) else len(clause)
        contexts.append(
            (
                match,
                clause[previous_end : match.start()],
                clause[match.end() : next_start],
            )
        )
    return contexts


def _near_french_negation(clause: str, start: int, end: int) -> bool:
    before = clause[max(0, start - 64):start]
    after = re.split(r"[,;:]|\b(?:et|mais|ou)\b", clause[end:end + 64], maxsplit=1)[0]
    # Do not let a previous verb's 'ne' negate the next modal.
    has_ne = re.search(r"(?:\bne\s+|\bn['’])(?:(?:me|te|se|le|la|les|lui|leur|nous|vous|y|en)\s+)*$", before)
    if has_ne and re.search(r"\b(?:pas|jamais|plus|aucune?|rien|personne)\b", after):
        return True
    return bool(re.search(
        r"(?:(?:\bne\s+|\bn['’])\w+\s+(?:pas|jamais|plus)|\b(?:personne|aucune?(?:\s+\w+)?|rien)\s+n(?:e|['’]))\s*$",
        before,
    ))


_DE_NEGATION = r"\b(?:nicht(?!\s+nur\b)|nichts|nie|niemals|niemand(?:en|em)?|kein(?:e|em|en|er|es|esfalls)?)\b"


def _de_modality_positions(clause: str) -> list[tuple[int, str]]:
    """Return ordered German modality events, preserving polarity within a clause."""
    folded = clause.casefold()
    events: list[tuple[int, str]] = []
    token_re = re.compile(
        r"\b(?:sollte|sollten|solltest|solltet|muss|müssen|musst|müsst|"
        r"darf|dürfen|darfst|dürft|kann|können|kannst|könnt|erlaubt|gestattet|zulässig|zugelassen|"
        r"berechtigt|befugt|verboten|untersagt|unzulässig|verpflichtet)\b"
    )
    candidates = _modal_candidates(folded, token_re)
    for match, before, after in _modal_contexts(folded, candidates):
        token = match.group(0)
        # Bind a preceding negation to a participle or clause-final modal
        # without borrowing one from a preceding coordinated verb.
        part = re.split(r"[,;:]|\b(?:und|oder|aber|sondern)\b", before)[-1]
        negated_before = bool(re.search(_DE_NEGATION, part))
        clause_final = re.match(r"\s*(?:[,:)]|(?:und|oder)\b|$)", after)
        negated_after = bool(re.search(_DE_NEGATION, after) or
                             (clause_final and negated_before) or re.search(r"\b(?:niemand|kein\w*)\b", part))
        if token.startswith("sollt"):
            event = "recommendation-negated" if negated_after else "recommendation"
        elif token in {"muss", "müssen", "musst", "müsst"}:
            event = "no-obligation" if negated_after else "obligation"
        elif token in {"darf", "dürfen", "darfst", "dürft", "kann", "können", "kannst", "könnt"}:
            # For polarity checks "kann nicht" corresponds to "ne peut pas".
            event = "prohibition" if negated_after else "permission"
        elif token in {"verboten", "untersagt", "unzulässig"}:
            event = "permission" if negated_before else "prohibition"
        elif token == "verpflichtet":
            event = "no-obligation" if negated_before else "obligation"
        else:
            event = "prohibition" if negated_before else "permission"
        events.append((match.start(), event))
    return sorted(events, key=lambda item: item[0])


def _fr_modality_positions(clause: str) -> list[tuple[int, str]]:
    """Return ordered French modality events, preserving polarity within a clause."""
    folded = clause.casefold()
    events: list[tuple[int, str]] = []

    no_obligation_patterns = (
        r"(?:n['’](?:est|êtes|etes)|ne\s+(?:sommes|sont))\s+pas\s+obligé(?:e|es|s)?\b",
        r"(?:n['’](?:est|êtes|etes)|ne\s+(?:sommes|sont))\s+pas\s+tenu(?:e|es|s)?\b",
        r"n['’](?:ai|as|a|avons|avez|ont)\s+pas\s+à\b",
    )
    no_obligation_spans: list[tuple[int, int]] = []
    for pattern in no_obligation_patterns:
        for match in re.finditer(pattern, folded):
            events.append((match.start(), "no-obligation"))
            no_obligation_spans.append((match.start(), match.end()))

    token_re = re.compile(
        r"\b(?:devrais|devrait|devrions|devriez|devraient|"
        r"dois|doit|devons|devez|doivent|"
        r"peux|peut|pouvons|pouvez|peuvent|"
        r"autorisé|autorisée|autorisés|autorisées|"
        r"interdit|interdite|interdits|interdites|défendu(?:e|es|s)?|proscrit(?:e|es|s)?|"
        r"obligé|obligée|obligés|obligées|"
        r"tenu|tenue|tenus|tenues)\b"
    )
    for match in token_re.finditer(folded):
        if any(start <= match.start() < end for start, end in no_obligation_spans):
            continue
        token = match.group(0)
        negated = _near_french_negation(folded, match.start(), match.end())
        event: str
        if token in {"devrais", "devrait", "devrions", "devriez", "devraient"}:
            event = "recommendation-negated" if negated else "recommendation"
        elif token in {"dois", "doit", "devons", "devez", "doivent"}:
            event = "prohibition" if negated else "obligation"
        elif token in {"peux", "peut", "pouvons", "pouvez", "peuvent"} or token.startswith("autoris"):
            event = "prohibition" if negated else "permission"
        elif token.startswith(("interdit", "défendu", "proscrit")):
            event = "permission" if negated else "prohibition"
        else:  # obligé / tenu
            event = "no-obligation" if negated else "obligation"
        events.append((match.start(), event))
    return sorted(events, key=lambda item: item[0])


# Administrative phrasing can express the same constraint as a modal verb.
# Keep the position and polarity, including when both sides use a paraphrase.
_DE_PREFIX = (
    "ab|an|auf|aus|bei|bereit|dar|durch|ein|entgegen|fest|frei|her|herunter|hin|hinein|hinzu|los|mit|nach|"
    "nieder|sicher|statt|teil|um|unter|vor|voraus|vorbei|weg|weiter|wieder|zu|zurück|zusammen"
)
_DE_FORMS = (
    ("obligation", (
        r"\b(?:ist|sind|hat|haben)\b(?:(?!\b(?:um|nicht|nichts|kein\w*|nie|niemals|recht|möglich|bereit|möglichkeit)\b)[^,;]){0,180}?"
        # "Leicht zu finden" describes ease of use. Keep "Mietgut zu melden" distinct.
        r"(?<!\bleicht )(?<!\beinfach )(?<!\bschwer )(?<!\bschwierig )"
        r"(?!(?<=\bgut )zu (?:finden|erreichen|lesen|erkennen|verstehen)\b)"
        rf"\b(?:zu\s+[a-zäöü]{{3,}}n|(?:{_DE_PREFIX})zu[a-zäöü]{{3,}}n)\b"
    )),
    ("permission", r"\b(?:hat|haben)\s+das\s+recht\b"),
    ("prohibition", r"\b(?:hat|haben)\s+kein\s+recht\b"),
    ("no-obligation", r"\bbrauch(?:e|st|t|en)\b[^,;]{0,80}?\b(?:nicht|nichts|kein\w*)\b"),
    ("no-obligation", r"\bnicht (?:erforderlich|notwendig)\b"),
)
_FR_FORMS = (
    ("prohibition", r"\bil ne (?:faut|faudra) (?:pas|plus|jamais)\b|\bn(?:e sont|['’]est) pas (?:permis|admis|habilité)\w*"),
    ("prohibition", r"\bn['’](?:ai|as|a|avons|avez|ont) pas le droit\b"),
    ("obligation", r"\bil (?:faut|faudra|convient de)\b|\b(?:est|sont) à [a-zéèêû]{2,}(?:er|ir|re)\b"),
    ("permission", r"\b(?:est|sont) (?:permis|admis|habilité)\w*|\bpuis-je\b|\ben droit de\b"),
    ("permission", r"\b(?:ai|as|a|avons|avez|ont) le droit\b"),
    ("no-obligation", r"\bn['’](?:ai|as|a|avons|avez|ont) (?:rien à|pas besoin)\b|\bn['’]est pas nécessaire\b"),
)


def _mask_noun(match: re.Match[str]) -> str:
    word = match.group()
    return "Nomen" if word.istitle() else word


def _modality_sequence(text: str, language: str) -> list[tuple[str, ...]]:
    positions, forms = (_de_modality_positions, _DE_FORMS) if language == "de" else (_fr_modality_positions, _FR_FORMS)
    if language == "de":
        # Nouns such as "Umzugskosten" are not infinitives with "zu".
        text = re.sub(rf"\b(?:{_DE_PREFIX})zu[a-zäöüß]{{3,}}n\b", _mask_noun, text, flags=re.IGNORECASE)
        # Standard letter opening. Keep any duties stated after the introduction.
        text = re.sub(r"(?i)\bwir haben ihnen folgendes mitzuteilen\b", "Mitteilung", text)
    # A date or abbreviation inside a phrase does not end its clause.
    text = re.sub(rf"(?<=\d)\.(?=\s*(?:(?i:{_DATE_MONTH_WORDS})\b|[a-zäöü\d–-]))", " ", text)
    text = re.sub(r"\b(?i:nr|art|abs|al|bzw|ca|inkl|exkl|mio|mrd|tel|fr|hr|dr|env)\.", " ", text)
    result = []
    for clause in _split_clauses(text):
        folded = " ".join(clause.casefold().split())
        found = positions(folded)
        for kind, pattern in forms:
            for match in re.finditer(pattern, folded):
                # "ist verpflichtet zu zahlen" already contains a modal.
                if not any(match.start() <= at < match.end() for at, _ in found):
                    found.append((match.start(), kind))
        if found:
            result.append(tuple(kind for _, kind in sorted(found)))
    return result


def _modality_change_reason(
    source_events: tuple[str, ...], target_events: tuple[str, ...], model_id: str
) -> str:
    if len(source_events) == len(target_events) > 1:
        changes = [(a, b) for a, b in zip(source_events, target_events, strict=True) if a != b]
        if len(changes) == 1:
            source_events, target_events = (changes[0][0],), (changes[0][1],)
    if len(source_events) == 1 and len(target_events) == 1:
        source_mode, target_mode = source_events[0], target_events[0]
        if source_mode == "recommendation" and target_mode == "obligation":
            return (
                "recommendation strengthened to obligation (sollte -> doit)"
                if model_id == DE_FR_MODEL
                else "recommendation strengthened to obligation (devrait -> muss)"
            )
        if source_mode == "obligation" and target_mode == "recommendation":
            return (
                "obligation weakened to recommendation (muss -> devrait)"
                if model_id == DE_FR_MODEL
                else "obligation weakened to recommendation (doit -> sollte)"
            )
        if source_mode == "permission" and target_mode == "obligation":
            return (
                "permission strengthened to obligation (darf -> doit)"
                if model_id == DE_FR_MODEL
                else "permission strengthened to obligation (peut -> muss)"
            )
        if source_mode == "obligation" and target_mode == "permission":
            return (
                "obligation weakened to permission (muss -> peut)"
                if model_id == DE_FR_MODEL
                else "obligation weakened to permission (doit -> darf)"
            )
        if source_mode == "prohibition" and target_mode == "no-obligation":
            return (
                "prohibition weakened to no-obligation (darf nicht -> n'est pas obligé de)"
                if model_id == DE_FR_MODEL
                else "prohibition weakened to no-obligation (ne doit pas -> muss nicht)"
            )
        if source_mode == "prohibition" and target_mode != "prohibition":
            return "prohibition may have been weakened or lost"
        if source_mode == "recommendation-negated" and target_mode == "recommendation":
            return "negated recommendation / temporal polarity was lost"
        if source_mode == "recommendation" and target_mode == "recommendation-negated":
            return "recommendation polarity changed"
        if source_mode == "no-obligation" and target_mode == "obligation":
            return "no-obligation strengthened to obligation"
        if source_mode == "obligation" and target_mode == "no-obligation":
            return "obligation weakened to no-obligation"
    if "prohibition" in source_events and "prohibition" not in target_events:
        return "prohibition may have been weakened or lost"
    if sorted(source_events) == sorted(target_events) and source_events != target_events:
        return (
            "modality order changed within clause "
            f"({','.join(source_events)} -> {','.join(target_events)})"
        )
    return (
        "clause modality/polarity changed "
        f"({','.join(source_events) or 'none'} -> {','.join(target_events) or 'none'})"
    )


def modality_mismatch(source: str, target: str, model_id: str) -> str | None:
    """Return ordered clause-local modality/polarity mismatches; avoid semantic rewriting."""
    if model_id == DE_FR_MODEL:
        source_language, target_language = "de", "fr"
    elif model_id == FR_DE_MODEL:
        source_language, target_language = "fr", "de"
    else:
        return None

    source_sequence = _modality_sequence(source, source_language)
    if not source_sequence:
        return None
    target_sequence = _modality_sequence(target, target_language)
    # A translated document may join or split sentences. Compare every event,
    # including non-modal phrases, in its original order.
    if [m for clause in source_sequence for m in clause] == [m for clause in target_sequence for m in clause]:
        return None
    if len(source_sequence) != len(target_sequence):
        return (
            "modality-bearing clause count changed "
            f"({len(source_sequence)} -> {len(target_sequence)})"
        )
    for index, (source_events, target_events) in enumerate(
        zip(source_sequence, target_sequence, strict=True), start=1
    ):
        if source_events != target_events:
            return f"clause {index}: {_modality_change_reason(source_events, target_events, model_id)}"
    return None


_NUMBER_TOKEN = r"\d(?:[\d\s'’.,]*\d)?"


def decimal_interpretations(raw: str) -> frozenset[Decimal]:
    """Return every plausible value for one locale-formatted numeric token.

    Single-separator forms with exactly three trailing digits are intentionally
    ambiguous (for example ``1,234`` may mean 1.234 or 1234).  Integrity checks
    compare the complete interpretation set, so translating an ambiguous source
    token to only one of those values fails closed instead of silently accepting
    a possible 1000x change.
    """
    token = re.sub(r"\s+", "", raw.strip()).replace("'", "").replace("’", "")
    if not token or not re.fullmatch(r"\d[\d.,]*", token):
        return frozenset()

    normalized_values: set[str] = set()
    if "." in token and "," in token:
        decimal_sep = "." if token.rfind(".") > token.rfind(",") else ","
        grouping_sep = "," if decimal_sep == "." else "."
        whole_raw, fractional = token.rsplit(decimal_sep, 1)
        whole_groups = whole_raw.split(grouping_sep)
        if (
            not fractional.isdigit()
            or not whole_groups[0].isdigit()
            or any(not part.isdigit() or len(part) != 3 for part in whole_groups[1:])
        ):
            return frozenset()
        normalized_values.add("".join(whole_groups) + "." + fractional)
    elif "." in token or "," in token:
        separator = "." if "." in token else ","
        parts = token.split(separator)
        if any(not part.isdigit() for part in parts):
            return frozenset()
        if len(parts) > 2:
            if all(len(part) == 3 for part in parts[1:]):
                normalized_values.add("".join(parts))
            elif len(parts[-1]) in {1, 2} and all(
                len(part) == 3 for part in parts[1:-1]
            ):
                normalized_values.add("".join(parts[:-1]) + "." + parts[-1])
            else:
                return frozenset()
        else:
            whole, fractional = parts
            if (whole.lstrip("0") == "" and fractional) or len(fractional) in {1, 2}:
                normalized_values.add(whole + "." + fractional)
            elif len(fractional) == 3:
                # Preserve both plausible meanings; callers must prove a safe match.
                normalized_values.add(whole + "." + fractional)
                normalized_values.add(whole + fractional)
            else:
                normalized_values.add(whole + "." + fractional)
    else:
        normalized_values.add(token)

    values: set[Decimal] = set()
    for normalized in normalized_values:
        try:
            values.add(Decimal(normalized))
        except InvalidOperation:
            return frozenset()
    return frozenset(values)


def decimal_value(raw: str) -> Decimal | None:
    """Return an unambiguous value, or ``None`` when the token is ambiguous."""
    values = decimal_interpretations(raw)
    if len(values) != 1:
        return None
    return next(iter(values))


def numeric_values(text: str) -> set[Decimal]:
    """Return every plausible value using the runtime translation numeric authority."""
    values: set[Decimal] = set()
    for match in re.finditer(rf"(?<![\w-])(?P<amount>{_NUMBER_TOKEN})(?![\w-])", text):
        values.update(decimal_interpretations(match.group("amount")))
    return values


def _canonical_units(text: str) -> str:
    """Compare equivalent DE/FR units and expand only explicit shared range units."""
    text = unicodedata.normalize("NFKC", text)
    # Fr. can mean Freitag. Use the same month vocabulary as the date check.
    calendar = rf"\d{{1,2}}\.\s*(?:({_DATE_MONTH_WORDS})\b|\d{{1,2}}\.\d{{4}}\b)"
    text = re.sub(
        rf"(?i)(?<!\w)(?:sfr\.|fr\.(?!\s*(?:{calendar}|\d{{1,2}}:\d{{2}}\b))"
        r"|(?:schweizer\s*)?franken\b|francs?(?:\s+suisses?)?\b)",
        "CHF ", text,
    )
    text = re.sub(r"(?i)(?<=\d)([ \t]*)fr\b(?!\.)", r"\1CHF", text)
    text = re.sub(r"(?i)(?<=\d)[ \t]*[-‐‑]?[ \t]*prozentig(?:e[rmns]?)?\b", " %", text)
    text = re.sub(r"(?i)\beuros?\b|€", "EUR", text)
    text = re.sub(r"(?i)\b(?:prozent|pour\s+cent)\b", "%", text)
    text = re.sub(r"(?<=\d)\.[–—-](?!\d)", "", text)
    unit = r"(?:CHF|EUR|USD)"
    number = rf"(?:{_PLAIN_NUMBER})"
    # Only treat und/et as a range connector after zwischen/entre.
    text = re.sub(
        rf"(?i)\b(zwischen|entre)(\s+(?:{unit}\s*)?{number}(?:\s*(?:{unit}|%))?)\s+(?:und|et)\s+",
        r"\1\2 bis ", text,
    )
    link = r"(?:\s+(?:bis|à|au)\s+|\s*[–—-]\s*)"

    # Consume both endpoints before expanding. Never infer a common currency
    # when the author supplied a separate unit for each endpoint.
    def expand(match):
        prefix, low, high, suffix = match.groups()
        if prefix and suffix:
            return match.group()
        if prefix:
            return f"{prefix} {low} bis {prefix} {high}"
        if suffix:
            return f"{low} {suffix} bis {high} {suffix}"
        return match.group()

    return re.sub(
        rf"(?i)(?<![\w.,])(?:({unit})\s*)?({number}){link}({number})(?:\s*({unit}\b|%))?",
        expand, text,
    )


def _money(text: str):
    """Match each amount once, including locale-specific grouping and repeated values."""
    code = r"(?:CHF|EUR|USD|€)"
    # Keep the magnitude bound to this currency and recipient. Never round
    # or discard it when the translation moves the currency after the number.
    scale = r"(?:mio\b\.?|million(?:en|s)?\b|mrd\b\.?|milliard(?:en|e|s)?\b)"
    pattern = (
        rf"(?<!\w)(?P<before>{code})[ \t]*(?P<a>{_PLAIN_NUMBER})(?:[ \t]*(?P<prefix_scale>{scale}))?"
        rf"|(?<!\d)(?P<b>{_PLAIN_NUMBER})[ \t]*(?:(?P<suffix_scale>{scale})[ \t]+(?:de[ \t]+|d['’])?)?"
        rf"(?P<after>{code})(?!\w)"
    )
    for match in re.finditer(pattern, unicodedata.normalize("NFKC", text), re.IGNORECASE):
        currency = (match["before"] or match["after"]).upper().replace("€", "EUR")
        magnitude = match["prefix_scale"] or match["suffix_scale"]
        if magnitude:
            currency += " billion" if magnitude.casefold().startswith(("mrd", "milliard")) else " million"
        values = decimal_interpretations(match["a"] or match["b"])
        if values:
            yield match, (currency, values)


def _currency_signatures(text: str) -> Counter:
    return Counter(pair for _, pair in _money(text))


def _named_amounts(text: str) -> dict[str, Counter]:
    # Compare only unambiguous local associations with a shared explicit label.
    result = {}
    text = unicodedata.normalize("NFKC", text)
    name = r"([A-ZÀ-ÖØ-Þ][\w’-]*)"
    for match, pair in _money(text):
        after = re.match(r"\s+(?:für|pour|à|an)\s+" + name + r"\b", text[match.end():])
        before = re.search(r"\b" + name + r"\s*(?::|erhält|reçoit|bekommt|paie|zahlt)\s*$", text[:match.start()])
        label = after or before
        if label:
            result.setdefault(label[1].casefold(), Counter())[pair] += 1
    return result


def _percentage_signatures(text: str) -> Counter:
    values = Counter()
    for match in re.finditer(rf"(?P<amount>{_PLAIN_NUMBER})\s*%", text):
        interpretations = decimal_interpretations(match.group("amount"))
        if interpretations:
            values[interpretations] += 1
    return values


def _format_interpretations(values: frozenset[Decimal]) -> str:
    return " / ".join(str(value) for value in sorted(values))


_PRESENTATION_HYPHENS = str.maketrans(
    {"‐": "-", "‑": "-", "‒": "-", "–": "-", "—": "-", "−": "-"}
)


def _literal_match_text(text: str) -> str:
    """Normalize presentation-only Unicode differences for contractual literals."""
    normalized = unicodedata.normalize("NFKC", text).translate(_PRESENTATION_HYPHENS)
    normalized = normalized.replace("’", "'").casefold()
    return " ".join(normalized.split())


def _integrity_tokens(text: str) -> set[str]:
    """Extract source tokens whose literal preservation is part of the translation contract."""
    # Dates may be rendered in locale-equivalent target-language wording (for
    # example 03.11.2026 -> 3 novembre 2026), so only identifiers whose
    # literal spelling is itself contractual are enforced here. Normalize
    # presentation-only Unicode hyphen/space variants before extraction so the
    # source and translated identifier contract uses the same canonical form.
    normalized_text = _literal_match_text(text).upper()
    patterns = (
        r"\b[A-Z]{2}\d{2}[A-Z0-9 ]{10,30}\b",
        r"\b(?=[A-Z0-9_-]*[A-Z])(?=[A-Z0-9_-]*\d)[A-Z][A-Z0-9]*(?:[-_][A-Z0-9]+)+\b",
    )
    found: set[str] = set()
    for pattern in patterns:
        found.update(
            match.group(0).strip()
            for match in re.finditer(pattern, normalized_text, re.IGNORECASE)
        )
    return found


# Compare the same calendar value across written German/French dates before
# comparing the remaining numbers. Reject unsupported/invalid dates rather than
# falsely treating 03.11.2026 and 4 novembre 2026 as equivalent.
_DATE_MONTHS = {
    "januar": 1, "janvier": 1, "jan": 1, "janv": 1,
    "februar": 2, "février": 2, "fevrier": 2, "feb": 2, "febr": 2, "fév": 2, "févr": 2, "fev": 2, "fevr": 2,
    "märz": 3, "maerz": 3, "mars": 3, "mär": 3, "mrz": 3,
    "april": 4, "avril": 4, "apr": 4, "avr": 4,
    "mai": 5, "may": 5,
    "juni": 6, "juin": 6, "jun": 6,
    "juli": 7, "juillet": 7, "jul": 7, "juil": 7,
    "august": 8, "août": 8, "aout": 8, "aug": 8,
    "september": 9, "septembre": 9, "sep": 9, "sept": 9,
    "oktober": 10, "octobre": 10, "okt": 10, "oct": 10,
    "november": 11, "novembre": 11, "nov": 11,
    "dezember": 12, "décembre": 12, "decembre": 12, "dez": 12, "déc": 12, "dec": 12,
}
_DATE_MONTH_WORDS = "|".join(sorted((re.escape(w) for w in _DATE_MONTHS), key=len, reverse=True))
_DATE_PATTERNS = (
    re.compile(r"(?<![\w-])(?P<day>\d{1,2})\.(?P<month>\d{1,2})\.(?P<year>\d{4})(?![\w-])"),
    re.compile(r"(?<![\w-])(?P<year>\d{4})-(?P<month>\d{2})-(?P<day>\d{2})(?![\w-])"),
    re.compile(
        rf"(?<![\w-])(?P<day>\d{{1,2}})(?:\.|er)?\s+(?P<month>{_DATE_MONTH_WORDS})\.?\s+(?P<year>\d{{4}})(?![\w-])",
        re.IGNORECASE,
    ),
)


def _date_numbers(text: str) -> tuple[Counter[tuple[int, int, int]], str]:
    """Return recognized real dates and remaining source text, preserving unknowns."""
    dates: Counter[tuple[int, int, int]] = Counter()
    occupied: list[tuple[int, int]] = []
    for pattern in _DATE_PATTERNS:
        for match in pattern.finditer(text):
            if any(match.start() < end and start < match.end() for start, end in occupied):
                continue
            month_text = match.group("month").casefold()
            month = _DATE_MONTHS.get(month_text)
            if month is None:
                month = int(month_text)
            try:
                day = int(match.group("day"))
                year = int(match.group("year"))
                date(year, month, day)
            except ValueError:
                continue
            dates[(year, month, day)] += 1
            occupied.append(match.span())
    remainder = list(text)
    for start, end in occupied:
        remainder[start:end] = " " * (end - start)
    return dates, "".join(remainder)


# Minute-bearing clock renderings only: 14:30, 14h30, 14 h 30 and Swiss 14.30 Uhr.
# Hour-only forms (14 Uhr, 14 h, 14h) stay plain numbers so they also match
# durations such as 8 Stunden -> 8 h.
_CLOCK_PATTERNS = (
    re.compile(r"(?<![\w.,-])(?P<hour>[01]?\d|2[0-3])\s*(?::|h)\s*(?P<minute>[0-5]\d)(?!\w)", re.IGNORECASE),
    re.compile(r"(?<![\w.,-])(?P<hour>[01]?\d|2[0-3])\.(?P<minute>[0-5]\d)(?=\s*uhr\b)", re.IGNORECASE),
)


def _clock_numbers(text: str) -> tuple[Counter[tuple[int, int]], str]:
    values: Counter[tuple[int, int]] = Counter()
    remainder = list(text)
    for pattern in _CLOCK_PATTERNS:
        for match in pattern.finditer("".join(remainder)):
            values[(int(match.group("hour")), int(match.group("minute")))] += 1
            remainder[match.start():match.end()] = " " * (match.end() - match.start())
    return values, "".join(remainder)


# A stand-alone value: digits with in-number separators, or space-grouped
# thousands (10 450.00, 1 250). Unlike _NUMBER_TOKEN, a separator followed by a
# space ("2025, 1200", "Art. 5, 6") ends the value, so list punctuation that
# differs between DE and FR cannot merge two numbers into one.
_PLAIN_NUMBER = r"\d{1,3}(?:[ \u00a0\u202f]\d{3})+(?:[.,]\d+)?|\d+(?:[.,'’]\d+)*"
# Ordinal and hour suffixes that a translation adds or drops: 1er, 2e, 2ème, 9h.
_NUMBER_SUFFIX = r"(?:ère|ere|er|re|ème|eme|e|h)?"


def _number_signatures(text: str) -> Counter[frozenset[Decimal]]:
    """Protect plain numeric magnitudes, including article numbers and durations."""
    values: Counter[frozenset[Decimal]] = Counter()
    # Identifiers are checked separately; their embedded digits are not stand-alone values.
    normalized = _literal_match_text(text)
    for token in sorted(_integrity_tokens(normalized), key=len, reverse=True):
        normalized = normalized.replace(_literal_match_text(token), " ")
    for match in re.finditer(
        rf"(?<![\w-])(?P<amount>{_PLAIN_NUMBER}){_NUMBER_SUFFIX}(?![\w-])", normalized
    ):
        possible = decimal_interpretations(match.group("amount"))
        if possible:
            values[possible] += 1
    return values


def _value(number: int) -> frozenset[Decimal]:
    return frozenset({Decimal(number)})


def _plain_number_mismatch(source: str, target: str) -> str | None:
    """Compare dates, clock times and remaining numbers as multisets.

    The target may render a value in a different but equivalent form (an hour-only
    "14 Uhr" for "14:00", a written month for an abbreviated one), so the day/year
    of target dates and the hour/minute of target clock times also count as
    available plain numbers. A source value is never satisfied twice.
    """
    source_dates, source_rest = _date_numbers(source)
    target_dates, target_rest = _date_numbers(target)
    if source_dates - target_dates:
        return "source calendar date missing or changed in translation"
    source_clocks, source_rest = _clock_numbers(source_rest)
    target_clocks, target_rest = _clock_numbers(target_rest)
    available = _number_signatures(target_rest)
    for (year, _month, day), count in target_dates.items():
        available[_value(day)] += count
        available[_value(year)] += count
    for (hour, minute), count in target_clocks.items():
        available[_value(hour)] += count
        available[_value(minute)] += count
    for (hour, minute), count in (source_clocks - target_clocks).items():
        if minute != 0 or available[_value(hour)] < count:
            return "source clock time missing or changed in translation"
        available[_value(hour)] -= count
    if _number_signatures(source_rest) - available:
        return "source numeric value missing or changed in translation"
    return None


def literal_integrity_mismatch(source: str, target: str) -> str | None:
    target_folded = _literal_match_text(target)
    for token in sorted(_integrity_tokens(source)):
        normalized = _literal_match_text(token)
        if normalized not in target_folded:
            return f"source token missing from translation ({token})"
    source, target = _canonical_units(source), _canonical_units(target)
    missing_currency = _currency_signatures(source) - _currency_signatures(target)
    if missing_currency:
        code, interpretations = min(
            missing_currency, key=lambda item: (item[0], tuple(sorted(item[1])))
        )
        return (
            "source currency amount missing from translation "
            f"({code} {_format_interpretations(interpretations)})"
        )
    if _currency_signatures(target) - _currency_signatures(source):
        return "unexpected currency amount added in translation"
    source_labels, target_labels = _named_amounts(source), _named_amounts(target)
    for name in source_labels.keys() & target_labels.keys():
        if source_labels[name] != target_labels[name]:
            return "currency amount assigned to a different recipient"
    missing_percentages = _percentage_signatures(source) - _percentage_signatures(target)
    if missing_percentages:
        interpretations = min(
            missing_percentages, key=lambda item: tuple(sorted(item))
        )
        return (
            "source percentage missing from translation "
            f"({_format_interpretations(interpretations)}%)"
        )
    if _percentage_signatures(target) - _percentage_signatures(source):
        return "unexpected percentage added in translation"
    return _plain_number_mismatch(source, target)


def translation_integrity_error(body: dict) -> str | None:
    model_id = body.get("model")
    wrapper = WRAPPERS.get(model_id)
    if wrapper is None:
        return None
    messages = body.get("messages")
    source = _source_text(_latest_text(messages, "user"), wrapper)
    target = _latest_text(messages, "assistant")
    if not source or not target:
        return None
    return modality_mismatch(source, target, model_id) or literal_integrity_mismatch(source, target)


def swiss_german_spelling(text: str) -> str:
    """Swiss Standard German never uses the sharp s; ss/SS is always the correct form."""
    return text.replace("ẞ", "SS").replace("ß", "ss")


# Open WebUI 0.14.3 removes per-message ``files`` before filter inlets run
# (``process_messages_with_output``). On saved chats with built-in tools it
# first replays the references into the user text as this block.
ATTACHED_FILES_MARKER = "<attached_files>"
ATTACHMENT_REFUSAL = (
    "Dateien und Dokumente werden für die Übersetzung nicht angenommen. Bitte den Text direkt einfügen. / "
    "Les fichiers et documents ne sont pas acceptés pour la traduction. Veuillez coller le texte directement. "
    "(BC-250 translation attachment is not supported; paste the source text.)"
)


def _carries_attached_files_block(content) -> bool:
    if isinstance(content, str):
        return content.startswith(ATTACHED_FILES_MARKER)
    if isinstance(content, list):
        return any(
            isinstance(part, dict)
            and isinstance(part.get("text"), str)
            and part["text"].startswith(ATTACHED_FILES_MARKER)
            for part in content
        )
    return False


MAX_SOURCE_CHARS = 4500
MAX_SOURCE_BYTES = 6000
WITHHELD = "Translation withheld: BC-250 detected a possible translation integrity mismatch"


def _display_text(message: dict) -> str:
    return "".join(
        part.get("text") or "" for item in message.get("output") or []
        if isinstance(item, dict) and item.get("type") == "message"
        for part in item.get("content") or []
        if isinstance(part, dict) and part.get("type") == "output_text"
    )


def _publish(message: dict, text: str) -> None:
    # Translation is text-only. Replace all output segments, including stale deltas,
    # instead of leaving unchecked text in a second message or reasoning item.
    message["content"] = text
    message["output"] = [{"type": "message", "role": "assistant", "status": "completed",
                          "content": [{"type": "output_text", "text": text}]}]


class Filter:
    async def inlet(self, body: dict, __metadata__: dict | None = None) -> dict:
        model_id = body.get("model")
        wrapper = WRAPPERS.get(model_id)
        if wrapper is None:
            raise ValueError(
                f"BC-250 translation direction filter attached to unexpected model: {model_id!r}"
            )

        messages = body.get("messages")
        if not isinstance(messages, list):
            raise TypeError("BC-250 translation role requires a messages list")
        # Open WebUI attachment/RAG content is not in the typed message that the
        # outlet integrity guard can verify. Fail closed instead of translating
        # an unbounded selection of retrieved chunks as if it were the document.
        if body.get("files") or body.get("sources") or (isinstance(__metadata__, dict) and __metadata__.get("files")):
            raise ValueError(ATTACHMENT_REFUSAL)
        if any(
            isinstance(message, dict)
            and (
                message.get("files")
                or message.get("sources")
                or (message.get("role") == "user" and _carries_attached_files_block(message.get("content")))
            )
            for message in messages
        ):
            raise ValueError(ATTACHMENT_REFUSAL)

        for message in reversed(messages):
            if not isinstance(message, dict) or message.get("role") != "user":
                continue
            content = message.get("content")
            if not isinstance(content, str):
                raise TypeError("BC-250 translation role requires a text-only user message")
            source = _source_text(content, wrapper)
            if not source.strip():
                raise ValueError("Bitte Text einfügen. / Veuillez coller le texte.")
            if len(source) > MAX_SOURCE_CHARS or len(source.encode("utf-8")) > MAX_SOURCE_BYTES:
                raise ValueError(
                    "Bitte den Text in kürzere Abschnitte teilen. / Veuillez diviser le texte en extraits "
                    "plus courts (max. 4 500 caractères / 6 000 octets UTF-8)."
                )
            # Preserve the product system message. Drop prior translations, examples and tools.
            body["messages"] = [m for m in messages if isinstance(m, dict) and m.get("role") == "system"]
            body["messages"].append({**message, "content": wrapper + source})
            return body

        raise ValueError("BC-250 translation role requires a user message")

    async def outlet(self, body: dict) -> dict:
        if body.get("model") not in WRAPPERS:
            return body
        messages = body.get("messages") or []
        if not messages or messages[-1].get("role") != "assistant":
            return body
        reply = messages[-1]
        if body.get("id") and reply.get("id") and reply["id"] != body["id"]:
            return body
        try:
            visible = _display_text(reply)
            content = reply.get("content") or visible
            if not isinstance(content, str):
                content = ""
            reply["content"] = content
            source = _latest_text(messages, "user")
            if not source.strip() or not content.strip():
                problem = "missing source or empty translation"
            elif reply.get("output") and visible.strip() != content.strip():
                problem = "inconsistent displayed translation"
            else:
                problem = translation_integrity_error(body)
            reason = str(reply.get("finish_reason") or "").strip().lower()
            usage = reply.get("usage") or (reply.get("info") or {}).get("usage") or {}
            # Some adapters report stop even on exhaustion.
            at_limit = any(isinstance(usage.get(key), (int, float)) and usage[key] >= 2048
                           for key in ("completion_tokens", "output_tokens", "eval_count"))
            if reason != "stop" or at_limit:
                problem = problem or "translation incomplete or completion unverified"
            if not problem and body["model"] == FR_DE_MODEL:
                content = swiss_german_spelling(content)
        except Exception as exc:
            # An exception escaping an OWUI outlet can expose the unchecked
            # original. Do not include document text or exception details in logs.
            logging.getLogger(__name__).exception(
                "BC-250 translation integrity check failed (%s)", type(exc).__name__, exc_info=False
            )
            problem = "integrity check failed"
        if problem:
            content = (
                f"{WITHHELD} ({problem}).\n\n"
                "Übersetzung zurückgehalten. Der Text ist möglicherweise unvollständig oder fehlerhaft. "
                "Bitte in kürzeren Abschnitten erneut versuchen und Angaben prüfen.\n"
                "Traduction retenue. Le texte peut être incomplet ou incorrect. Réessayez par extraits "
                "plus courts et vérifiez les données."
            )
        _publish(reply, content)
        return body
