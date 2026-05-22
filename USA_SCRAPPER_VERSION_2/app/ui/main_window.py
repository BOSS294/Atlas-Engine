from __future__ import annotations

import csv
import json
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..collector import FreeBusinessCollector
from ..config import DEFAULT_COUNTRY, DEFAULT_LIMIT


class MainWindow(QMainWindow):
    def __init__(self, db):
        super().__init__()
        self.db = db
        self.collector = None
        self.records = []

        self.setWindowTitle("USA Scrapper v2 - Free Local Business Data")
        self.resize(1680, 1020)
        self.setFont(QFont("Segoe UI", 10))

        self._build_ui()
        self._load_state()
        self.refresh_data()

        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self.refresh_data)
        self.refresh_timer.start(5000)

    def closeEvent(self, event):
        try:
            if self.collector and self.collector.isRunning():
                self.collector.stop()
                self.collector.wait(10000)
        except Exception:
            pass
        super().closeEvent(event)

    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(18, 18, 18, 18)
        outer.setSpacing(18)

        self.sidebar = QFrame()
        self.sidebar.setObjectName("Sidebar")
        self.sidebar.setFixedWidth(320)
        side = QVBoxLayout(self.sidebar)
        side.setContentsMargins(22, 22, 22, 22)
        side.setSpacing(14)

        brand = QLabel("USA SCRAPPER v2")
        brand.setObjectName("Brand")
        subtitle = QLabel("Free OSM business collection")
        subtitle.setObjectName("SubBrand")
        side.addWidget(brand)
        side.addWidget(subtitle)

        hint = QLabel(
            "Collect public local business records for USA and Canada regions. "
            "The app resolves state and province boundaries through OpenStreetMap and enriches websites for email discovery."
        )
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        side.addWidget(hint)

        self.country = QComboBox()
        self.country.addItems(["USA", "Canada"])

        self.region = QLineEdit()
        self.region.setPlaceholderText("Enter a state, province, or territory")

        self.keyword = QLineEdit()
        self.keyword.setPlaceholderText("Optional keyword filter, e.g. dentist, salon, cafe")

        self.limit = QSpinBox()
        self.limit.setRange(25, 5000)
        self.limit.setSingleStep(25)

        self.crawl_websites = QCheckBox("Visit websites to find email addresses")
        self.crawl_websites.setChecked(True)

        form = QGridLayout()
        form.setHorizontalSpacing(10)
        form.setVerticalSpacing(10)
        form.addWidget(QLabel("Country"), 0, 0)
        form.addWidget(self.country, 0, 1)
        form.addWidget(QLabel("Region"), 1, 0)
        form.addWidget(self.region, 1, 1)
        form.addWidget(QLabel("Keyword"), 2, 0)
        form.addWidget(self.keyword, 2, 1)
        form.addWidget(QLabel("Limit"), 3, 0)
        form.addWidget(self.limit, 3, 1)
        side.addLayout(form)
        side.addWidget(self.crawl_websites)

        self.btn_start = QPushButton("Start Collection")
        self.btn_start.setObjectName("PrimaryButton")
        self.btn_stop = QPushButton("Stop")
        self.btn_stop.setObjectName("DangerButton")
        self.btn_export_csv = QPushButton("Export CSV")
        self.btn_export_csv.setObjectName("SecondaryButton")
        self.btn_export_json = QPushButton("Export JSON")
        self.btn_export_json.setObjectName("SecondaryButton")
        self.btn_refresh = QPushButton("Refresh View")
        self.btn_refresh.setObjectName("SuccessButton")

        self.btn_start.clicked.connect(self.start_collection)
        self.btn_stop.clicked.connect(self.stop_collection)
        self.btn_export_csv.clicked.connect(self.export_csv)
        self.btn_export_json.clicked.connect(self.export_json)
        self.btn_refresh.clicked.connect(self.refresh_data)

        side.addWidget(self.btn_start)
        side.addWidget(self.btn_stop)
        side.addWidget(self.btn_export_csv)
        side.addWidget(self.btn_export_json)
        side.addWidget(self.btn_refresh)
        side.addStretch(1)

        self.status_label = QLabel("Ready")
        self.status_label.setObjectName("Hint")
        self.status_label.setWordWrap(True)
        side.addWidget(self.status_label)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        side.addWidget(self.progress)

        outer.addWidget(self.sidebar)

        self.main_panel = QFrame()
        self.main_panel.setObjectName("Panel")
        main_layout = QVBoxLayout(self.main_panel)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(16)

        header = QHBoxLayout()
        title_wrap = QVBoxLayout()
        title = QLabel("Free local business intelligence")
        title.setObjectName("SectionTitle")
        desc = QLabel("Name, website status, and email capture from free public data sources.")
        desc.setObjectName("Hint")
        title_wrap.addWidget(title)
        title_wrap.addWidget(desc)
        header.addLayout(title_wrap)
        header.addStretch(1)
        main_layout.addLayout(header)

        metrics = QHBoxLayout()
        metrics.setSpacing(12)
        self.metric_total = self._metric_card("Total businesses", "0")
        self.metric_site = self._metric_card("With website", "0")
        self.metric_email = self._metric_card("With email", "0")
        self.metric_region = self._metric_card("Current region", "-")
        for card in [self.metric_total, self.metric_site, self.metric_email, self.metric_region]:
            metrics.addWidget(card)
        main_layout.addLayout(metrics)

        splitter = QSplitter(Qt.Vertical)

        table_frame = QFrame()
        table_frame.setObjectName("Card")
        table_layout = QVBoxLayout(table_frame)
        table_layout.setContentsMargins(14, 14, 14, 14)
        table_layout.setSpacing(10)

        table_header = QLabel("Collected records")
        table_header.setObjectName("SectionTitle")
        table_layout.addWidget(table_header)

        self.table = QTableWidget(0, 9)
        self.table.setHorizontalHeaderLabels([
            "Business Name",
            "Category",
            "Region",
            "Country",
            "Has Website",
            "Email",
            "Website URL",
            "Phone",
            "Source",
        ])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        table_layout.addWidget(self.table)
        splitter.addWidget(table_frame)

        log_frame = QFrame()
        log_frame.setObjectName("Card")
        log_layout = QVBoxLayout(log_frame)
        log_layout.setContentsMargins(14, 14, 14, 14)
        log_layout.setSpacing(10)

        log_header = QLabel("Activity log")
        log_header.setObjectName("SectionTitle")
        log_layout.addWidget(log_header)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(5000)
        log_layout.addWidget(self.log)
        splitter.addWidget(log_frame)
        splitter.setSizes([680, 240])

        main_layout.addWidget(splitter, 1)
        outer.addWidget(self.main_panel, 1)

    def _metric_card(self, title: str, value: str):
        card = QFrame()
        card.setObjectName("Card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(6)
        label = QLabel(title)
        label.setObjectName("MetricLabel")
        metric_value = QLabel(value)
        metric_value.setObjectName("MetricValue")
        layout.addWidget(label)
        layout.addWidget(metric_value)
        card.metric_value = metric_value
        return card

    def _load_state(self):
        self.country.setCurrentText(self.db.load_setting("country", DEFAULT_COUNTRY))
        self.region.setText(self.db.load_setting("region", ""))
        self.keyword.setText(self.db.load_setting("keyword", ""))
        self.limit.setValue(int(self.db.load_setting("limit", str(DEFAULT_LIMIT))))
        self.crawl_websites.setChecked(self.db.load_setting("crawl_websites", "1") != "0")

    def _save_state(self):
        self.db.save_setting("country", self.country.currentText())
        self.db.save_setting("region", self.region.text().strip())
        self.db.save_setting("keyword", self.keyword.text().strip())
        self.db.save_setting("limit", str(self.limit.value()))
        self.db.save_setting("crawl_websites", "1" if self.crawl_websites.isChecked() else "0")

    def append_log(self, message: str):
        self.log.appendPlainText(message)

    def refresh_data(self):
        self.records = self.db.list_businesses(limit=5000)
        stats = self.db.fetch_stats()
        self.metric_total.metric_value.setText(str(stats.get("total", 0) or 0))
        self.metric_site.metric_value.setText(str(stats.get("with_website", 0) or 0))
        self.metric_email.metric_value.setText(str(stats.get("with_email", 0) or 0))
        self.metric_region.metric_value.setText(self.region.text().strip() or "-")
        self._reload_table()

    def _reload_table(self):
        self.table.setRowCount(0)
        for record in self.records:
            row = self.table.rowCount()
            self.table.insertRow(row)
            values = [
                record.get("business_name", ""),
                record.get("category", ""),
                record.get("region", ""),
                record.get("country", ""),
                "Yes" if int(record.get("has_website", 0) or 0) else "No",
                record.get("email", ""),
                record.get("website_url", ""),
                record.get("phone", ""),
                record.get("source_name", ""),
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                self.table.setItem(row, column, item)
        self.table.resizeColumnsToContents()

    def start_collection(self):
        if self.collector and self.collector.isRunning():
            QMessageBox.information(self, "Collection running", "A collection job is already active.")
            return

        region = self.region.text().strip()
        if not region:
            QMessageBox.warning(self, "Missing region", "Enter a state, province, or territory.")
            return

        self._save_state()
        params = {
            "country": self.country.currentText(),
            "region": region,
            "keyword": self.keyword.text().strip(),
            "limit": self.limit.value(),
            "crawl_websites": self.crawl_websites.isChecked(),
        }

        self.collector = FreeBusinessCollector(self.db, params)
        self.collector.log.connect(self.append_log)
        self.collector.progress.connect(self._on_progress)
        self.collector.record_saved.connect(self._on_record_saved)
        self.collector.finished_run.connect(self._on_finished)

        self.progress.setRange(0, 0)
        self.progress.setFormat("Working...")
        self.status_label.setText(f"Collecting {params['region']} in {params['country']}...")
        self.btn_start.setEnabled(False)
        self.collector.start()
        self.append_log(f"Started collection for {params['region']}, {params['country']}.")

    def stop_collection(self):
        if self.collector and self.collector.isRunning():
            self.collector.stop()
            self.append_log("Stop requested.")
            self.status_label.setText("Stopping current job...")
            self.collector.wait(10000)
            self.btn_start.setEnabled(True)

    def _on_progress(self, current: int, total: int):
        if self.progress.minimum() == 0 and self.progress.maximum() == 0:
            self.progress.setRange(0, 100)
            self.progress.setFormat("%p%")
        total = max(total, 1)
        percent = int((current / total) * 100)
        self.progress.setValue(percent)
        self.status_label.setText(f"Processing {current}/{total} candidates")

    def _on_record_saved(self, record: dict):
        name = record.get("business_name", "Unknown")
        website = "yes" if int(record.get("has_website", 0) or 0) else "no"
        email = record.get("email", "") or "none"
        self.append_log(f"Saved: {name} | website={website} | email={email}")

    def _on_finished(self, payload: dict):
        self.btn_start.setEnabled(True)
        if payload.get("ok"):
            self.progress.setRange(0, 100)
            self.progress.setValue(100)
            self.progress.setFormat("%p%")
            self.status_label.setText(f"Finished. Saved {payload.get('saved', 0)} records.")
            self.append_log(f"Run completed: {payload.get('saved', 0)} saved from {self.region.text().strip()}.")
            self.refresh_data()
        else:
            reason = payload.get("reason", "Unknown error")
            self.progress.setRange(0, 100)
            self.status_label.setText(f"Stopped: {reason}")
            self.append_log(f"Run stopped: {reason}")
        self.collector = None

    def export_csv(self):
        records = self.db.list_businesses(limit=5000)
        if not records:
            QMessageBox.information(self, "No data", "There are no records to export yet.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export CSV", str(Path.cwd() / "usa_scrapper_v2.csv"), "CSV Files (*.csv)")
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(records[0].keys()))
            writer.writeheader()
            writer.writerows(records)
        self.append_log(f"Exported CSV to {path}")

    def export_json(self):
        records = self.db.list_businesses(limit=5000)
        if not records:
            QMessageBox.information(self, "No data", "There are no records to export yet.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export JSON", str(Path.cwd() / "usa_scrapper_v2.json"), "JSON Files (*.json)")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(records, handle, indent=2, ensure_ascii=False)
        self.append_log(f"Exported JSON to {path}")

    def export_json(self):
        records = self.db.list_businesses(limit=5000)
        if not records:
            QMessageBox.information(self, "No data", "There are no records to export yet.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export JSON", str(Path.cwd() / "usa_scrapper_v2.json"), "JSON Files (*.json)")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(records, handle, indent=2, ensure_ascii=False)
        self.append_log(f"Exported JSON to {path}")
