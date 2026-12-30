"""Хранилище истории последних ответов в памяти и на диске (history.json)."""

from __future__ import annotations

import json
import os
import tempfile
import uuid
from collections import deque
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class ProviderResult:
    """Результат одного запроса к CLI-провайдеру."""

    provider: str
    model: str
    ok: bool
    text: str
    duration_ms: int
    error: str | None = None


@dataclass(frozen=True)
class HistoryEntry:
    """Одна запись истории запросов (скриншот или текст из буфера)."""

    timestamp: str
    preset_name: str
    capture_mode: str
    results: tuple[ProviderResult, ...]
    id: str = ""
    created_at: str = ""
    source_kind: str = ""
    input_preview: str = ""
    output_format: str = "short"

    def summary(self, max_len: int = 72) -> str:
        """Короткая строка для отображения в меню трея и списке истории."""
        parts = [f"{r.provider}: {r.text}" for r in self.results if r.ok]
        body = " | ".join(parts) if parts else "Ошибка"
        label = f"[{self.timestamp}] {body}"
        if len(label) <= max_len:
            return label
        return label[: max_len - 1] + "…"


def _parse_provider_result(raw: object) -> ProviderResult | None:
    if not isinstance(raw, dict):
        return None
    provider = str(raw.get("provider", "")).strip()
    model = str(raw.get("model", "")).strip()
    if not provider:
        return None
    duration_raw = raw.get("duration_ms", 0)
    duration_ms = (
        int(duration_raw)
        if isinstance(duration_raw, (int, float)) and not isinstance(duration_raw, bool)
        else 0
    )
    error_raw = raw.get("error")
    error = str(error_raw) if isinstance(error_raw, str) else None
    return ProviderResult(
        provider=provider,
        model=model,
        ok=bool(raw.get("ok", False)),
        text=str(raw.get("text", "")),
        duration_ms=max(0, duration_ms),
        error=error,
    )


def _parse_history_entry(raw: object) -> HistoryEntry | None:
    if not isinstance(raw, dict):
        return None
    timestamp = str(raw.get("timestamp", "")).strip()
    preset_name = str(raw.get("preset_name", "")).strip()
    capture_mode = str(raw.get("capture_mode", "")).strip()
    raw_results = raw.get("results", [])
    parsed_results: list[ProviderResult] = []
    if isinstance(raw_results, list):
        for item in raw_results:
            parsed = _parse_provider_result(item)
            if parsed is not None:
                parsed_results.append(parsed)
    entry_id = str(raw.get("id", "")).strip() or uuid.uuid4().hex[:12]
    created_at = str(raw.get("created_at", "")).strip()
    if not timestamp and created_at:
        timestamp = created_at[-8:]
    return HistoryEntry(
        timestamp=timestamp,
        preset_name=preset_name,
        capture_mode=capture_mode,
        results=tuple(parsed_results),
        id=entry_id,
        created_at=created_at,
        source_kind=str(raw.get("source_kind", "")),
        input_preview=str(raw.get("input_preview", "")),
        output_format=str(raw.get("output_format", "short")) or "short",
    )


def _entry_matches_query(entry: HistoryEntry, query_folded: str) -> bool:
    if not query_folded:
        return True
    haystacks: list[str] = [
        entry.preset_name,
        entry.input_preview,
        entry.created_at,
        entry.source_kind,
    ]
    for res in entry.results:
        haystacks.append(res.text)
        haystacks.append(res.model)
        if res.error:
            haystacks.append(res.error)
    return any(query_folded in field.casefold() for field in haystacks if field)


