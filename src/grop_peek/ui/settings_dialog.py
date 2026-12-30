"""Диалог настроек GropPeek (основные, хоткеи, модели и CLI, пресеты)."""

from __future__ import annotations

import uuid
from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtGui import QShowEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSlider,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from grop_peek.config import (
    VALID_CAPTURE_MODES,
    VALID_EFFORT_LEVELS,
    VALID_EXECUTION_MODES,
    VALID_JUDGE_PROVIDERS,
    VALID_OUTPUT_FORMATS,
    VALID_OVERLAY_POSITIONS,
    VALID_PRESET_EXECUTION_MODES,
    CaptureMode,
    CliProviderConfig,
    EffortLevel,
    ExecutionMode,
    JudgeProvider,
    OutputFormat,
    OverlayPosition,
    PresetExecutionMode,
    PromptPreset,
    Settings,
    default_presets,
)
from grop_peek.hotkey import find_hotkey_conflicts, validate_hotkey
from grop_peek.ui.effects import apply_win11_dark_titlebar
from grop_peek.ui.theme import DIALOG_QSS

_CAPTURE_ITEMS: tuple[tuple[CaptureMode, str], ...] = (
    ("fullscreen", "Весь текущий монитор"),
    ("region", "Выделение области мышью"),
    ("window", "Активное окно"),
)

_POSITION_ITEMS: tuple[tuple[OverlayPosition, str], ...] = (
    ("top_right", "Справа сверху"),
    ("top_left", "Слева сверху"),
    ("bottom_right", "Справа снизу"),
    ("bottom_left", "Слева снизу"),
    ("cursor", "Возле курсора"),
)

_EXECUTION_ITEMS: tuple[tuple[ExecutionMode, str], ...] = (
    ("parallel", "Параллельно (agy + codex)"),
    ("race", "Гонка (первый быстрый ответ)"),
    ("fallback", "Резервный (agy → codex)"),
    ("agy_only", "Только agy"),
    ("codex_only", "Только codex"),
)

_PRESET_EXECUTION_ITEMS: tuple[tuple[PresetExecutionMode, str], ...] = (
    ("default", "По умолчанию (из общих настроек)"),
    ("parallel", "Параллельно (agy + codex)"),
    ("race", "Гонка (первый быстрый ответ)"),
    ("fallback", "Резервный (agy → codex)"),
    ("agy_only", "Только agy"),
    ("codex_only", "Только codex"),
)

_JUDGE_ITEMS: tuple[tuple[JudgeProvider, str], ...] = (
    ("agy", "agy CLI"),
    ("codex", "codex CLI"),
)

_OUTPUT_FORMAT_ITEMS: tuple[tuple[OutputFormat, str], ...] = (
    ("short", "Краткий (Ответ: …)"),
    ("detailed", "Подробный (Markdown)"),
    ("raw", "Чистый текст / код"),
)


def _select_combo_data(combo: QComboBox, value: str) -> None:
    idx = combo.findData(value)
    combo.setCurrentIndex(max(0, idx))


class _ProviderForm:
    def __init__(self, title: str, config: CliProviderConfig) -> None:
        self.box = QGroupBox(title)
        form = QFormLayout(self.box)
        self.enabled = QCheckBox("Включить провайдер")
        self.enabled.setChecked(config.enabled)
        self.model = QLineEdit(config.model)
        self.effort = QComboBox()
        for level in VALID_EFFORT_LEVELS:
            self.effort.addItem(level, level)
        self.effort.setCurrentText(config.effort)
        self.timeout = QSpinBox()
        self.timeout.setRange(5, 300)
        self.timeout.setSuffix(" с")
        self.timeout.setValue(config.timeout_seconds)

        form.addRow("", self.enabled)
        form.addRow("Модель:", self.model)
        form.addRow("Effort:", self.effort)
        form.addRow("Таймаут:", self.timeout)

    def to_config(self) -> CliProviderConfig:
        effort_val = str(self.effort.currentData())
        effort: EffortLevel = effort_val if effort_val in VALID_EFFORT_LEVELS else "medium"
        return CliProviderConfig(
            enabled=self.enabled.isChecked(),
            model=self.model.text().strip(),
            effort=effort,
            timeout_seconds=self.timeout.value(),
        )


