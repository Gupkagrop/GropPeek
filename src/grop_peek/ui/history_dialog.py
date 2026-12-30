"""Диалог просмотра, поиска и экспорта истории запросов GropPeek."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QGuiApplication, QShowEvent
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from grop_peek.history import HistoryEntry, HistoryStore
from grop_peek.ui.effects import apply_win11_dark_titlebar
from grop_peek.ui.theme import DIALOG_QSS, TACTILE_SCROLLBAR_QSS, TEXT_PRIMARY

_SOURCE_LABELS: dict[str, str] = {
    "fullscreen": "Экран",
    "region": "Область",
    "window": "Окно",
    "multi": "Серия",
    "clipboard": "Текст/Буфер",
    "text": "Текст",
    "clipboard_image": "Буфер",
}


class HistoryDialog(QDialog):
    """Окно истории запросов с поиском, фильтрацией, просмотром и экспортом."""

    open_entry_requested = Signal(object)
    history_changed = Signal()

    def __init__(self, store: HistoryStore, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._store = store
        self._visible_entries: list[HistoryEntry] = []
        self._dwm_styled = False

        self.setWindowTitle("История запросов — GropPeek")
        self.setMinimumSize(780, 520)
        self.setStyleSheet(DIALOG_QSS)

        root = QVBoxLayout(self)
        root.setSpacing(10)

        filters_row = QHBoxLayout()
        filters_row.setSpacing(8)

        self._search_edit = QLineEdit()
        self._search_edit.setClearButtonEnabled(True)
        self._search_edit.setPlaceholderText("Поиск по ответам, ошибкам, моделям и тексту…")
        self._search_edit.textChanged.connect(self._refresh_entries)
        filters_row.addWidget(self._search_edit, 2)

        self._preset_combo = QComboBox()
        self._preset_combo.currentIndexChanged.connect(self._refresh_entries)
        filters_row.addWidget(self._preset_combo, 1)

        root.addLayout(filters_row)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        left_box = QWidget()
        left_layout = QVBoxLayout(left_box)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(4)
        self._count_label = QLabel("Записей: 0")
        self._count_label.setObjectName("mutedLabel")
        left_layout.addWidget(self._count_label)

        self._entry_list = QListWidget()
        self._entry_list.currentRowChanged.connect(self._on_entry_selected)
        self._entry_list.itemDoubleClicked.connect(lambda _item: self._on_open_in_overlay())
        left_layout.addWidget(self._entry_list, 1)
        splitter.addWidget(left_box)

        self._detail_browser = QTextBrowser()
        self._detail_browser.setOpenExternalLinks(False)
        self._detail_browser.setStyleSheet(
            f"""
            QTextBrowser {{
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 rgba(12, 17, 28, 228),
                    stop:1 rgba(19, 26, 42, 212));
                color: {TEXT_PRIMARY};
                border: 1px solid rgba(255, 255, 255, 24);
                border-top: 1px solid rgba(2, 5, 12, 235);
                border-bottom: 1px solid rgba(255, 255, 255, 38);
                border-radius: 10px;
                padding: 12px 14px;
                font-size: 13px;
            }}
            """
            + TACTILE_SCROLLBAR_QSS
        )
        splitter.addWidget(self._detail_browser)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 3)
        root.addWidget(splitter, 1)

        actions_row = QHBoxLayout()
        actions_row.setSpacing(8)

        self._open_btn = QPushButton("Открыть в оверлее")
        self._open_btn.setObjectName("primaryButton")
        self._open_btn.clicked.connect(self._on_open_in_overlay)
        actions_row.addWidget(self._open_btn)

        self._copy_btn = QPushButton("Копировать")
        self._copy_btn.clicked.connect(self._on_copy_entry)
        actions_row.addWidget(self._copy_btn)

        self._export_btn = QPushButton("Экспорт в Markdown…")
        self._export_btn.clicked.connect(self._on_export_markdown)
        actions_row.addWidget(self._export_btn)

        actions_row.addStretch(1)

        self._delete_btn = QPushButton("Удалить")
        self._delete_btn.clicked.connect(self._on_delete_entry)
        actions_row.addWidget(self._delete_btn)

        self._clear_btn = QPushButton("Очистить всё")
        self._clear_btn.clicked.connect(self._on_clear_all)
        actions_row.addWidget(self._clear_btn)

        close_btn = QPushButton("Закрыть")
        close_btn.clicked.connect(self.accept)
        actions_row.addWidget(close_btn)

        root.addLayout(actions_row)

        self.refresh()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        if not self._dwm_styled:
            apply_win11_dark_titlebar(int(self.winId()))
            self._dwm_styled = True

    def refresh(self) -> None:
        """Обновляет список фильтров пресетов и отфильтрованные записи."""
        self._rebuild_preset_filter()
        self._refresh_entries()

    def _rebuild_preset_filter(self) -> None:
        current_data = self._preset_combo.currentData()
        selected_preset = str(current_data) if current_data is not None else ""

        seen: set[str] = set()
        preset_names: list[str] = []
        for entry in self._store.items():
            if entry.preset_name and entry.preset_name not in seen:
                seen.add(entry.preset_name)
                preset_names.append(entry.preset_name)

        self._preset_combo.blockSignals(True)
        self._preset_combo.clear()
        self._preset_combo.addItem("Все пресеты", "")
        for name in preset_names:
            self._preset_combo.addItem(name, name)
        idx = self._preset_combo.findData(selected_preset)
        self._preset_combo.setCurrentIndex(max(0, idx))
        self._preset_combo.blockSignals(False)

    def _refresh_entries(self) -> None:
        query = self._search_edit.text().strip()
        preset_data = self._preset_combo.currentData()
        preset_name = str(preset_data) if preset_data is not None else ""

        self._visible_entries = self._store.search(query, preset_name)
        self._entry_list.blockSignals(True)
        self._entry_list.clear()
        for entry in self._visible_entries:
            when = entry.created_at or entry.timestamp
            source_raw = entry.source_kind or entry.capture_mode
            source_label = _SOURCE_LABELS.get(source_raw, source_raw)
            title = f"{when} · {entry.preset_name} ({source_label})\n{entry.summary(64)}"
            item = QListWidgetItem(title)
            item.setData(Qt.ItemDataRole.UserRole, entry)
            self._entry_list.addItem(item)
        self._entry_list.blockSignals(False)

        self._count_label.setText(f"Найдено записей: {len(self._visible_entries)}")
        if self._visible_entries:
            self._entry_list.setCurrentRow(0)
            self._on_entry_selected(0)
        else:
            self._on_entry_selected(-1)

        has_any = bool(self._store.items())
        self._export_btn.setEnabled(bool(self._visible_entries))
        self._clear_btn.setEnabled(has_any)

    def _current_entry(self) -> HistoryEntry | None:
        row = self._entry_list.currentRow()
        if not (0 <= row < len(self._visible_entries)):
            return None
        return self._visible_entries[row]

    def _on_entry_selected(self, row: int) -> None:
        has_selection = 0 <= row < len(self._visible_entries)
        self._open_btn.setEnabled(has_selection)
        self._copy_btn.setEnabled(has_selection)
        self._delete_btn.setEnabled(has_selection)

        if not has_selection:
            self._detail_browser.setMarkdown(
                "*Нет выбранной записи.*\n\nВыберите запрос из списка слева или измените фильтр."
            )
            return

        entry = self._visible_entries[row]
        self._detail_browser.setMarkdown(self._format_entry_markdown(entry))

    @staticmethod
    def _format_entry_markdown(entry: HistoryEntry) -> str:
        when = entry.created_at or entry.timestamp
        source_raw = entry.source_kind or entry.capture_mode
        source_label = _SOURCE_LABELS.get(source_raw, source_raw)
        lines: list[str] = [
            f"### {entry.preset_name}",
            f"**Время:** {when} · **Источник:** {source_label}",
            "",
        ]
        if entry.input_preview:
            lines.extend([f"> {entry.input_preview}", ""])

        if not entry.results:
            lines.append("*Результаты провайдеров отсутствуют.*")
            return "\n".join(lines)

        for result in entry.results:
            sec = result.duration_ms / 1000.0
            lines.append(f"#### {result.provider.upper()} (`{result.model}`) · {sec:.1f} с")
            if result.ok:
                lines.append(result.text or "*Пустой ответ*")
            else:
                err = result.error or "Не удалось получить ответ"
                lines.append(f"**Ошибка:** {err}")
            lines.append("")

        return "\n".join(lines)

    def _on_open_in_overlay(self) -> None:
        entry = self._current_entry()
        if entry is not None:
            self.open_entry_requested.emit(entry)

    def _on_copy_entry(self) -> None:
        entry = self._current_entry()
        if entry is None:
            return
        ok_texts = [f"[{r.provider.upper()}]\n{r.text}" for r in entry.results if r.ok and r.text]
        if ok_texts:
            payload = "\n\n".join(ok_texts)
        else:
            payload = "\n\n".join(
                f"[{r.provider.upper()}] Ошибка: {r.error or 'Нет ответа'}" for r in entry.results
            )
        clipboard = QGuiApplication.clipboard()
        if clipboard is not None and payload:
            clipboard.setText(payload)

    def _on_export_markdown(self) -> None:
        entries = self._visible_entries or self._store.items()
        if not entries:
            return
        file_path, _selected_filter = QFileDialog.getSaveFileName(
            self,
            "Экспорт истории в Markdown",
            "grop-peek-history.md",
            "Markdown (*.md);;Все файлы (*)",
        )
        if not file_path:
            return
        markdown = self._store.export_markdown(entries)
        try:
            Path(file_path).write_text(markdown, encoding="utf-8", newline="\n")
        except OSError as exc:
            QMessageBox.warning(self, "GropPeek", f"Не удалось сохранить файл:\n{exc}")

    def _on_delete_entry(self) -> None:
        entry = self._current_entry()
        if entry is None:
            return
        try:
            deleted = self._store.delete(entry.id)
        except OSError as exc:
            QMessageBox.warning(self, "GropPeek", f"Не удалось обновить файл истории:\n{exc}")
            self.refresh()
            return
        if deleted:
            self.refresh()
            self.history_changed.emit()

    def _on_clear_all(self) -> None:
        if not self._store.items():
            return
        answer = QMessageBox.question(
            self,
            "Очистка истории",
            "Удалить все записи из истории запросов?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self._store.clear()
        except OSError as exc:
            QMessageBox.warning(self, "GropPeek", f"Не удалось обновить файл истории:\n{exc}")
            self.refresh()
            return
        self.refresh()
        self.history_changed.emit()