class HistoryStore:
    """Ограниченный кольцевой буфер последних записей с опциональной записью на диск."""

    def __init__(
        self,
        max_items: int = 200,
        path: Path | None = None,
        persist: bool = False,
    ) -> None:
        self._max_items = max(1, max_items)
        self._path = path
        self._persist = persist
        self._items: deque[HistoryEntry] = deque(maxlen=self._max_items)
        if self._persist and self._path is not None:
            self.load()

    def add(
        self,
        preset_name: str,
        capture_mode: str,
        results: list[ProviderResult] | tuple[ProviderResult, ...],
        *,
        source_kind: str = "",
        input_preview: str = "",
        output_format: str = "short",
    ) -> HistoryEntry:
        """Добавляет новую запись в начало истории и сохраняет на диск при persist=True."""
        now = datetime.now()
        entry = HistoryEntry(
            timestamp=now.strftime("%H:%M:%S"),
            preset_name=preset_name,
            capture_mode=capture_mode,
            results=tuple(results),
            id=uuid.uuid4().hex[:12],
            created_at=now.strftime("%Y-%m-%d %H:%M:%S"),
            source_kind=source_kind,
            input_preview=input_preview,
            output_format=output_format,
        )
        self._items.appendleft(entry)
        if self._persist and self._path is not None:
            self.save()
        return entry

    def items(self) -> list[HistoryEntry]:
        """Возвращает копию списка записей от новых к старым."""
        return list(self._items)

    def recent(self, limit: int = 10) -> list[HistoryEntry]:
        """Возвращает не более limit самых новых записей."""
        if limit <= 0:
            return []
        return list(self._items)[:limit]

    def search(self, query: str = "", preset_name: str = "") -> list[HistoryEntry]:
        """Ищет записи по подстроке (без учёта регистра) и фильтрует по имени пресета."""
        query_folded = query.strip().casefold()
        preset_folded = preset_name.strip().casefold()
        matched: list[HistoryEntry] = []
        for entry in self._items:
            if preset_folded and entry.preset_name.strip().casefold() != preset_folded:
                continue
            if _entry_matches_query(entry, query_folded):
                matched.append(entry)
        return matched

    def delete(self, entry_id: str) -> bool:
        """Удаляет запись по id; возвращает True, если запись найдена и удалена."""
        if not entry_id:
            return False
        kept = [entry for entry in self._items if entry.id != entry_id]
        if len(kept) == len(self._items):
            return False
        self._items = deque(kept, maxlen=self._max_items)
        if self._persist and self._path is not None:
            self.save()
        return True

    def clear(self) -> None:
        """Очищает историю в памяти и на диске при persist=True."""
        self._items.clear()
        if self._persist and self._path is not None:
            self.save()

    def configure(
        self,
        max_items: int,
        persist: bool,
        path: Path | None = None,
    ) -> None:
        """Обновляет лимит хранения и параметры персистентности без потери новых записей."""
        self._max_items = max(1, max_items)
        self._persist = persist
        if path is not None:
            self._path = path
        newest = list(self._items)[: self._max_items]
        self._items = deque(newest, maxlen=self._max_items)

    def load(self) -> None:
        """Загружает историю с диска; при повреждении JSON безопасно оставляет пустой список."""
        if self._path is None or not self._path.exists():
            return
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
        except OSError, json.JSONDecodeError:
            self._items = deque(maxlen=self._max_items)
            return
        if not isinstance(raw, list):
            self._items = deque(maxlen=self._max_items)
            return
        parsed: list[HistoryEntry] = []
        for item in raw:
            entry = _parse_history_entry(item)
            if entry is not None:
                parsed.append(entry)
            if len(parsed) >= self._max_items:
                break
        self._items = deque(parsed, maxlen=self._max_items)

    def merge_from_disk(self) -> None:
        """Объединяет записи в памяти с history.json (приоритет у записей в памяти)."""
        disk_entries: list[HistoryEntry] = []
        if self._path is not None and self._path.exists():
            try:
                raw = json.loads(self._path.read_text(encoding="utf-8"))
            except OSError, json.JSONDecodeError:
                raw = None
            if isinstance(raw, list):
                for item in raw:
                    entry = _parse_history_entry(item)
                    if entry is not None:
                        disk_entries.append(entry)

        merged: list[HistoryEntry] = []
        seen_ids: set[str] = set()
        for entry in (*self._items, *disk_entries):
            if entry.id and entry.id in seen_ids:
                continue
            if entry.id:
                seen_ids.add(entry.id)
            merged.append(entry)
            if len(merged) >= self._max_items:
                break
        self._items = deque(merged, maxlen=self._max_items)
        if self._persist and self._path is not None:
            self.save()

    def save(self) -> None:
        """Атомарно сохраняет историю на диск в UTF-8 JSON без BOM."""
        if self._path is None:
            return
        target = self._path
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = (
            json.dumps(
                [asdict(entry) for entry in self._items],
                ensure_ascii=False,
                indent=2,
            )
            + "\n"
        )
        fd, tmp_name = tempfile.mkstemp(prefix=".history-", suffix=".tmp", dir=str(target.parent))
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(payload)
            os.replace(tmp_path, target)
        except OSError:
            tmp_path.unlink(missing_ok=True)
            raise

    def export_markdown(self, entries: list[HistoryEntry] | None = None) -> str:
        """Экспортирует выбранные или все записи истории в читаемый Markdown."""
        target_entries = entries if entries is not None else self.items()
        lines: list[str] = ["# История GropPeek", ""]
        if not target_entries:
            lines.append("_История пуста._")
            return "\n".join(lines) + "\n"

        for entry in target_entries:
            when = entry.created_at or entry.timestamp
            source_info = entry.source_kind or entry.capture_mode
            lines.append(f"## [{when}] {entry.preset_name} ({source_info})")
            if entry.input_preview:
                lines.append(f"- Ввод: `{entry.input_preview}`")
            if not entry.results:
                lines.append("- Результат: _нет данных_")
            for res in entry.results:
                status = "OK" if res.ok else "Ошибка"
                body = res.text.strip() if res.ok else (res.error or "Неизвестная ошибка")
                lines.append(
                    f"- **{res.provider}** (`{res.model}`, {res.duration_ms} мс, {status}): {body}"
                )
            lines.append("")
        return "\n".join(lines)
