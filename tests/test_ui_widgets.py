"""Модульные тесты виджетов оверлея, селектора области и буфера обмена."""

from __future__ import annotations

import os
from typing import cast
from unittest.mock import MagicMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, QUrl
from PySide6.QtGui import QClipboard, QEnterEvent, QImage
from PySide6.QtWidgets import QApplication

from grop_peek.history import ProviderResult
from grop_peek.ui.clipboard_input import _restore_clipboard, _snapshot_clipboard
from grop_peek.ui.overlay import AnswerOverlay, is_safe_external_url
from grop_peek.ui.region_selector import logical_rect_to_physical


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    """Возвращает общий offscreen-экземпляр QApplication."""
    app = QApplication.instance()
    if app is None:
        return QApplication([])
    return cast(QApplication, app)


def test_logical_rect_to_physical_scales_and_offsets() -> None:
    """Проверяет пересчёт координат для 100%, 125%, 150% и смещённого монитора."""
    assert logical_rect_to_physical(100, 50, 400, 300, 0, 0, 1.0) == (100, 50, 400, 300)
    assert logical_rect_to_physical(0, 0, 1536, 960, 0, 0, 1.25) == (0, 0, 1920, 1200)
    assert logical_rect_to_physical(10, 20, 100, 200, 0, 0, 1.5) == (15, 30, 150, 300)
    # Вторичный монитор слева с DPR 1.25 и смещением screen_left=-1920, screen_top=-100
    assert logical_rect_to_physical(-1820, 0, 200, 100, -1920, -100, 1.25) == (
        -1795,
        25,
        250,
        125,
    )
    # Минимальный размер — 1x1 физический пиксель
    assert logical_rect_to_physical(0, 0, 0, 0, 0, 0, 1.0) == (0, 0, 1, 1)


def test_is_safe_external_url() -> None:
    """Разрешает только http и https ссылки."""
    assert is_safe_external_url(QUrl("https://example.com/path")) is True
    assert is_safe_external_url(QUrl("http://example.com")) is True
    assert is_safe_external_url(QUrl("HTTPS://EXAMPLE.COM")) is True
    assert is_safe_external_url(QUrl("file:///C:/Windows/System32/cmd.exe")) is False
    assert is_safe_external_url(QUrl("javascript:alert(1)")) is False
    assert is_safe_external_url(QUrl("cmd:calc")) is False
    assert is_safe_external_url(QUrl("http:")) is False
    assert is_safe_external_url(QUrl("https://")) is False
    assert is_safe_external_url(QUrl("")) is False


def test_overlay_cursor_anchor_stability(qapp: QApplication) -> None:
    """Позиция cursor не прыгает при обновлении карточек после первого показа."""
    del qapp
    overlay = AnswerOverlay()
    try:
        with patch("grop_peek.ui.overlay.QCursor.pos", return_value=QPoint(100, 100)):
            overlay.show_loading(
                "Тест",
                [("agy", "m1")],
                "cursor",
                0.9,
                10,
                clear_position=True,
            )
            initial_pos = overlay.pos()

        with patch("grop_peek.ui.overlay.QCursor.pos", return_value=QPoint(500, 400)):
            overlay.update_result(
                ProviderResult(provider="agy", model="m1", ok=True, text="Ответ", duration_ms=100)
            )
            overlay.mark_finished()
            assert overlay.pos() == initial_pos
    finally:
        overlay.dismiss()


def test_overlay_hover_pauses_and_resumes_hide_timer(qapp: QApplication) -> None:
    """Наведение мыши останавливает таймер автоскрытия, уход — запускает снова."""
    del qapp
    overlay = AnswerOverlay()
    try:
        overlay.show_loading("Тест", [("agy", "m1")], "top_right", 0.9, 5, clear_position=True)
        overlay.mark_finished()
        assert overlay._hide_timer.isActive()

        enter = QEnterEvent(QPointF(10, 10), QPointF(10, 10), QPointF(10, 10))
        overlay.enterEvent(enter)
        assert not overlay._hide_timer.isActive()

        # При наведении новые завершения не запускают таймер
        overlay.mark_finished()
        assert not overlay._hide_timer.isActive()

        overlay.leaveEvent(QEvent(QEvent.Type.Leave))
        assert overlay._hide_timer.isActive()
    finally:
        overlay.dismiss()


def test_overlay_resets_hovered_on_dismiss_and_hide(qapp: QApplication) -> None:
    """Флаг наведения сбрасывается при dismiss()/hide(), не ломая автоскрытие."""
    del qapp
    overlay = AnswerOverlay()
    try:
        enter = QEnterEvent(QPointF(10, 10), QPointF(10, 10), QPointF(10, 10))

        overlay.show_loading("Тест", [("agy", "m1")], "top_right", 0.9, 5, clear_position=True)
        overlay.enterEvent(enter)
        overlay.dismiss()
        overlay.show_loading("Тест 2", [("agy", "m1")], "top_right", 0.9, 5, clear_position=True)
        overlay.mark_finished()
        assert overlay._hide_timer.isActive() is True

        overlay.enterEvent(enter)
        overlay.hide()
        overlay.show_loading("Тест 3", [("agy", "m1")], "top_right", 0.9, 5, clear_position=True)
        overlay.mark_finished()
        assert overlay._hide_timer.isActive() is True
    finally:
        overlay.dismiss()


