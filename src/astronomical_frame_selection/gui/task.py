"""Keep the event loop responsive during blocking file work."""

from collections.abc import Callable

from PySide6.QtCore import QEventLoop, Qt
from PySide6.QtWidgets import QProgressDialog, QWidget


def busy[T](parent: QWidget, title: str, task: Callable[[], T]) -> T:
    from .repeatability import Work

    job = Work(task)
    dialog = QProgressDialog(title, "", 0, 0, parent)
    dialog.setWindowModality(Qt.WindowModality.ApplicationModal)
    dialog.setCancelButton(None)
    dialog.setWindowFlag(Qt.WindowType.WindowCloseButtonHint, False)
    dialog.setMinimumDuration(0)
    loop = QEventLoop()
    job.finished.connect(loop.quit, Qt.ConnectionType.QueuedConnection)
    dialog.show()
    job.start()
    loop.exec()
    job.wait()
    dialog.close()
    dialog.deleteLater()
    if job.error:
        raise ValueError(job.error)
    return job.result
