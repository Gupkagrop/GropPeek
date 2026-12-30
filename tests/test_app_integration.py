"""Интеграционные тесты GropPeekController и single-instance IPC (offscreen Qt)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import uuid
from dataclasses import asdict
from pathlib import Path
from typing import cast
from unittest.mock import MagicMock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from grop_peek import app as app_mod
from grop_peek.app import (
    _MAX_MULTI_SHOTS,
    GropPeekController,
    _PendingCaptureConfig,
)
from grop_peek.config import CliProviderConfig, PromptPreset, Settings, save_settings
from grop_peek.history import HistoryEntry, HistoryStore, ProviderResult
from grop_peek.ui.settings_dialog import SettingsDialog
from grop_peek.ui.tray import TrayController


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    """Возвращает общий offscreen-экземпляр QApplication."""
    app = QApplication.instance()
    if app is None:
        return QApplication([])
    return cast(QApplication, app)


def _make_controller(
    qapp: QApplication,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    settings: Settings | None = None,
) -> GropPeekController:
    """Создаёт изолированный контроллер без обращения к реальным хоткеям и профилю."""
    monkeypatch.setenv("GROP_PEEK_CONFIG_DIR", str(tmp_path))
    monkeypatch.setattr(app_mod, "register_windows_hotkey", lambda *args: True)
    monkeypatch.setattr(app_mod, "unregister_windows_hotkey", lambda *args: None)
    monkeypatch.setattr(app_mod, "set_autostart", lambda *args: True)
    monkeypatch.setattr(TrayController, "show", lambda self: None)
    monkeypatch.setattr(TrayController, "hide", lambda self: None)
    monkeypatch.setattr(TrayController, "refresh", lambda self, *args: None)
    if settings is not None:
        save_settings(settings)
    controller = GropPeekController(qapp)
    monkeypatch.setattr(controller, "_spawn_provider_worker", lambda *args, **kwargs: None)
    monkeypatch.setattr(controller._tray, "showMessage", MagicMock())
    return controller


def _make_settings(*, persist_history: bool = False) -> Settings:
    preset = PromptPreset(
        id="short_preset",
        name="Кратко",
        prompt="Ответь кратко.",
        output_format="short",
        execution_mode="parallel",
    )
    return Settings(
        presets=[preset],
        active_preset_id=preset.id,
        agy=CliProviderConfig(enabled=True, model="agy-m"),
        codex=CliProviderConfig(enabled=True, model="codex-m"),
        persist_history=persist_history,
        auto_hide_seconds=0,
    )


def test_effective_format_uses_detailed_for_custom_prompt(
    qapp: QApplication,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Пользовательский вопрос всегда переключает формат сессии на detailed."""
    settings = _make_settings()
    ctrl = _make_controller(qapp, tmp_path, monkeypatch, settings=settings)
    preset = settings.get_active_preset()
    shot = tmp_path / "shot.png"
    shot.write_bytes(b"png")

    show_loading_spy = MagicMock()
    monkeypatch.setattr(ctrl._overlay, "show_loading", show_loading_spy)

    ctrl._start_new_session(
        image_paths=[shot],
        source_kind="fullscreen",
        source_label="Экран",
        config=_PendingCaptureConfig(preset=preset, custom_prompt="Объясни этот график"),
    )

    assert ctrl._session is not None
    assert ctrl._session.output_format == "detailed"
    assert ctrl._active_payload is not None
    assert ctrl._active_payload.output_format == "detailed"
    assert show_loading_spy.call_args.kwargs["output_format"] == "detailed"

    ctrl._on_provider_finished(
        ctrl._run_generation,
        ProviderResult(provider="agy", model="agy-m", ok=True, text="Подробно 1", duration_ms=100),
    )
    ctrl._on_provider_finished(
        ctrl._run_generation,
        ProviderResult(
            provider="codex", model="codex-m", ok=True, text="Подробно 2", duration_ms=120
        ),
    )
    assert ctrl._history.items()[0].output_format == "detailed"

    ctrl._on_followup_requested("Уточни вывод")
    assert ctrl._active_payload is not None
    assert ctrl._active_payload.output_format == "detailed"

    ctrl._cleanup_active_session(defer_if_busy=False)


