"""Optional desktop stack review launcher."""

import sys
from pathlib import Path


def main() -> int:
    try:
        from PySide6.QtWidgets import QApplication
    except ModuleNotFoundError as error:
        raise SystemExit("Install the gui extra to run afs-gui.") from error

    from .window import ReviewWindow

    app = QApplication(sys.argv)
    window = ReviewWindow()
    window.show()
    if len(sys.argv) == 2:
        window.open_registry(Path(sys.argv[1]))
    return app.exec()
