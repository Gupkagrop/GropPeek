"""Сравнение ответов провайдеров (консенсус) и сборка промпта для режима судьи."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from grop_peek.config import OutputFormat
from grop_peek.history import ProviderResult

ConsensusKind = Literal["match", "mismatch", "unknown"]

_LEADING_ANSWER_RE = re.compile(r"^\s*ответ\s*:\s*", re.IGNORECASE)
_PUNCT_RE = re.compile(r"[^\w\s]|_")
_BARE_OPTION_RE = re.compile(
    r"^(?:(?:вариант|option|choice|пункт|буква|номер)\s*)?"
    r"(?:№|#)?\s*\(?([a-zа-яё]|\d{1,2})\)?[\.\):]?$",
    re.IGNORECASE,
)
_PREFIX_WORD_OPTION_RE = re.compile(
    r"^(?:вариант|option|choice|пункт|номер)\s+(?:№|#)?([a-zа-яё]|\d{1,2})(?:\b|[\)\.:—-])",
    re.IGNORECASE,
)
_PREFIX_PUNCT_OPTION_RE = re.compile(
    r"^([a-zа-яё]|\d{1,2})\s*(?:[\)\.:—-]\s+|\s+\()",
    re.IGNORECASE,
)
_CYRILLIC_LOOKALIKES = str.maketrans(
    {
        "а": "a",
        "в": "b",
        "с": "c",
        "е": "e",
        "н": "h",
        "к": "k",
        "м": "m",
        "о": "o",
        "р": "p",
        "т": "t",
        "х": "x",
        "у": "y",
    }
)


@dataclass(frozen=True)
class ConsensusReport:
    """Результат проверки согласованности ответов провайдеров."""

    kind: ConsensusKind
    label: str
    detail: str


def _strip_answer_prefix(text: str) -> str:
    return _LEADING_ANSWER_RE.sub("", text.strip())


def _normalize_text(text: str) -> str:
    cleaned = _strip_answer_prefix(text).lower()
    without_punct = _PUNCT_RE.sub(" ", cleaned)
    return " ".join(without_punct.split())


def _extract_option_token(text: str) -> tuple[str | None, bool]:
    stripped = _strip_answer_prefix(text).strip().lower()
    bare_match = _BARE_OPTION_RE.match(stripped)
    if bare_match is not None:
        return bare_match.group(1).translate(_CYRILLIC_LOOKALIKES), True
    word_match = _PREFIX_WORD_OPTION_RE.match(stripped)
    if word_match is not None:
        return word_match.group(1).translate(_CYRILLIC_LOOKALIKES), False
    punct_match = _PREFIX_PUNCT_OPTION_RE.match(stripped)
    if punct_match is not None:
        return punct_match.group(1).translate(_CYRILLIC_LOOKALIKES), False
    return None, False


def _short_texts_match(raw_a: str, raw_b: str) -> bool:
    opt_a, bare_a = _extract_option_token(raw_a)
    opt_b, bare_b = _extract_option_token(raw_b)
    if opt_a is not None and opt_b is not None:
        if bare_a or bare_b:
            return opt_a == opt_b
        if opt_a != opt_b:
            return False

    norm_a = _normalize_text(raw_a)
    norm_b = _normalize_text(raw_b)
    if not norm_a or not norm_b:
        return False
    if norm_a == norm_b:
        return True

    tokens_a = set(norm_a.split())
    tokens_b = set(norm_b.split())
    union = tokens_a | tokens_b
    if not union:
        return False
    jaccard = len(tokens_a & tokens_b) / len(union)
    return jaccard >= 0.75


def evaluate_consensus(
    results: Sequence[ProviderResult],
    output_format: OutputFormat,
) -> ConsensusReport:
    """Оценивает совпадение или расхождение успешных ответов провайдеров."""
    ok_results = [res for res in results if res.ok]
    if len(ok_results) < 2:
        return ConsensusReport(
            kind="unknown",
            label="Нет сравнения",
            detail="Недостаточно успешных ответов провайдеров для сравнения.",
        )

    if output_format in ("detailed", "raw"):
        normalized = [_normalize_text(res.text) for res in ok_results]
        if normalized[0] and all(item == normalized[0] for item in normalized[1:]):
            return ConsensusReport(
                kind="match",
                label="✓ Совпали",
                detail="Нормализованные ответы провайдеров полностью совпали.",
            )
        return ConsensusReport(
            kind="unknown",
            label="Сравнение недоступно",
            detail="Для развёрнутого или raw-формата автоматическое сближение не выполняется.",
        )

    first = ok_results[0].text
    for other in ok_results[1:]:
        if not _short_texts_match(first, other.text):
            return ConsensusReport(
                kind="mismatch",
                label="≠ Расходятся",
                detail="Ответы провайдеров различаются по смыслу или варианту выбора.",
            )

    return ConsensusReport(
        kind="match",
        label="✓ Совпали",
        detail="Краткие ответы провайдеров согласованы.",
    )


def build_judge_prompt(
    original_prompt: str,
    results: Sequence[ProviderResult],
    output_format: OutputFormat,
) -> str:
    """Формирует нейтральный промпт судьи для сверки ответов с исходными данными."""
    format_instructions: dict[OutputFormat, str] = {
        "short": "Итоговый вердикт выведи строго одной строкой в формате: Ответ: <краткий ответ>.",
        "detailed": (
            "Итоговый вердикт выведи в структурированном формате Markdown "
            "(с блоками кода при необходимости) кратко и по делу."
        ),
        "raw": (
            "Выведи только итоговый чистый результат (текст, перевод или формулу) "
            "без префикса 'Ответ:' и без пояснений."
        ),
    }

    answers_lines: list[str] = []
    for idx, res in enumerate(results, start=1):
        if res.ok:
            body = res.text.strip() or "<пустой ответ>"
            answers_lines.append(f"{idx}. Провайдер {res.provider} ({res.model}):\n{body}")
        else:
            err = res.error or "ошибка выполнения"
            answers_lines.append(
                f"{idx}. Провайдер {res.provider} ({res.model}): [неудачно: {err}]"
            )

    answers_block = "\n\n".join(answers_lines) if answers_lines else "Ответы отсутствуют."
    base_prompt = original_prompt.strip() or "Проанализируй исходный ввод."

    return (
        "Выступи как нейтральный проверяющий судья. "
        "Сравни ответы провайдеров ниже с исходным изображением/текстом и заданием пользователя, "
        "выяви неточности или галлюцинации и определи правильный итоговый ответ.\n\n"
        f"Исходное задание пользователя:\n{base_prompt}\n\n"
        f"Ответы провайдеров для проверки:\n{answers_block}\n\n"
        f"Требование к формату вердикта:\n{format_instructions[output_format]}"
    )