def test_effective_format_preserves_preset_format_without_custom_prompt(
    qapp: QApplication,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Без пользовательского вопроса используется формат выбранного пресета."""
    settings = _make_settings()
    ctrl = _make_controller(qapp, tmp_path, monkeypatch, settings=settings)
    preset = settings.get_active_preset()
    shot = tmp_path / "shot_raw.png"
    shot.write_bytes(b"png")

    ctrl._start_new_session(
        image_paths=[shot],
        source_kind="region",
        source_label="Область",
        config=_PendingCaptureConfig(preset=preset, custom_prompt="   "),
    )

    assert ctrl._session is not None
    assert ctrl._session.output_format == "short"
    assert ctrl._active_payload is not None
    assert ctrl._active_payload.output_format == "short"

    ctrl._cleanup_active_session(defer_if_busy=False)


def test_race_marks_unfinished_provider_cancelled(
    qapp: QApplication,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """В режиме race первый успешный ответ помечает незавершённого провайдера остановленным."""
    settings = _make_settings()
    ctrl = _make_controller(qapp, tmp_path, monkeypatch, settings=settings)
    cancel_spy = MagicMock()
    monkeypatch.setattr(ctrl._overlay, "mark_provider_cancelled", cancel_spy)

    shot = tmp_path / "race.png"
    shot.write_bytes(b"png")
    ctrl._start_new_session(
        image_paths=[shot],
        source_kind="fullscreen",
        source_label="Экран",
        config=_PendingCaptureConfig(
            preset=settings.get_active_preset(),
            execution_mode_override="race",
        ),
    )

    ctrl._on_provider_finished(
        ctrl._run_generation,
        ProviderResult(provider="agy", model="agy-m", ok=True, text="42", duration_ms=90),
    )

    cancel_spy.assert_called_once_with("codex", "Остановлен — быстрее ответил AGY")
    ctrl._cleanup_active_session(defer_if_busy=False)


def test_attach_additional_shot_enforces_limit_and_keeps_results(
    qapp: QApplication,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Добавление скриншотов обновляет метку, сохраняет ответы и соблюдает лимит 5."""
    settings = _make_settings()
    ctrl = _make_controller(qapp, tmp_path, monkeypatch, settings=settings)
    update_spy = MagicMock()
    monkeypatch.setattr(ctrl._overlay, "update_source_and_focus_followup", update_spy)
    monkeypatch.setattr(ctrl._overlay, "show", MagicMock())
    monkeypatch.setattr(ctrl._overlay, "raise_", MagicMock())

    first = tmp_path / "shot_1.png"
    first.write_bytes(b"1")
    ctrl._start_new_session(
        image_paths=[first],
        source_kind="fullscreen",
        source_label="Экран",
        config=_PendingCaptureConfig(preset=settings.get_active_preset()),
    )
    assert ctrl._session is not None
    existing = ProviderResult(provider="agy", model="agy-m", ok=True, text="OK", duration_ms=50)
    ctrl._session.results["agy"] = existing
    ctrl._pending_count = 0

    for idx in range(2, _MAX_MULTI_SHOTS + 1):
        extra = tmp_path / f"shot_{idx}.png"
        extra.write_bytes(b"x")
        ctrl._attach_additional_shot(extra)
        assert ctrl._session.source_kind == "multi"
        assert ctrl._session.source_label == f"Серия ({idx})"
        assert ctrl._session.results["agy"] == existing
        assert update_spy.call_args.args == (f"Серия ({idx})",)
        assert update_spy.call_args.kwargs == {
            "can_add_more": idx < _MAX_MULTI_SHOTS,
            "focus_followup": True,
        }

    overflow = tmp_path / "shot_6.png"
    overflow.write_bytes(b"6")
    ctrl._attach_additional_shot(overflow)
    assert not overflow.exists()
    assert len(ctrl._session.image_paths) == _MAX_MULTI_SHOTS

    selector_spy = MagicMock()
    monkeypatch.setattr(ctrl._selector, "start", selector_spy)
    tray_spy = cast(MagicMock, ctrl._tray.showMessage)
    ctrl._on_add_shot_requested()
    selector_spy.assert_not_called()
    tray_spy.assert_called_once()
    assert tray_spy.call_args.args[1] == "Достигнут лимит серии (5 скриншотов)."
    assert tray_spy.call_args.args[2] == QSystemTrayIcon.MessageIcon.Information

    ctrl._cleanup_active_session(defer_if_busy=False)


def test_attach_additional_shot_while_pending_raises_overlay_without_focus(
    qapp: QApplication,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Во время загрузки ответов +Скрин поднимает оверлей без перехвата фокуса ввода."""
    settings = _make_settings()
    ctrl = _make_controller(qapp, tmp_path, monkeypatch, settings=settings)
    update_spy = MagicMock()
    show_spy = MagicMock()
    raise_spy = MagicMock()
    monkeypatch.setattr(ctrl._overlay, "update_source_and_focus_followup", update_spy)
    monkeypatch.setattr(ctrl._overlay, "show", show_spy)
    monkeypatch.setattr(ctrl._overlay, "raise_", raise_spy)

    first = tmp_path / "p1.png"
    second = tmp_path / "p2.png"
    first.write_bytes(b"1")
    second.write_bytes(b"2")
    ctrl._start_new_session(
        image_paths=[first],
        source_kind="fullscreen",
        source_label="Экран",
        config=_PendingCaptureConfig(preset=settings.get_active_preset()),
    )
    ctrl._pending_count = 1
    show_spy.reset_mock()
    raise_spy.reset_mock()
    ctrl._attach_additional_shot(second)

    update_spy.assert_called_once_with("Серия (2)", can_add_more=True, focus_followup=False)
    show_spy.assert_called_once()
    raise_spy.assert_called_once()
    ctrl._cleanup_active_session(defer_if_busy=False)


def test_on_history_selected_hides_followup_and_add_shot(
    qapp: QApplication,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Открытие записи из истории скрывает поля follow-up и кнопку +Скрин."""
    ctrl = _make_controller(qapp, tmp_path, monkeypatch, settings=_make_settings())
    show_results_spy = MagicMock()
    monkeypatch.setattr(ctrl._overlay, "show_results", show_results_spy)

    entry = HistoryEntry(
        timestamp="12:00:00",
        preset_name="Кратко",
        capture_mode="fullscreen",
        results=(ProviderResult("agy", "agy-m", True, "Ответ", 100),),
        id="abc123",
        source_kind="fullscreen",
        output_format="short",
    )
    ctrl._on_history_selected(entry)

    show_results_spy.assert_called_once()
    assert show_results_spy.call_args.kwargs["show_followup"] is False
    assert show_results_spy.call_args.kwargs["show_add_shot"] is False


def test_bind_instance_server_wakes_palette_via_ipc(
    qapp: QApplication,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Повторный запуск отправляет OPEN_PALETTE по QLocalServer и вызывает коллбэк."""
    socket_name = f"grop_peek_test_{uuid.uuid4().hex}"
    monkeypatch.setattr(app_mod, "_INSTANCE_SOCKET", socket_name)
    QLocalServer.removeServer(socket_name)

    server = QLocalServer()
    assert server.listen(socket_name)
    woke: list[bool] = []
    loop = QEventLoop()

    def on_wake() -> None:
        woke.append(True)
        loop.quit()

    try:
        app_mod._bind_instance_server(server, on_wake)
        child_code = (
            "import os\n"
            "os.environ['QT_QPA_PLATFORM'] = 'offscreen'\n"
            "from PySide6.QtWidgets import QApplication\n"
            "from grop_peek import app as app_mod\n"
            "QApplication([])\n"
            f"app_mod._INSTANCE_SOCKET = {socket_name!r}\n"
            "assert app_mod._acquire_single_instance() is None\n"
        )
        proc = subprocess.Popen([sys.executable, "-c", child_code])
        QTimer.singleShot(3000, loop.quit)
        loop.exec()
        proc.wait(timeout=3)
        qapp.processEvents()
        assert proc.returncode == 0
        assert woke == [True]
    finally:
        server.close()
        QLocalServer.removeServer(socket_name)


def test_bind_instance_server_handles_simultaneous_clients(
    qapp: QApplication,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Два одновременных IPC-клиента получают независимое состояние и будят коллбэк дважды."""
    socket_name = f"grop_peek_test_{uuid.uuid4().hex}"
    monkeypatch.setattr(app_mod, "_INSTANCE_SOCKET", socket_name)
    QLocalServer.removeServer(socket_name)

    server = QLocalServer()
    assert server.listen(socket_name)
    woke: list[bool] = []
    loop = QEventLoop()

    def on_wake() -> None:
        woke.append(True)
        if len(woke) >= 2:
            loop.quit()

    clients: list[QLocalSocket] = []
    try:
        app_mod._bind_instance_server(server, on_wake)
        for _ in range(2):
            client = QLocalSocket()
            client.connectToServer(socket_name)
            assert client.waitForConnected(1000)
            client.write(app_mod._WAKE_OPEN_PALETTE)
            client.flush()
            clients.append(client)

        QTimer.singleShot(2000, loop.quit)
        loop.exec()
        qapp.processEvents()
        assert woke == [True, True]
    finally:
        for client in clients:
            client.disconnectFromServer()
        server.close()
        QLocalServer.removeServer(socket_name)


def test_open_settings_merges_history_when_enabling_persistence(
    qapp: QApplication,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Включение persist_history в настройках объединяет память и history.json."""
    disk_entry = HistoryEntry(
        timestamp="10:00:00",
        preset_name="Кратко",
        capture_mode="fullscreen",
        results=(ProviderResult("agy", "agy-m", True, "С диска", 80),),
        id="disk-1",
    )
    history_path = tmp_path / "history.json"
    history_path.write_text(
        json.dumps([asdict(disk_entry)], ensure_ascii=False),
        encoding="utf-8",
    )

    initial_settings = _make_settings(persist_history=False)
    ctrl = _make_controller(qapp, tmp_path, monkeypatch, settings=initial_settings)
    ctrl._history.add(
        preset_name="Кратко",
        capture_mode="region",
        results=[ProviderResult("codex", "codex-m", True, "В памяти", 70)],
        source_kind="region",
    )
    updated_settings = _make_settings(persist_history=True)

    class FakeDialog:
        DialogCode = SettingsDialog.DialogCode

        def __init__(self, _settings: Settings) -> None:
            pass

        def exec(self) -> int:
            return int(SettingsDialog.DialogCode.Accepted)

        def result_settings(self) -> Settings:
            return updated_settings

    monkeypatch.setattr(app_mod, "SettingsDialog", FakeDialog)
    ctrl._open_settings()

    texts = {res.text for item in ctrl._history.items() for res in item.results}
    assert texts == {"В памяти", "С диска"}

    reloaded = HistoryStore(max_items=20, path=history_path, persist=True)
    reloaded_texts = {res.text for item in reloaded.items() for res in item.results}
    assert reloaded_texts == {"В памяти", "С диска"}


def test_main_skips_stale_cleanup_when_smoke_test_misses_lock(
    qapp: QApplication,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """При неуспешном захвате single-instance в --smoke-test очистка PNG не запускается."""
    cleanup_spy = MagicMock()
    monkeypatch.setattr(app_mod, "cleanup_stale_screenshots", cleanup_spy)
    monkeypatch.setattr(app_mod, "_acquire_single_instance", lambda: None)

    class FakeController:
        def __init__(self, _app: QApplication) -> None:
            pass

        def shutdown(self) -> None:
            qapp.quit()

    monkeypatch.setattr(app_mod, "GropPeekController", FakeController)
    monkeypatch.setattr(app_mod, "QApplication", lambda *_args: qapp)

    code = app_mod.main(["--smoke-test"])
    assert code == 0
    cleanup_spy.assert_not_called()