class SettingsDialog(QDialog):
    """Модальное окно конфигурации всех параметров GropPeek."""

    def __init__(self, settings: Settings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Настройки GropPeek")
        self.setMinimumSize(620, 520)
        self.setStyleSheet(DIALOG_QSS)

        self._presets: list[PromptPreset] = [replace(p) for p in settings.presets]
        self._active_preset_id = settings.active_preset_id
        self._current_preset_index = -1
        self._result_settings: Settings | None = None
        self._dwm_styled = False

        root = QVBoxLayout(self)
        tabs = QTabWidget()
        tabs.addTab(self._build_general_tab(settings), "Основные")
        tabs.addTab(self._build_hotkeys_tab(settings), "Хоткеи")
        tabs.addTab(self._build_cli_tab(settings), "Модели и CLI")
        tabs.addTab(self._build_presets_tab(), "Пресеты")
        root.addWidget(tabs)

        self._error_label = QLabel("")
        self._error_label.setObjectName("errorLabel")
        self._error_label.setWordWrap(True)
        root.addWidget(self._error_label)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel_btn = QPushButton("Отмена")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("Сохранить")
        save_btn.setObjectName("primaryButton")
        save_btn.clicked.connect(self._on_save)
        buttons.addWidget(cancel_btn)
        buttons.addWidget(save_btn)
        root.addLayout(buttons)

        self._reload_preset_list()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        if not self._dwm_styled:
            apply_win11_dark_titlebar(int(self.winId()))
            self._dwm_styled = True

    def _build_general_tab(self, settings: Settings) -> QWidget:
        tab = QWidget()
        form = QFormLayout(tab)
        form.setSpacing(10)

        self._capture_combo = QComboBox()
        for cap_value, label in _CAPTURE_ITEMS:
            self._capture_combo.addItem(label, cap_value)
        _select_combo_data(self._capture_combo, settings.capture_mode)
        form.addRow("Режим захвата:", self._capture_combo)

        self._pos_combo = QComboBox()
        for pos_value, label in _POSITION_ITEMS:
            self._pos_combo.addItem(label, pos_value)
        _select_combo_data(self._pos_combo, settings.overlay_position)
        form.addRow("Позиция оверлея:", self._pos_combo)

        opacity_row = QHBoxLayout()
        self._opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self._opacity_slider.setRange(40, 100)
        self._opacity_slider.setValue(int(settings.overlay_opacity * 100))
        self._opacity_value = QLabel(f"{self._opacity_slider.value()}%")
        self._opacity_slider.valueChanged.connect(lambda v: self._opacity_value.setText(f"{v}%"))
        opacity_row.addWidget(self._opacity_slider)
        opacity_row.addWidget(self._opacity_value)
        form.addRow("Прозрачность:", opacity_row)

        self._hide_spin = QSpinBox()
        self._hide_spin.setRange(0, 120)
        self._hide_spin.setSuffix(" с (0 — не скрывать)")
        self._hide_spin.setValue(settings.auto_hide_seconds)
        form.addRow("Автозакрытие:", self._hide_spin)

        self._exclude_capture_cb = QCheckBox("Скрывать от захвата экрана (WDA_EXCLUDEFROMCAPTURE)")
        self._exclude_capture_cb.setChecked(settings.exclude_from_capture)
        form.addRow("", self._exclude_capture_cb)

        self._persist_history_cb = QCheckBox("Сохранять историю в history.json")
        self._persist_history_cb.setChecked(settings.persist_history)
        form.addRow("", self._persist_history_cb)

        self._history_limit_spin = QSpinBox()
        self._history_limit_spin.setRange(10, 1000)
        self._history_limit_spin.setSuffix(" записей")
        self._history_limit_spin.setValue(settings.history_limit)
        form.addRow("Лимит истории:", self._history_limit_spin)

        self._autostart_cb = QCheckBox("Запускать вместе с Windows")
        self._autostart_cb.setChecked(settings.autostart)
        form.addRow("", self._autostart_cb)

        hint = QLabel("Скриншоты пишутся во временную папку и удаляются сразу после ответа.")
        hint.setObjectName("mutedLabel")
        form.addRow("", hint)
        return tab

    def _build_hotkeys_tab(self, settings: Settings) -> QWidget:
        tab = QWidget()
        form = QFormLayout(tab)
        form.setSpacing(12)

        self._hotkey_edit = QLineEdit(settings.hotkey)
        self._hotkey_edit.setPlaceholderText("Например: Ctrl+Alt+Q")
        form.addRow("Быстрый снимок:", self._hotkey_edit)

        self._palette_hotkey_edit = QLineEdit(settings.palette_hotkey)
        self._palette_hotkey_edit.setPlaceholderText("Например: Ctrl+Alt+Space (опционально)")
        form.addRow("Палитра действий:", self._palette_hotkey_edit)

        self._clipboard_hotkey_edit = QLineEdit(settings.clipboard_hotkey)
        self._clipboard_hotkey_edit.setPlaceholderText("Например: Ctrl+Alt+E (опционально)")
        form.addRow("Текст / Буфер:", self._clipboard_hotkey_edit)

        self._toggle_overlay_hotkey_edit = QLineEdit(settings.toggle_overlay_hotkey)
        self._toggle_overlay_hotkey_edit.setPlaceholderText("Например: Ctrl+Alt+H (опционально)")
        form.addRow("Скрыть / показать оверлей:", self._toggle_overlay_hotkey_edit)

        hint = QLabel(
            "Поддерживаются Ctrl, Alt, Shift, Win + латинская буква, цифра, F1–F24 или Space. "
            "Оставь дополнительный хоткей пустым, чтобы отключить его."
        )
        hint.setObjectName("mutedLabel")
        hint.setWordWrap(True)
        form.addRow("", hint)
        return tab

    def _build_cli_tab(self, settings: Settings) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        strategy_box = QGroupBox("Стратегия выполнения и судья")
        strategy_form = QFormLayout(strategy_box)

        self._execution_mode_combo = QComboBox()
        for exec_value, label in _EXECUTION_ITEMS:
            self._execution_mode_combo.addItem(label, exec_value)
        _select_combo_data(self._execution_mode_combo, settings.execution_mode)
        strategy_form.addRow("Режим по умолчанию:", self._execution_mode_combo)

        self._judge_provider_combo = QComboBox()
        for judge_value, label in _JUDGE_ITEMS:
            self._judge_provider_combo.addItem(label, judge_value)
        _select_combo_data(self._judge_provider_combo, settings.judge_provider)
        strategy_form.addRow("Провайдер судьи:", self._judge_provider_combo)

        layout.addWidget(strategy_box)

        self._agy_form = _ProviderForm("agy CLI", settings.agy)
        self._codex_form = _ProviderForm("codex CLI", settings.codex)
        layout.addWidget(self._agy_form.box)
        layout.addWidget(self._codex_form.box)
        layout.addStretch(1)
        return tab

    def _build_presets_tab(self) -> QWidget:
        tab = QWidget()
        layout = QHBoxLayout(tab)

        left = QVBoxLayout()
        self._preset_list = QListWidget()
        self._preset_list.currentRowChanged.connect(self._on_preset_selected)
        left.addWidget(self._preset_list)

        list_btns = QHBoxLayout()
        add_btn = QPushButton("Добавить")
        add_btn.clicked.connect(self._on_add_preset)
        del_btn = QPushButton("Удалить")
        del_btn.clicked.connect(self._on_delete_preset)
        reset_btn = QPushButton("Сбросить")
        reset_btn.setToolTip("Восстановить встроенные пресеты по умолчанию")
        reset_btn.clicked.connect(self._on_reset_presets)
        list_btns.addWidget(add_btn)
        list_btns.addWidget(del_btn)
        list_btns.addWidget(reset_btn)
        left.addLayout(list_btns)
        layout.addLayout(left, 1)

        right = QVBoxLayout()
        meta_form = QFormLayout()
        meta_form.setSpacing(8)

        self._preset_name = QLineEdit()
        self._preset_name.textEdited.connect(self._sync_current_preset)
        meta_form.addRow("Название:", self._preset_name)

        self._preset_format = QComboBox()
        for fmt_value, fmt_label in _OUTPUT_FORMAT_ITEMS:
            self._preset_format.addItem(fmt_label, fmt_value)
        self._preset_format.currentIndexChanged.connect(self._sync_current_preset)
        meta_form.addRow("Формат ответа:", self._preset_format)

        self._preset_exec_mode = QComboBox()
        for mode_value, mode_label in _PRESET_EXECUTION_ITEMS:
            self._preset_exec_mode.addItem(mode_label, mode_value)
        self._preset_exec_mode.currentIndexChanged.connect(self._sync_current_preset)
        meta_form.addRow("Режим запуска:", self._preset_exec_mode)

        self._preset_hotkey = QLineEdit()
        self._preset_hotkey.setPlaceholderText("Например: Ctrl+Alt+1 (необязательно)")
        self._preset_hotkey.textEdited.connect(self._sync_current_preset)
        meta_form.addRow("Хоткей пресета:", self._preset_hotkey)

        self._preset_auto_copy = QCheckBox("Автоматически копировать ответ в буфер")
        self._preset_auto_copy.toggled.connect(self._sync_current_preset)
        meta_form.addRow("", self._preset_auto_copy)

        right.addLayout(meta_form)
        right.addWidget(QLabel("Промпт:"))
        self._preset_prompt = QPlainTextEdit()
        self._preset_prompt.textChanged.connect(self._sync_current_preset)
        right.addWidget(self._preset_prompt, 1)

        self._active_btn = QPushButton("Сделать активным")
        self._active_btn.clicked.connect(self._on_set_active_preset)
        right.addWidget(self._active_btn)
        layout.addLayout(right, 2)
        return tab

    def _reload_preset_list(self) -> None:
        self._preset_list.blockSignals(True)
        self._preset_list.clear()
        selected_row = 0
        for idx, preset in enumerate(self._presets):
            marker = "★ " if preset.id == self._active_preset_id else ""
            suffix = f" [{preset.hotkey}]" if preset.hotkey else ""
            self._preset_list.addItem(f"{marker}{preset.name}{suffix}")
            if preset.id == self._active_preset_id:
                selected_row = idx
        self._preset_list.blockSignals(False)
        if self._presets:
            self._preset_list.setCurrentRow(selected_row)

    def _on_preset_selected(self, row: int) -> None:
        self._current_preset_index = row
        if not (0 <= row < len(self._presets)):
            return
        preset = self._presets[row]
        widgets = (
            self._preset_name,
            self._preset_prompt,
            self._preset_format,
            self._preset_exec_mode,
            self._preset_auto_copy,
            self._preset_hotkey,
        )
        for widget in widgets:
            widget.blockSignals(True)

        self._preset_name.setText(preset.name)
        self._preset_prompt.setPlainText(preset.prompt)
        _select_combo_data(self._preset_format, preset.output_format)
        _select_combo_data(self._preset_exec_mode, preset.execution_mode)
        self._preset_auto_copy.setChecked(preset.auto_copy)
        self._preset_hotkey.setText(preset.hotkey)

        for widget in widgets:
            widget.blockSignals(False)

    def _sync_current_preset(self) -> None:
        row = self._current_preset_index
        if not (0 <= row < len(self._presets)):
            return
        old = self._presets[row]
        fmt_raw = str(self._preset_format.currentData())
        output_format: OutputFormat = fmt_raw if fmt_raw in VALID_OUTPUT_FORMATS else "short"
        mode_raw = str(self._preset_exec_mode.currentData())
        exec_mode: PresetExecutionMode = (
            mode_raw if mode_raw in VALID_PRESET_EXECUTION_MODES else "default"
        )
        hotkey = self._preset_hotkey.text().strip()
        updated = PromptPreset(
            id=old.id,
            name=self._preset_name.text().strip() or old.name,
            prompt=self._preset_prompt.toPlainText(),
            output_format=output_format,
            execution_mode=exec_mode,
            auto_copy=self._preset_auto_copy.isChecked(),
            hotkey=hotkey,
        )
        self._presets[row] = updated
        item = self._preset_list.item(row)
        if item is not None:
            marker = "★ " if updated.id == self._active_preset_id else ""
            suffix = f" [{updated.hotkey}]" if updated.hotkey else ""
            item.setText(f"{marker}{updated.name}{suffix}")

    def _on_add_preset(self) -> None:
        new_preset = PromptPreset(
            id=f"custom_{uuid.uuid4().hex[:8]}",
            name="Новый пресет",
            prompt="Ответь максимально кратко в формате: Ответ: <краткий ответ>.",
        )
        self._presets.append(new_preset)
        self._reload_preset_list()
        self._preset_list.setCurrentRow(len(self._presets) - 1)

    def _on_delete_preset(self) -> None:
        if len(self._presets) <= 1:
            QMessageBox.information(self, "GropPeek", "Нужно оставить хотя бы один пресет.")
            return
        row = self._preset_list.currentRow()
        if not (0 <= row < len(self._presets)):
            return
        removed = self._presets.pop(row)
        if removed.id == self._active_preset_id:
            self._active_preset_id = self._presets[0].id
        self._reload_preset_list()

    def _on_reset_presets(self) -> None:
        answer = QMessageBox.question(
            self,
            "Сброс пресетов",
            "Восстановить встроенные пресеты по умолчанию? Текущий список пресетов будет заменён.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._presets = default_presets()
        if all(p.id != self._active_preset_id for p in self._presets):
            self._active_preset_id = self._presets[0].id
        self._reload_preset_list()

    def _on_set_active_preset(self) -> None:
        row = self._preset_list.currentRow()
        if 0 <= row < len(self._presets):
            self._active_preset_id = self._presets[row].id
            self._reload_preset_list()
            self._preset_list.setCurrentRow(row)

    def _validate_all_hotkeys(self) -> tuple[str, str, str, str] | None:
        hotkey = self._hotkey_edit.text().strip()
        palette_hotkey = self._palette_hotkey_edit.text().strip()
        clipboard_hotkey = self._clipboard_hotkey_edit.text().strip()
        toggle_overlay_hotkey = self._toggle_overlay_hotkey_edit.text().strip()

        main_err = validate_hotkey(hotkey)
        if main_err is not None:
            self._error_label.setText(f"Ошибка хоткея «Быстрый снимок»: {main_err}")
            return None

        optional_fields: tuple[tuple[str, str], ...] = (
            ("Палитра действий", palette_hotkey),
            ("Текст / Буфер", clipboard_hotkey),
            ("Скрыть / показать оверлей", toggle_overlay_hotkey),
        )
        bindings: dict[str, str] = {"Быстрый снимок": hotkey}
        for label, spec in optional_fields:
            if spec:
                err = validate_hotkey(spec)
                if err is not None:
                    self._error_label.setText(f"Ошибка хоткея «{label}»: {err}")
                    return None
                bindings[label] = spec

        for preset in self._presets:
            if preset.hotkey:
                err = validate_hotkey(preset.hotkey)
                if err is not None:
                    self._error_label.setText(f"Ошибка хоткея пресета «{preset.name}»: {err}")
                    return None
                bindings[f"Пресет «{preset.name}»"] = preset.hotkey

        conflicts = find_hotkey_conflicts(bindings)
        if conflicts:
            label_a, label_b, norm = conflicts[0]
            self._error_label.setText(f"Конфликт хоткеев ({norm}): «{label_a}» и «{label_b}».")
            return None

        return hotkey, palette_hotkey, clipboard_hotkey, toggle_overlay_hotkey

    def _on_save(self) -> None:
        self._sync_current_preset()
        hotkeys = self._validate_all_hotkeys()
        if hotkeys is None:
            return
        hotkey, palette_hotkey, clipboard_hotkey, toggle_overlay_hotkey = hotkeys

        agy_cfg = self._agy_form.to_config()
        codex_cfg = self._codex_form.to_config()
        if not agy_cfg.enabled and not codex_cfg.enabled:
            self._error_label.setText("Включи хотя бы один CLI-провайдер (agy или codex).")
            return
        if (agy_cfg.enabled and not agy_cfg.model) or (codex_cfg.enabled and not codex_cfg.model):
            self._error_label.setText("Укажи модель для каждого включённого провайдера.")
            return

        cleaned_presets = [
            PromptPreset(
                id=p.id,
                name=p.name.strip() or "Пресет",
                prompt=p.prompt.strip(),
                output_format=p.output_format,
                execution_mode=p.execution_mode,
                auto_copy=p.auto_copy,
                hotkey=p.hotkey.strip(),
            )
            for p in self._presets
            if p.prompt.strip()
        ]
        if not cleaned_presets:
            self._error_label.setText("У пресетов должен быть непустой промпт.")
            return

        active_id = self._active_preset_id
        if all(p.id != active_id for p in cleaned_presets):
            active_id = cleaned_presets[0].id

        cap_raw = str(self._capture_combo.currentData())
        capture_mode: CaptureMode = cap_raw if cap_raw in VALID_CAPTURE_MODES else "fullscreen"
        pos_raw = str(self._pos_combo.currentData())
        overlay_position: OverlayPosition = (
            pos_raw if pos_raw in VALID_OVERLAY_POSITIONS else "top_right"
        )
        exec_raw = str(self._execution_mode_combo.currentData())
        execution_mode: ExecutionMode = (
            exec_raw if exec_raw in VALID_EXECUTION_MODES else "parallel"
        )
        judge_raw = str(self._judge_provider_combo.currentData())
        judge_provider: JudgeProvider = judge_raw if judge_raw in VALID_JUDGE_PROVIDERS else "agy"

        self._result_settings = Settings(
            hotkey=hotkey,
            capture_mode=capture_mode,
            overlay_position=overlay_position,
            overlay_opacity=round(self._opacity_slider.value() / 100.0, 2),
            auto_hide_seconds=self._hide_spin.value(),
            autostart=self._autostart_cb.isChecked(),
            active_preset_id=active_id,
            agy=agy_cfg,
            codex=codex_cfg,
            presets=cleaned_presets,
            palette_hotkey=palette_hotkey,
            clipboard_hotkey=clipboard_hotkey,
            toggle_overlay_hotkey=toggle_overlay_hotkey,
            execution_mode=execution_mode,
            judge_provider=judge_provider,
            exclude_from_capture=self._exclude_capture_cb.isChecked(),
            persist_history=self._persist_history_cb.isChecked(),
            history_limit=self._history_limit_spin.value(),
        )
        self.accept()

    def result_settings(self) -> Settings | None:
        """Возвращает сохранённые настройки или None при отмене."""
        return self._result_settings
