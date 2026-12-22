"""Read-only views of format-1 run evidence and published files."""

import csv
import hashlib
import json
import re
import shutil
from io import BytesIO, StringIO
from pathlib import Path

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSortFilterProxyModel, Qt
from PySide6.QtGui import QPainter, QPixmap, QResizeEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFileDialog,
    QGraphicsScene,
    QGraphicsView,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QTableView,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..reporting.tables import COLUMNS, columns
from ..storage.history import PUBLISHED, HistoricalStudy, read_history
from ..storage.paths import io_path
from ..storage.recommendations import from_history, from_snapshot
from .recommendations import Recommendations


def display(value: object) -> str:
    if isinstance(value, dict) and set(value) == {"numerator", "denominator"}:
        return f"{value['numerator']}/{value['denominator']}"
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False)
    return "—" if value is None else str(value)


class Evidence(QAbstractTableModel):
    """Expose unrounded saved values without allocating a widget per cell."""

    def __init__(self) -> None:
        super().__init__()
        self.fields: list[str] = []
        self.rows: list[dict] = []

    def show_rows(self, name: str, rows: list[dict]) -> None:
        self.beginResetModel()
        # Run identity stays above the table. Preserve older table schemas.
        self.fields = (
            columns(name, rows)[1:]
            if name in COLUMNS
            else [key for key in rows[0] if key != "run_id"]
            if rows
            else []
        )
        if "lunar_delta" in self.fields:
            priority = [
                "percentage",
                "metric_id",
                "value",
                "lunar_delta",
                "unit",
                "review_flags",
                "sign_reversals",
                "offset_xy",
                "reason",
            ]
            self.fields = priority + [k for k in self.fields if k not in priority]
        elif "contrast_ratio" in self.fields:
            priority = [
                "percentage",
                "window_px",
                "scale",
                "contrast_ratio",
                "delta_ratio",
                "windows",
                "review_endpoints",
            ]
            self.fields = priority + [k for k in self.fields if k not in priority]
        self.rows = rows
        self.endResetModel()

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return len(self.rows)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return len(self.fields)

    def data(
        self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole
    ) -> str | None:
        if index.isValid() and role in (
            Qt.ItemDataRole.DisplayRole,
            Qt.ItemDataRole.ToolTipRole,
        ):
            return display(self.rows[index.row()].get(self.fields[index.column()]))
        return None

    def headerData(
        self,
        section: int,
        orientation: Qt.Orientation,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> str | None:
        if role == Qt.ItemDataRole.DisplayRole:
            if orientation == Qt.Orientation.Horizontal:
                return self.fields[section].replace("_", " ").capitalize()
            return str(section + 1)
        return None


class Plot(QGraphicsView):
    def __init__(self) -> None:
        super().__init__()
        self.setScene(QGraphicsScene(self))
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)

    def fit(self) -> None:
        self.fitInView(self.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.fit()


class Results(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.saved: dict = {}
        self.study: HistoricalStudy | None = None
        self.directory: Path | None = None
        layout = QVBoxLayout(self)
        navigation = QHBoxLayout()
        browse = QPushButton("Browse output folder…")
        browse.clicked.connect(self.browse)
        self.history = QComboBox()
        self.history.setPlaceholderText("Select a run ID")
        self.history.activated.connect(self.select_run)
        choose = QPushButton("Open run.json…")
        choose.clicked.connect(self.choose)
        navigation.addWidget(browse)
        navigation.addWidget(self.history, 1)
        navigation.addWidget(choose)
        historical = QPushButton("Import verified results…")
        historical.clicked.connect(self.choose_history)
        navigation.addWidget(historical)
        layout.addLayout(navigation)
        self.message = QLabel()
        self.title = QLabel("Open a saved CLI or desktop run.")
        for item in (self.message, self.title):
            item.setWordWrap(True)
            item.setTextFormat(Qt.TextFormat.PlainText)
            item.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            layout.addWidget(item)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)
        self.summary = QPlainTextEdit()
        self.summary.setReadOnly(True)
        self.tabs.addTab(self.summary, "Overview and findings")
        tables = QWidget()
        column = QVBoxLayout(tables)
        tools = QHBoxLayout()
        self.names = QComboBox()
        self.names.addItems([key.capitalize() for key in COLUMNS])
        self.names.currentIndexChanged.connect(self.show_table)
        self.search = QLineEdit()
        self.search.setPlaceholderText(
            "Filter all columns by ID, metric, reason or value"
        )
        self.model = Evidence()
        self.filtered = QSortFilterProxyModel(self)
        self.filtered.setSourceModel(self.model)
        self.filtered.setFilterKeyColumn(-1)
        self.filtered.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.search.textChanged.connect(self.filtered.setFilterFixedString)
        self.count = QLabel()
        self.search.textChanged.connect(self.count_rows)
        tools.addWidget(self.names)
        tools.addWidget(self.search, 1)
        tools.addWidget(self.count)
        column.addLayout(tools)
        scope = QHBoxLayout()
        self.filters = {}
        for caption, key in (
            ("Object", "object_id"),
            ("Session", "session_id"),
            ("Recording", "recording_id"),
            ("Role", "role"),
        ):
            box = QComboBox()
            box.setSizeAdjustPolicy(
                QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
            )
            box.currentIndexChanged.connect(self.show_table)
            scope.addWidget(QLabel(caption))
            scope.addWidget(box, 1)
            self.filters[key] = box
        column.addLayout(scope)
        self.table = QTableView()
        self.table.setModel(self.filtered)
        self.table.setAlternatingRowColors(True)
        self.table.setWordWrap(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setMaximumSectionSize(400)
        column.addWidget(self.table)
        self.tabs.addTab(tables, "Tables and exclusions")
        plots = QWidget()
        column = QVBoxLayout(plots)
        controls = QHBoxLayout()
        self.figures = QComboBox()
        self.figures.currentTextChanged.connect(self.preview)
        controls.addWidget(self.figures, 1)
        self.plot = Plot()
        for caption, action in (
            ("Fit", self.plot.fit),
            ("1:1", self.plot.resetTransform),
        ):
            button = QPushButton(caption)
            button.clicked.connect(action)
            controls.addWidget(button)
        column.addLayout(controls)
        column.addWidget(self.plot)
        self.tabs.addTab(plots, "Figures")
        self.context = QPlainTextEdit()
        self.context.setReadOnly(True)
        self.tabs.addTab(self.context, "Saved inputs and provenance")
        self.recommendations = Recommendations()
        self.tabs.addTab(self.recommendations, "Recommendations")
        files = QHBoxLayout()
        self.artifacts = QComboBox()
        self.copy = QPushButton("Copy export to folder…")
        self.copy.clicked.connect(self.copy_export)
        files.addWidget(self.artifacts, 1)
        files.addWidget(self.copy)
        self.bundle_button = QPushButton("XLSX / SVG / PDF…")
        self.bundle_button.setEnabled(False)
        self.bundle_button.clicked.connect(self.bundle)
        files.addWidget(self.bundle_button)
        layout.addLayout(files)
        self.tabs.setEnabled(False)
        self.copy.setEnabled(False)

    def choose_history(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Select the D74 publication manifest", "", "Manifest (manifest.json)"
        )
        if path:
            self.open_history(Path(path))

    def open_history(self, path: Path) -> None:
        try:
            study = read_history(path)
        except (ValueError, OSError) as error:
            self.message.setText(f"Could not verify {path}: {error}")
            return
        self.study = study
        self.saved = {}
        self.history.setCurrentIndex(-1)
        self.directory = path.parent
        self.title.setText(
            f"Historical D74 · {study.manifest['run']} · read only\n{path}"
        )
        self.message.clear()
        self.summary.setPlainText(
            "Original measurements from a separate study script. No stacks were reprocessed.\n"
            f"SHA-256 verified against the supplied manifest · {len(study.manifest['sha256'])} archived files and four published copies.\n"
            f"{len(study.tables['scores'])} stacks · {len(study.tables['summary'])} session summary rows\n"
            "Scores include within-recording changes and Pareto membership. In Summary, n is the denominator for front_count."
        )
        self.context.setPlainText(
            json.dumps(
                dict(
                    manifest=study.manifest, start=study.start, complete=study.complete
                ),
                indent=2,
                ensure_ascii=False,
            )
        )
        self.present(list(PUBLISHED))

    def choose(self) -> None:
        name, _ = QFileDialog.getOpenFileName(
            self, "Open saved run", "", "Snapshot (run.json)"
        )
        if name:
            self.history.setCurrentIndex(-1)
            self.open(Path(name).parent)

    def browse(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "Folder containing run directories"
        )
        if folder:
            self.list_runs(Path(folder))

    def list_runs(self, root: Path) -> None:
        self.history.clear()
        try:
            for path in sorted(io_path(root).iterdir(), reverse=True):
                if (path / "run.json").is_file():
                    self.history.addItem(path.name, str(root / path.name))
            self.history.setCurrentIndex(-1)
            self.message.setText("" if self.history.count() else "No saved runs found.")
        except OSError as error:
            self.message.setText(str(error))

    def select_run(self, index: int) -> None:
        if index >= 0:
            self.open(Path(self.history.itemData(index)))

    def open(self, directory: Path) -> None:
        from ..runs import read_run

        try:
            saved = read_run(directory)
            if not isinstance(saved["tables"], dict):
                raise ValueError("Invalid run tables")
            overview = [
                f"Started (UTC)   {saved['started_utc']}",
                f"Elapsed seconds   {saved['elapsed_seconds']}",
                f"Registry   {saved['registry_path']}",
                f"Batch summarized   {display(saved.get('batch_summarized'))}",
                f"Diagnostics   {display(saved.get('diagnostics'))}",
            ]
            if saved["status"] != "complete":
                overview.append(
                    f"Partial run   ·   Stopped at {display(saved['stopped_at'])}"
                )
            for key in ("error", "log_error"):
                if key in saved:
                    overview.append(str(saved[key]))
            settings = saved.get("settings") or {}
            if settings.get("lunar_review"):
                overview.append(
                    "Lunar review · No recommendation. Check terrain, shadows and alignment before using paired changes. Trials are diagnostics only."
                )
            for metric in settings.get("metrics", []):
                overview.append(
                    f"{metric['implementation_id']}   [{metric['unit']}]   {display(metric['parameters'])}"
                )
            review = [
                r
                for r in saved["tables"].get("measurements", [])
                if r.get("review_endpoints") and r.get("scale") == "primary"
            ]
            if review:
                overview.append(
                    f"Review endpoint codes in {len(review)} detail regions. Check for clipping and shadows before interpreting contrast."
                )
            for rec in saved["recordings"]:
                identity = rec["recording"]
                scope = " / ".join(
                    identity[k] for k in ("object_id", "session_id", "recording_id")
                )
                overview.append(
                    f"\n{scope}   [{rec['role']}]   ROI verified {rec['inspection']['verified']}   Compared {rec['compared']}"
                )
                for review_row in rec.get("lunar_reviews", []):
                    if review_row["flags"]:
                        overview.append(
                            f"  {review_row['stack']['stack_id']} {review_row['metric']} — {', '.join(review_row['flags'])}"
                        )
                for check in rec.get("verification", []):
                    if check["failure"]:
                        overview.append(
                            f"  Verification failed — {check['failure']['explanation']}"
                        )
                for warning in rec["inspection"].get("warnings", []):
                    overview.append(
                        f"  Warning {warning['code']} — {warning['explanation']}"
                    )
                for item in rec["findings"]:
                    reason = item["reason"]
                    stack = item.get("subject", {}).get("stack_id")
                    prefix = f"{stack}   " if stack else ""
                    overview.append(
                        f"  {prefix}{reason['code']} — {reason['explanation']}"
                    )
            context = json.dumps(
                {k: v for k, v in saved.items() if k != "tables"},
                indent=2,
                ensure_ascii=False,
            )
        except (
            OSError,
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
            RecursionError,
        ) as error:
            self.message.setText(f"Could not open {directory}: {error}")
            self.history.setCurrentIndex(-1)
            return
        self.study = None
        self.saved = saved
        self.directory = directory
        title = f"{saved['status'].upper()}   ·   {saved['run_id']}\n{directory}"
        if "export_sha256" not in saved:
            title += "\nLegacy snapshot without export checksums. Figure identity is unverified."
        self.title.setText(title)
        self.message.clear()
        self.summary.setPlainText("\n".join(overview))
        import hashlib

        try:
            current = hashlib.sha256(
                Path(saved["registry_path"]).read_bytes()
            ).hexdigest()
            if current != saved["settings"]["registry"]["sha256"]:
                self.message.setText(
                    "Historical results · source registry changed since analysis."
                )
        except (OSError, ValueError, TypeError, KeyError):
            self.message.setText("Historical results · current registry unavailable.")
        self.context.setPlainText(context)
        exports = [
            name
            for name in saved["artifacts"]
            if name in {f"{k}.csv" for k in COLUMNS}
            or re.fullmatch(r"figure-[0-9]{4,}\.(png|pdf)", name)
        ]
        self.present(exports)

    def present(self, exports: list[str]) -> None:
        self.bundle_button.setEnabled(bool(self.saved.get("tables")))
        self.recommendations.populate(
            from_history(self.study) if self.study else from_snapshot(self.saved)
        )
        self.search.clear()
        self.names.blockSignals(True)
        self.names.clear()
        self.names.addItems(
            [key.capitalize() for key in (self.study.tables if self.study else COLUMNS)]
        )
        self.names.blockSignals(False)
        self.show_table(reset=True)
        self.tabs.setEnabled(True)
        self.tabs.setCurrentIndex(0)
        self.artifacts.clear()
        self.artifacts.addItems(exports)
        self.copy.setEnabled(bool(exports))
        self.figures.clear()
        self.figures.addItems([name for name in exports if name.endswith(".png")])
        self.tabs.setTabEnabled(2, bool(self.figures.count()))

    def show_table(self, *_, reset: bool = False) -> None:
        name = self.names.currentText().lower()
        tables = self.study.tables if self.study else self.saved.get("tables", {})
        rows = tables.get(name, [])
        aliases = (
            {
                "object_id": "planet",
                "session_id": "session",
                "recording_id": "recording",
            }
            if self.study
            else {}
        )
        for key, box in self.filters.items():
            field = aliases.get(key, key)
            current = None if reset else box.currentData()
            items = sorted(
                {str(row[field]) for row in rows if row.get(field) is not None}
            )
            box.blockSignals(True)
            box.clear()
            box.addItem("All")
            for item in items:
                box.addItem(item, item)
            box.setEnabled(bool(items))
            if current in items:
                box.setCurrentIndex(items.index(current) + 1)
                rows = [row for row in rows if str(row.get(field)) == current]
            box.blockSignals(False)
        self.model.show_rows(name, rows)
        self.table.resizeColumnsToContents()
        for i in range(self.model.columnCount()):
            self.table.setColumnWidth(i, max(56, self.table.columnWidth(i) + 18))
        self.count_rows()

    def count_rows(self) -> None:
        self.count.setText(
            f"{self.filtered.rowCount()} of {self.model.rowCount()} rows"
        )

    def artifact(self, name: str) -> bytes:
        """Check the exact bytes that will be displayed or copied."""
        path = io_path(self.directory) / name
        if path.is_symlink() or not path.is_file():
            raise OSError(f"Unavailable export: {name}")
        data = path.read_bytes()
        if self.study:
            if (
                self.study.manifest["published"].get(name)
                != hashlib.sha256(data).hexdigest()
            ):
                raise ValueError(f"Export checksum mismatch: {name}")
        elif "export_sha256" in self.saved:
            hashes = self.saved["export_sha256"]
            if (
                not isinstance(hashes, dict)
                or hashes.get(name) != hashlib.sha256(data).hexdigest()
            ):
                raise ValueError(f"Export checksum mismatch: {name}")
        elif name.endswith(".csv"):
            table = Path(name).stem
            rows = csv.reader(StringIO(data.decode("utf-8"), newline=""), strict=True)
            header = next(rows, None)
            columns = COLUMNS[table].split()
            legacy = [
                c
                for c in columns
                if c not in {"minimum", "maximum", "positive", "negative", "zero"}
            ]
            if header not in (columns, legacy):
                raise ValueError(f"Unexpected CSV header: {name}")
            count = 0
            for row in rows:
                if not row or row[0] != self.saved["run_id"]:
                    raise ValueError(f"CSV run ID mismatch: {name}")
                count += 1
            if count != len(self.saved["tables"].get(table, [])):
                raise ValueError(f"CSV row count mismatch: {name}")
        return data

    def preview(self, name: str) -> None:
        scene = self.plot.scene()
        scene.clear()
        if not name:
            return
        try:
            image = QPixmap()
            if not image.loadFromData(self.artifact(name), "PNG"):
                raise ValueError(f"Unreadable image: {name}")
            scene.addPixmap(image)
        except (OSError, ValueError) as error:
            scene.addText(str(error))
        scene.setSceneRect(scene.itemsBoundingRect())
        self.plot.fit()

    def bundle(self) -> None:
        from ..reporting.bundle import bundle

        root = QFileDialog.getExistingDirectory(self, "New report under…")
        if root:
            try:
                from .task import busy

                saved = self.saved
                path = busy(
                    self, "Preparing report…", lambda: bundle(Path(root), saved)
                )
                self.message.setText(f"Exported {path}")
            except Exception as exc:
                self.message.setText(f"Report failed: {exc}")

    def copy_export(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "Copy published file without overwriting existing files"
        )
        if not folder:
            return
        name = self.artifacts.currentText()
        target = io_path(Path(folder)) / name
        created = False
        try:
            for marker in (
                "run.json",
                "run.json.part",
                "run.log.part",
                "run.log",
                "manifest.json",
            ):
                if (target.parent / marker).exists():
                    raise ValueError("Choose a destination outside a run directory.")
            data = self.artifact(name)
            with BytesIO(data) as source, target.open("xb") as destination:
                created = True
                shutil.copyfileobj(source, destination)
            self.message.setText(f"Copied {target}")
        except (OSError, ValueError, csv.Error) as error:
            self.message.setText(f"Could not copy {name}: {error}")
            if created:
                try:
                    target.unlink(missing_ok=True)
                except OSError as cleanup:
                    self.message.setText(f"Partial copy at {target}: {cleanup}")
