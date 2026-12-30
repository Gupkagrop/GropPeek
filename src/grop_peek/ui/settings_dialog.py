"""Диалог настроек GropPeek (хоткей, режим захвата, CLI, пресеты)."""

from __future__ import annotations

import uuid
from dataclasses import replace

from PySide6.QtCore import Qt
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
    VALID_EFFORT_LEVELS,
    CliProviderConfig,
    EffortLevel,
    OverlayPosition,
    PromptPreset,
    Settings,
)
from grop_peek.hotkey import validate_hotkey
from grop_peek.ui.theme import DIALOG_QSS

_CAPTURE_ITEMS: tuple[tuple[str, str], ...] = (
    ("fullscreen", "Весь текущий монитор"),
    ("region", "Выделение области мышью"),
)

_POSITION_ITEMS: tuple[tuple[OverlayPosition, str], ...] = (
    ("top_right", "Справа сверху"),
    ("top_left", "Слева сверху"),
    ("bottom_right", "Справа снизу"),
    ("bottom_left", "Слева снизу"),
    ("cursor", "Возле курсора"),
)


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
        self.setMinimumSize(540, 440)
        self.setStyleSheet(DIALOG_QSS)

        self._presets: list[PromptPreset] = [replace(p) for p in settings.presets]
        self._active_preset_id = settings.active_preset_id
        self._current_preset_index = -1
        self._result_settings: Settings | None = None

        root = QVBoxLayout(self)
        tabs = QTabWidget()
        tabs.addTab(self._build_general_tab(settings), "Основные")
        tabs.addTab(self._build_cli_tab(settings), "Модели и CLI")
        tabs.addTab(self._build_presets_tab(), "Пресеты")
        root.addWidget(tabs)

        self._error_label = QLabel("")
        self._error_label.setObjectName("errorLabel")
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

    def _build_general_tab(self, settings: Settings) -> QWidget:
        tab = QWidget()
        form = QFormLayout(tab)
        form.setSpacing(12)

        self._hotkey_edit = QLineEdit(settings.hotkey)
        self._hotkey_edit.setPlaceholderText("Например: Ctrl+Alt+Q")
        form.addRow("Горячая клавиша:", self._hotkey_edit)

        self._capture_combo = QComboBox()
        for value, label in _CAPTURE_ITEMS:
            self._capture_combo.addItem(label, value)
        idx = self._capture_combo.findData(settings.capture_mode)
        self._capture_combo.setCurrentIndex(max(0, idx))
        form.addRow("Режим захвата:", self._capture_combo)

        self._pos_combo = QComboBox()
        for value, label in _POSITION_ITEMS:
            self._pos_combo.addItem(label, value)
        pidx = self._pos_combo.findData(settings.overlay_position)
        self._pos_combo.setCurrentIndex(max(0, pidx))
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

        self._autostart_cb = QCheckBox("Запускать вместе с Windows")
        self._autostart_cb.setChecked(settings.autostart)
        form.addRow("", self._autostart_cb)

        hint = QLabel("Скриншоты пишутся во временную папку и удаляются сразу после ответа.")
        hint.setObjectName("mutedLabel")
        form.addRow("", hint)
        return tab

    def _build_cli_tab(self, settings: Settings) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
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
        list_btns.addWidget(add_btn)
        list_btns.addWidget(del_btn)
        left.addLayout(list_btns)
        layout.addLayout(left, 1)

        right = QVBoxLayout()
        right.addWidget(QLabel("Название:"))
        self._preset_name = QLineEdit()
        self._preset_name.textEdited.connect(self._sync_current_preset)
        right.addWidget(self._preset_name)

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
            self._preset_list.addItem(f"{marker}{preset.name}")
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
        self._preset_name.blockSignals(True)
        self._preset_prompt.blockSignals(True)
        self._preset_name.setText(preset.name)
        self._preset_prompt.setPlainText(preset.prompt)
        self._preset_name.blockSignals(False)
        self._preset_prompt.blockSignals(False)

    def _sync_current_preset(self) -> None:
        row = self._current_preset_index
        if not (0 <= row < len(self._presets)):
            return
        old = self._presets[row]
        updated = PromptPreset(
            id=old.id,
            name=self._preset_name.text().strip() or old.name,
            prompt=self._preset_prompt.toPlainText(),
        )
        self._presets[row] = updated
        item = self._preset_list.item(row)
        if item is not None:
            marker = "★ " if updated.id == self._active_preset_id else ""
            item.setText(f"{marker}{updated.name}")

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

    def _on_set_active_preset(self) -> None:
        row = self._preset_list.currentRow()
        if 0 <= row < len(self._presets):
            self._active_preset_id = self._presets[row].id
            self._reload_preset_list()
            self._preset_list.setCurrentRow(row)

    def _on_save(self) -> None:
        hotkey = self._hotkey_edit.text().strip()
        hotkey_error = validate_hotkey(hotkey)
        if hotkey_error is not None:
            self._error_label.setText(f"Ошибка хоткея: {hotkey_error}")
            return

        agy_cfg = self._agy_form.to_config()
        codex_cfg = self._codex_form.to_config()
        if not agy_cfg.enabled and not codex_cfg.enabled:
            self._error_label.setText("Включи хотя бы один CLI-провайдер (agy или codex).")
            return
        if (agy_cfg.enabled and not agy_cfg.model) or (codex_cfg.enabled and not codex_cfg.model):
            self._error_label.setText("Укажи модель для каждого включённого провайдера.")
            return

        cleaned_presets = [
            PromptPreset(id=p.id, name=p.name.strip() or "Пресет", prompt=p.prompt.strip())
            for p in self._presets
            if p.prompt.strip()
        ]
        if not cleaned_presets:
            self._error_label.setText("У пресетов должен быть непустой промпт.")
            return

        active_id = self._active_preset_id
        if all(p.id != active_id for p in cleaned_presets):
            active_id = cleaned_presets[0].id

        self._result_settings = Settings(
            hotkey=hotkey,
            capture_mode=self._capture_combo.currentData(),
            overlay_position=self._pos_combo.currentData(),
            overlay_opacity=round(self._opacity_slider.value() / 100.0, 2),
            auto_hide_seconds=self._hide_spin.value(),
            autostart=self._autostart_cb.isChecked(),
            active_preset_id=active_id,
            agy=agy_cfg,
            codex=codex_cfg,
            presets=cleaned_presets,
        )
        self.accept()

    def result_settings(self) -> Settings | None:
        """Возвращает сохранённые настройки или None при отмене."""
        return self._result_settings