def test_overlay_mark_provider_cancelled(qapp: QApplication) -> None:
    """Отменённая карточка показывает приглушённый статус и скрывает кнопки копирования."""
    del qapp
    overlay = AnswerOverlay()
    try:
        overlay.show_loading("Тест", [("codex", "m2")], "top_right", 0.9, 0, clear_position=True)
        overlay.update_result(
            ProviderResult(provider="codex", model="m2", ok=True, text="ok", duration_ms=50)
        )
        card = overlay._cards["codex"]
        assert not card._copy_btn.isHidden()

        overlay.mark_provider_cancelled("codex", "Отменено пользователем")
        assert card._status.text() == "Остановлен"
        assert card._body.text() == "Отменено пользователем"
        assert card._copy_btn.isHidden()
        assert card._copy_code_btn.isHidden()
    finally:
        overlay.dismiss()


def test_overlay_show_results_flags(qapp: QApplication) -> None:
    """Флаги show_followup и show_add_shot управляют видимостью и доступностью элементов."""
    del qapp
    overlay = AnswerOverlay()
    try:
        results = [ProviderResult(provider="agy", model="m1", ok=True, text="42", duration_ms=80)]
        overlay.show_results(
            "История",
            results,
            "top_right",
            0.9,
            0,
            show_followup=False,
            show_add_shot=False,
        )
        assert overlay._followup_bar.isHidden()
        assert overlay._add_shot_btn.isHidden()
        assert not overlay._add_shot_btn.isEnabled()

        overlay.show_results(
            "История",
            results,
            "top_right",
            0.9,
            0,
            show_followup=True,
            show_add_shot=True,
        )
        assert not overlay._followup_bar.isHidden()
        assert not overlay._add_shot_btn.isHidden()
        assert overlay._add_shot_btn.isEnabled()
    finally:
        overlay.dismiss()


def test_overlay_update_source_and_focus_followup_preserves_state(qapp: QApplication) -> None:
    """Обновление источника после +Скрин сохраняет карточки и закрепляет оверлей."""
    del qapp
    overlay = AnswerOverlay()
    try:
        overlay.show_loading("Тест", [("agy", "m1")], "top_right", 0.9, 10, clear_position=True)
        overlay.update_result(
            ProviderResult(provider="agy", model="m1", ok=True, text="Первый ответ", duration_ms=50)
        )
        card = overlay._cards["agy"]

        overlay.update_source_and_focus_followup(
            "2 скрина", can_add_more=False, focus_followup=True
        )
        assert overlay._cards["agy"] is card
        assert card._body.text() == "Первый ответ"
        assert overlay._source_badge.text() == "2 скрина"
        assert not overlay._source_badge.isHidden()
        assert not overlay._add_shot_btn.isEnabled()
        assert overlay._pinned is True
        assert overlay._followup_input.placeholderText() == (
            "Скрин добавлен — введи вопрос и нажми Enter…"
        )

        overlay.dismiss()
        assert overlay._followup_input.placeholderText() == "Уточнить вопрос… (Enter)"

        overlay.update_source_and_focus_followup(
            "3 скрина", can_add_more=True, focus_followup=False
        )
        overlay.show_loading("Новый", [("agy", "m1")], "top_right", 0.9, 10, clear_position=True)
        assert overlay._followup_input.placeholderText() == "Уточнить вопрос… (Enter)"
    finally:
        overlay.dismiss()


def test_overlay_browser_disables_automatic_external_links(qapp: QApplication) -> None:
    """QTextBrowser не открывает ссылки напрямую и фильтрует опасные схемы."""
    del qapp
    overlay = AnswerOverlay()
    try:
        overlay.show_loading(
            "Тест",
            [("agy", "m1")],
            "top_right",
            0.9,
            0,
            output_format="detailed",
            clear_position=True,
        )
        card = overlay._cards["agy"]
        assert card._browser.openExternalLinks() is False

        with patch("grop_peek.ui.overlay.QDesktopServices.openUrl") as open_url:
            card._on_anchor_clicked(QUrl("file:///etc/passwd"))
            open_url.assert_not_called()

            safe_url = QUrl("https://example.com")
            card._on_anchor_clicked(safe_url)
            open_url.assert_called_once_with(safe_url)
    finally:
        overlay.dismiss()


def test_clipboard_snapshot_and_restore_preserves_unknown_formats() -> None:
    """Пустой по тексту/картинке буфер с иными MIME-форматами не очищается."""
    clipboard = MagicMock(spec=QClipboard)
    clipboard.text.return_value = ""
    clipboard.image.return_value = QImage()
    mime = MagicMock()
    mime.formats.return_value = ["text/uri-list"]
    clipboard.mimeData.return_value = mime

    text, image, has_other = _snapshot_clipboard(clipboard)
    assert text == ""
    assert image.isNull()
    assert has_other is True

    _restore_clipboard(clipboard, text, image, preserve_unknown=True)
    clipboard.clear.assert_not_called()

    _restore_clipboard(clipboard, "", QImage(), preserve_unknown=False)
    clipboard.clear.assert_called_once()
