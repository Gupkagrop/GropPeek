"""Общие фикстуры pytest для чистого жизненного цикла QApplication (offscreen)."""

from __future__ import annotations

import gc
import os
from collections.abc import Iterator
from typing import cast

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QApplication


@pytest.fixture(scope="session")
def qapp() -> Iterator[QApplication]:
    """Создаёт общий offscreen-экземпляр QApplication и чисто очищает окна в конце сессии."""
    existing = QApplication.instance()
    app = QApplication([]) if existing is None else cast(QApplication, existing)
    yield app
    for widget in list(app.topLevelWidgets()):
        widget.hide()
        widget.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()
    gc.collect()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()
