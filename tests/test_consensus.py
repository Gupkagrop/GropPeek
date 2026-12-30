"""Юнит-тесты оценки консенсуса ответов и генерации промпта судьи."""

from __future__ import annotations

from grop_peek.consensus import (
    ConsensusReport,
    build_judge_prompt,
    evaluate_consensus,
)
from grop_peek.history import ProviderResult


def _ok(provider: str, text: str) -> ProviderResult:
    return ProviderResult(
        provider=provider, model=f"{provider}-model", ok=True, text=text, duration_ms=100
    )


def _err(provider: str, error: str = "fail") -> ProviderResult:
    return ProviderResult(
        provider=provider,
        model=f"{provider}-model",
        ok=False,
        text="",
        duration_ms=100,
        error=error,
    )


def test_consensus_unknown_when_fewer_than_two_ok_results() -> None:
    report_empty = evaluate_consensus([], "short")
    assert isinstance(report_empty, ConsensusReport)
    assert report_empty.kind == "unknown"

    report_one = evaluate_consensus([_ok("agy", "Ответ: 42"), _err("codex")], "short")
    assert report_one.kind == "unknown"


def test_consensus_short_exact_option_and_jaccard_match() -> None:
    exact = evaluate_consensus(
        [_ok("agy", "Ответ: Париж!"), _ok("codex", "  париж ")],
        "short",
    )
    assert exact.kind == "match"
    assert exact.label == "✓ Совпали"

    option_match = evaluate_consensus(
        [_ok("agy", "Ответ: вариант B"), _ok("codex", "B.")],
        "short",
    )
    assert option_match.kind == "match"
    assert option_match.label == "✓ Совпали"

    option_with_text_match = evaluate_consensus(
        [_ok("agy", "Ответ: B) Париж"), _ok("codex", "b")],
        "short",
    )
    assert option_with_text_match.kind == "match"

    # Jaccard = 3 / 4 = 0.75 -> match
    jaccard_match = evaluate_consensus(
        [
            _ok("agy", "Столица Франции город Париж"),
            _ok("codex", "Париж столица Франции"),
        ],
        "short",
    )
    assert jaccard_match.kind == "match"


def test_consensus_short_mismatch() -> None:
    diff_options = evaluate_consensus(
        [_ok("agy", "Ответ: вариант B"), _ok("codex", "Ответ: вариант C")],
        "short",
    )
    assert diff_options.kind == "mismatch"
    assert diff_options.label == "≠ Расходятся"

    diff_text = evaluate_consensus(
        [_ok("agy", "Ответ: 42"), _ok("codex", "Ответ: 43")],
        "short",
    )
    assert diff_text.kind == "mismatch"
    assert diff_text.label == "≠ Расходятся"

    # Обе выбрали B, но с разным текстом -> не должны считаться совпавшими
    diff_option_body = evaluate_consensus(
        [_ok("agy", "B) Париж"), _ok("codex", "B) Берлин")],
        "short",
    )
    assert diff_option_body.kind == "mismatch"


def test_consensus_detailed_and_raw_behavior() -> None:
    detailed_same = evaluate_consensus(
        [_ok("agy", "Ошибка: KeyError в строке 10."), _ok("codex", "ошибка keyerror в строке 10")],
        "detailed",
    )
    assert detailed_same.kind == "match"
    assert detailed_same.label == "✓ Совпали"

    detailed_diff = evaluate_consensus(
        [_ok("agy", "Используйте dict.get()"), _ok("codex", "Проверьте наличие ключа заранее")],
        "detailed",
    )
    assert detailed_diff.kind == "unknown"

    raw_diff = evaluate_consensus(
        [_ok("agy", "Привет"), _ok("codex", "Здравствуйте")],
        "raw",
    )
    assert raw_diff.kind == "unknown"


def test_build_judge_prompt_includes_answers_and_format_guidance() -> None:
    results = [
        _ok("agy", "Ответ: B"),
        _ok("codex", "Ответ: C"),
    ]
    prompt_short = build_judge_prompt("Выбери верный вариант", results, "short")
    assert "Выбери верный вариант" in prompt_short
    assert "agy" in prompt_short
    assert "codex" in prompt_short
    assert "Ответ: B" in prompt_short
    assert "Ответ: C" in prompt_short
    assert "Ответ:" in prompt_short

    prompt_detailed = build_judge_prompt("Найди баг", results, "detailed")
    assert "Markdown" in prompt_detailed

    prompt_raw = build_judge_prompt("Распознай текст", results, "raw")
    assert "без" in prompt_raw.lower()


def test_consensus_normalizes_cyrillic_lookalike_options() -> None:
    assert (
        evaluate_consensus([_ok("agy", "Ответ: B"), _ok("codex", "Ответ: В")], "short").kind
        == "match"
    )
    assert evaluate_consensus([_ok("agy", "A"), _ok("codex", "А")], "short").kind == "match"
    assert evaluate_consensus([_ok("agy", "C"), _ok("codex", "С")], "short").kind == "match"
    assert (
        evaluate_consensus([_ok("agy", "Вариант Р"), _ok("codex", "p.")], "short").kind == "match"
    )


def test_consensus_matches_bare_token_with_parenthetical_explanation() -> None:
    assert (
        evaluate_consensus(
            [_ok("agy", "Ответ: 42"), _ok("codex", "Ответ: 42 (сорок два)")],
            "short",
        ).kind
        == "match"
    )
    assert (
        evaluate_consensus(
            [_ok("agy", "Ответ: B (Париж)"), _ok("codex", "Ответ: В")],
            "short",
        ).kind
        == "match"
    )
    assert (
        evaluate_consensus(
            [_ok("agy", "Ответ: 42 (сорок)"), _ok("codex", "Ответ: 43 (сорок)")],
            "short",
        ).kind
        == "mismatch"
    )
    assert (
        evaluate_consensus([_ok("agy", "B) Париж"), _ok("codex", "B) Берлин")], "short").kind
        == "mismatch"
    )
