from __future__ import annotations

import csv
import json
import os

import requests
from PySide6.QtCore import Qt, QPropertyAnimation, QEasingCurve, QTimer
from PySide6.QtGui import QDesktopServices, QFont, QGuiApplication, QIcon
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QMessageBox, QFrame, QTableWidget, QTableWidgetItem, QHeaderView,
    QPlainTextEdit, QTextEdit, QFormLayout, QCheckBox, QSpinBox, QFileDialog, QComboBox,
    QProgressBar, QStackedWidget, QGroupBox, QSplitter, QAbstractItemView, QToolButton,
    QStyle, QListWidget, QListWidgetItem
)

from ..bridge import AtlasBridgeServer
from ..config import CONFIG_PATH, BRIDGE_HOST, BRIDGE_PORT, DEFAULT_REQUIRE_PHONE
from ..scraper import ScrapeWorker
from ..search_engine import generate_queries
from ..utils import clean_text


class MainWindow(QMainWindow):
    def __init__(self, db):
        super().__init__()
        self.db = db
        self.worker = None
        self.bridge_server = AtlasBridgeServer(self)
        self.bridge_server.start()

        self.setWindowTitle("Atlas Engine - Lead Intelligence")
        self.resize(1640, 980)
        app_font = QFont("Segoe UI", 10)
        app_font.setStyleHint(QFont.SansSerif)
        self.setFont(app_font)

        self._apply_stylesheet()
        self._build_ui()
        self.load_config()
        self.refresh_all()

        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self.refresh_all)
        self.refresh_timer.start(2500)

    def closeEvent(self, event):
        try:
            if self.worker and self.worker.isRunning():
                self.worker.stop()
                self.worker.wait(1500)
            self.bridge_server.stop()
        except Exception:
            pass
        super().closeEvent(event)

    def _apply_stylesheet(self):
        # styles are centralized in app/ui/styles.py; this is kept for compatibility
        pass

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(24)

        self.sidebar = QFrame()
        self.sidebar.setObjectName("Sidebar")
        self.sidebar.setFixedWidth(260)
        side = QVBoxLayout(self.sidebar)
        side.setContentsMargins(24, 32, 24, 32)
        side.setSpacing(12)

        brand = QLabel("ATLAS")
        brand.setObjectName("SidebarTitle")
        sub = QLabel("Lead Intelligence")
        sub.setObjectName("SidebarSub")
        side.addWidget(brand)
        side.addWidget(sub)
        side.addSpacing(20)

        self.btn_dash = QPushButton("  Dashboard")
        self.btn_search = QPushButton("  Search Engine")
        self.btn_leads = QPushButton("  Lead Database")
        self.btn_settings = QPushButton("  Settings")

        for b in [self.btn_dash, self.btn_search, self.btn_leads, self.btn_settings]:
            b.setCheckable(True)
            b.setMinimumHeight(44)
            b.setCursor(Qt.PointingHandCursor)
            side.addWidget(b)

        self.btn_dash.clicked.connect(lambda: self.switch_page(0))
        self.btn_search.clicked.connect(lambda: self.switch_page(1))
        self.btn_leads.clicked.connect(lambda: self.switch_page(2))
        self.btn_settings.clicked.connect(lambda: self.switch_page(3))

        side.addStretch(1)

        self.bridge_label = QLabel("STATUS: READY")
        self.bridge_label.setObjectName("SidebarSub")
        self.bridge_label.setWordWrap(True)
        side.addWidget(self.bridge_label)

        root.addWidget(self.sidebar)

        self.stack = QStackedWidget()
        self.page_dashboard = QWidget()
        self.page_search = QWidget()
        self.page_leads = QWidget()
        self.page_settings = QWidget()

        self.stack.addWidget(self.page_dashboard)
        self.stack.addWidget(self.page_search)
        self.stack.addWidget(self.page_leads)
        self.stack.addWidget(self.page_settings)

        self._build_dashboard_page()
        self._build_search_page()
        self._build_leads_page()
        self._build_settings_page()

        wrapper = QWidget()
        wrap_layout = QVBoxLayout(wrapper)
        wrap_layout.setContentsMargins(0, 0, 0, 0)
        wrap_layout.setSpacing(16)
        wrap_layout.addWidget(self.stack, 1)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setPlaceholderText("System logs will appear here...")
        self.log.setMaximumBlockCount(4000)
        self.log.setFixedHeight(140)
        wrap_layout.addWidget(self.log)

        root.addWidget(wrapper, 1)
        self.switch_page(0)

    def _metric_card(self, title):
        frame = QFrame()
        frame.setObjectName("MetricCard")
        v = QVBoxLayout(frame)
        v.setContentsMargins(20, 20, 20, 20)
        t = QLabel(title)
        t.setObjectName("MetricTitle")
        val = QLabel("0")
        val.setObjectName("MetricValue")
        v.addWidget(t)
        v.addWidget(val)
        return frame, val

    def _build_dashboard_page(self):
        layout = QVBoxLayout(self.page_dashboard)
        layout.setSpacing(20)

        top = QHBoxLayout()
        self.card_total, self.metric_total = self._metric_card("Total Leads")
        self.card_hot, self.metric_hot = self._metric_card("Hot Leads")
        self.card_warm, self.metric_warm = self._metric_card("Warm Leads")
        self.card_approved, self.metric_approved = self._metric_card("Approved")
        self.card_no_site, self.metric_no_site = self._metric_card("Missing Website")
        self.card_no_social, self.metric_no_social = self._metric_card("Missing Socials")

        for c in [self.card_total, self.card_hot, self.card_warm, self.card_approved, self.card_no_site, self.card_no_social]:
            top.addWidget(c)
        layout.addLayout(top)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(12)
        layout.addWidget(splitter, 1)

        left = QFrame()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(16)

        self.recent_table = QTableWidget(0, 8)
        self.recent_table.setHorizontalHeaderLabels(["Business", "Category", "Phone", "Website", "Score", "Tier", "Status", "Source"])
        self.recent_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.recent_table.verticalHeader().setVisible(False)
        self.recent_table.setShowGrid(False)
        self.recent_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.recent_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.recent_table.setFocusPolicy(Qt.NoFocus)
        left_layout.addWidget(self.recent_table)

        self.activity_panel = QTextEdit()
        self.activity_panel.setReadOnly(True)
        self.activity_panel.setFixedHeight(120)
        self.activity_panel.setText(
            "Atlas Engine Online\n\n"
            "Use Search Engine to define your target niche, location, and filters.\n"
            "Launch Scraping to collect leads automatically from public sources.\n"
            "Use Lead Database to triage, approve, reject, and export your data."
        )
        left_layout.addWidget(self.activity_panel)

        right = QFrame()
        right.setObjectName("PanelCard")
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(20, 20, 20, 20)
        right_layout.setSpacing(16)

        quick = QGroupBox("Quick Scraping Launch")
        ql = QVBoxLayout(quick)
        ql.setSpacing(12)
        ql.setContentsMargins(16, 24, 16, 16)

        self.quick_search = QLineEdit()
        self.quick_search.setPlaceholderText("E.g. Gym, Salon, Dentist...")
        self.quick_city = QLineEdit()
        self.quick_city.setPlaceholderText("Target City")

        self.quick_start = QPushButton("Start Scraping")
        self.quick_start.setMinimumHeight(40)
        self.quick_start.clicked.connect(self.start_scraping_from_dashboard)
        ql.addWidget(self.quick_search)
        ql.addWidget(self.quick_city)
        ql.addWidget(self.quick_start)

        self.run_progress = QProgressBar()
        self.run_progress.setRange(0, 100)
        self.run_progress.setValue(0)
        self.run_progress.setFixedHeight(24)

        self.live_status = QLabel("Engine Idle")
        self.live_status.setObjectName("MetricTitle")
        self.live_status.setAlignment(Qt.AlignCenter)

        right_layout.addWidget(quick)
        right_layout.addSpacing(20)
        right_layout.addWidget(self.run_progress)
        right_layout.addWidget(self.live_status)
        right_layout.addStretch(1)

        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setSizes([1100, 400])

    def _build_search_page(self):
        layout = QVBoxLayout(self.page_search)
        layout.setSpacing(16)

        card = QFrame()
        card.setObjectName("PanelCard")
        form = QFormLayout(card)
        form.setContentsMargins(24, 24, 24, 24)
        form.setSpacing(16)

        self.param_niche = QLineEdit()
        self.param_niche.setPlaceholderText("e.g. salon, gym, dentist, restaurant")
        self.param_city = QLineEdit()
        self.param_city.setPlaceholderText("e.g. Raipur, Bilaspur, Mumbai")
        self.param_area = QLineEdit()
        self.param_area.setPlaceholderText("Optional local area / locality")
        self.param_keywords = QLineEdit()
        self.param_keywords.setPlaceholderText("Comma-separated: no website, contact, website")

        self.param_min_score = QSpinBox()
        self.param_min_score.setRange(0, 100)
        self.param_min_score.setValue(0)

        self.param_max_results = QSpinBox()
        self.param_max_results.setRange(1, 5000)
        self.param_max_results.setValue(250)

        self.chk_google_search = QCheckBox("Google Search")
        self.chk_google_search.setChecked(True)
        self.chk_justdial = QCheckBox("JustDial")
        self.chk_justdial.setChecked(True)
        self.chk_crawl = QCheckBox("Website Crawl")
        self.chk_crawl.setChecked(True)
        self.chk_require_phone = QCheckBox("Require Phone Number")
        self.chk_require_phone.setChecked(DEFAULT_REQUIRE_PHONE)

        form.addRow("Business Niche", self.param_niche)
        form.addRow("Target City", self.param_city)
        form.addRow("Local Area", self.param_area)
        form.addRow("Target Keywords", self.param_keywords)
        form.addRow("Minimum Score", self.param_min_score)
        form.addRow("Max Results", self.param_max_results)

        src_row = QHBoxLayout()
        src_row.addWidget(self.chk_google_search)
        src_row.addWidget(self.chk_justdial)
        src_row.addWidget(self.chk_crawl)
        src_row.addWidget(self.chk_require_phone)
        src_row.addStretch(1)
        form.addRow("Search Sources", src_row)

        btn_row = QHBoxLayout()
        self.btn_build = QPushButton("Build Queries")
        self.btn_build.clicked.connect(self.build_queries)

        self.btn_start_scraping = QPushButton("Initialize Scraping")
        self.btn_start_scraping.setStyleSheet("background-color: #10b981;")
        self.btn_start_scraping.clicked.connect(self.start_scraping)

        self.btn_save_params = QPushButton("Save Config")
        self.btn_save_params.clicked.connect(self.save_config)

        self.btn_load_params = QPushButton("Load Config")
        self.btn_load_params.clicked.connect(self.load_config)

        self.btn_clear_params = QPushButton("Clear Fields")
        self.btn_clear_params.clicked.connect(self.clear_params)

        for b in [self.btn_build, self.btn_start_scraping, self.btn_save_params, self.btn_load_params, self.btn_clear_params]:
            b.setMinimumHeight(38)
            btn_row.addWidget(b)
        btn_row.addStretch(1)

        self.query_preview = QPlainTextEdit()
        self.query_preview.setReadOnly(True)
        self.query_preview.setPlaceholderText("Engine execution queries will preview here...")

        layout.addWidget(card)
        layout.addLayout(btn_row)
        layout.addWidget(self.query_preview, 1)

    def _build_leads_page(self):
        layout = QVBoxLayout(self.page_leads)
        layout.setSpacing(16)

        top = QHBoxLayout()
        top.setSpacing(12)

        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Search leads by keyword, email, phone...")
        self.search_box.setMinimumWidth(300)
        self.search_box.textChanged.connect(lambda *_: self.refresh_lead_table())

        self.filter_status = QComboBox()
        self.filter_status.addItems(["All", "new", "approved", "rejected"])
        self.filter_status.setMinimumWidth(150)
        self.filter_status.currentTextChanged.connect(lambda *_: self.refresh_lead_table())

        self.btn_refresh = QPushButton("Sync Data")
        self.btn_refresh.clicked.connect(self.refresh_all)

        self.btn_check = QPushButton("Scan Website")
        self.btn_check.clicked.connect(self.check_selected_website)

        self.btn_approve = QPushButton("Approve")
        self.btn_approve.setStyleSheet("background-color: #10b981;")
        self.btn_approve.clicked.connect(lambda: self.set_selected_status("approved"))

        self.btn_reject = QPushButton("Reject")
        self.btn_reject.setStyleSheet("background-color: #f59e0b;")
        self.btn_reject.clicked.connect(lambda: self.set_selected_status("rejected"))

        self.btn_delete = QPushButton("Delete")
        self.btn_delete.setObjectName("DangerBtn")
        self.btn_delete.clicked.connect(self.delete_selected)

        self.btn_prune_no_phone = QPushButton("Delete No Phone")
        self.btn_prune_no_phone.setObjectName("DangerBtn")
        self.btn_prune_no_phone.clicked.connect(self.delete_no_phone)

        for w in [self.search_box, self.filter_status, self.btn_refresh, self.btn_check, self.btn_approve, self.btn_reject, self.btn_delete, self.btn_prune_no_phone]:
            if isinstance(w, QPushButton):
                w.setMinimumHeight(36)
            top.addWidget(w)

        layout.addLayout(top)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(12)
        layout.addWidget(splitter, 1)

        self.lead_table = QTableWidget(0, 11)
        self.lead_table.setHorizontalHeaderLabels([
            "Business", "Category", "Phone", "Email", "Website", "Score", "Tier",
            "Status", "Site Health", "Source", "Actions"
        ])
        self.lead_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.lead_table.verticalHeader().setVisible(False)
        self.lead_table.setShowGrid(False)
        self.lead_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.lead_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.lead_table.setFocusPolicy(Qt.NoFocus)
        self.lead_table.itemSelectionChanged.connect(self.populate_detail_panel)
        splitter.addWidget(self.lead_table)

        right = QFrame()
        right.setObjectName("PanelCard")
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(20, 20, 20, 20)
        right_layout.setSpacing(12)

        self.detail_title = QLabel("Lead Profile")
        self.detail_title.setObjectName("BigTitle")

        self.detail_body = QTextEdit()
        self.detail_body.setReadOnly(True)

        self.detail_notes = QPlainTextEdit()
        self.detail_notes.setPlaceholderText("Append qualitative notes to this lead profile...")
        self.detail_notes.setFixedHeight(100)

        btn_grid = QHBoxLayout()
        self.btn_save_notes = QPushButton("Save Notes")
        self.btn_save_notes.clicked.connect(self.save_selected_notes)
        self.btn_open_source = QPushButton("Launch Source")
        self.btn_open_source.clicked.connect(self.open_selected_source)
        self.btn_copy_json = QPushButton("Copy Object")
        self.btn_copy_json.clicked.connect(self.copy_selected_json)

        btn_grid.addWidget(self.btn_save_notes)
        btn_grid.addWidget(self.btn_open_source)
        btn_grid.addWidget(self.btn_copy_json)

        right_layout.addWidget(self.detail_title)
        right_layout.addWidget(self.detail_body, 1)
        right_layout.addWidget(self.detail_notes)
        right_layout.addLayout(btn_grid)

        splitter.addWidget(right)
        splitter.setSizes([1000, 450])

    def _build_settings_page(self):
        layout = QVBoxLayout(self.page_settings)
        layout.setSpacing(16)

        card = QFrame()
        card.setObjectName("PanelCard")
        form = QFormLayout(card)
        form.setContentsMargins(24, 24, 24, 24)
        form.setSpacing(20)
        form.setLabelAlignment(Qt.AlignLeft)

        self.set_username = QLineEdit()
        self.set_username.setPlaceholderText("Enter administrator username")
        self.set_password = QLineEdit()
        self.set_password.setPlaceholderText("Enter secure password")
        self.set_password.setEchoMode(QLineEdit.Password)

        self.btn_change_auth = QPushButton("Update Credentials")
        self.btn_change_auth.clicked.connect(self.change_auth)

        self.btn_export = QPushButton("Export Database to CSV")
        self.btn_export.setStyleSheet("background-color: #10b981;")
        self.btn_export.clicked.connect(self.export_csv)

        self.btn_reload = QPushButton("Hard Reload Config")
        self.btn_reload.setStyleSheet("background-color: #475569;")
        self.btn_reload.clicked.connect(self.load_config)

        self.signal_list = QListWidget()
        self.signal_list.setMinimumHeight(170)

        self.btn_clear_signals = QPushButton("Clear Page Signals")
        self.btn_clear_signals.setObjectName("DangerBtn")
        self.btn_clear_signals.clicked.connect(self.clear_page_signals)

        form.addRow("Security & Auth", QLabel(""))
        form.addRow("Admin Username", self.set_username)
        form.addRow("Admin Password", self.set_password)
        form.addRow("", self.btn_change_auth)

        form.addRow("Data Management", QLabel(""))
        form.addRow("", self.btn_export)
        form.addRow("", self.btn_reload)

        form.addRow("Extension Page Signals", QLabel(""))
        form.addRow(self.signal_list)
        form.addRow("", self.btn_clear_signals)

        layout.addWidget(card)
        layout.addStretch(1)

    def switch_page(self, index):
        self.stack.setCurrentIndex(index)
        buttons = [self.btn_dash, self.btn_search, self.btn_leads, self.btn_settings]
        for b in buttons:
            b.setChecked(False)
        buttons[index].setChecked(True)
        self._fade_current_page()

    def _fade_current_page(self):
        page = self.stack.currentWidget()
        if not page:
            return
        effect = page.graphicsEffect()
        anim = QPropertyAnimation(page, b"windowOpacity", self)
        try:
            page.setWindowOpacity(0.0)
            anim.setDuration(180)
            anim.setStartValue(0.0)
            anim.setEndValue(1.0)
            anim.setEasingCurve(QEasingCurve.InOutCubic)
            anim.start()
            self._page_anim = anim
        except Exception:
            pass

    def _config_dict(self):
        return {
            "niche": self.param_niche.text().strip(),
            "city": self.param_city.text().strip(),
            "area": self.param_area.text().strip(),
            "keywords": self.param_keywords.text().strip(),
            "min_score": int(self.param_min_score.value()),
            "max_results": int(self.param_max_results.value()),
            "google_search": self.chk_google_search.isChecked(),
            "justdial": self.chk_justdial.isChecked(),
            "website_crawl": self.chk_crawl.isChecked(),
            "require_phone": self.chk_require_phone.isChecked(),
        }

    def load_config(self):
        if not os.path.exists(str(CONFIG_PATH)):
            return
        try:
            with open(str(CONFIG_PATH), "r", encoding="utf-8") as f:
                cfg = json.load(f)

            self.param_niche.setText(cfg.get("niche", ""))
            self.param_city.setText(cfg.get("city", ""))
            self.param_area.setText(cfg.get("area", ""))
            self.param_keywords.setText(cfg.get("keywords", ""))
            self.param_min_score.setValue(int(cfg.get("min_score", 0)))
            self.param_max_results.setValue(int(cfg.get("max_results", 250)))

            self.chk_google_search.setChecked(bool(cfg.get("google_search", True)))
            self.chk_justdial.setChecked(bool(cfg.get("justdial", True)))
            self.chk_crawl.setChecked(bool(cfg.get("website_crawl", True)))
            self.chk_require_phone.setChecked(bool(cfg.get("require_phone", DEFAULT_REQUIRE_PHONE)))

            self.log.appendPlainText("[SYSTEM] Configuration profile loaded.")
        except Exception as e:
            self.log.appendPlainText(f"[ERROR] Config load failed: {e}")

    def save_config(self):
        cfg = self._config_dict()
        with open(str(CONFIG_PATH), "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
        self.log.appendPlainText("[SYSTEM] Configuration saved.")

    def clear_params(self):
        for w in [self.param_niche, self.param_city, self.param_area, self.param_keywords]:
            w.clear()
        self.param_min_score.setValue(0)
        self.param_max_results.setValue(250)
        self.chk_google_search.setChecked(True)
        self.chk_justdial.setChecked(True)
        self.chk_crawl.setChecked(True)
        self.chk_require_phone.setChecked(DEFAULT_REQUIRE_PHONE)
        self.query_preview.clear()

    def build_queries(self):
        queries = generate_queries(
            self.param_niche.text(),
            self.param_city.text(),
            self.param_area.text(),
            self.param_keywords.text(),
            self._config_dict()
        )
        self.query_preview.setPlainText("\n".join(queries))
        self.log.appendPlainText(f"[ENGINE] Built {len(queries)} query vector(s).")
        return queries

    def start_scraping_from_dashboard(self):
        self.param_niche.setText(self.quick_search.text().strip())
        self.param_city.setText(self.quick_city.text().strip())
        self.switch_page(1)
        self.start_scraping()

    def start_scraping(self):
        params = self._config_dict()
        if not params["niche"] or not params["city"]:
            QMessageBox.information(self, "Atlas Engine", "Niche and City are required.")
            return

        if self.worker and self.worker.isRunning():
            QMessageBox.information(self, "Atlas Engine", "Scraping is already running.")
            return

        self.save_config()
        self.worker = ScrapeWorker(self.db, params)
        self.worker.log.connect(self.log.appendPlainText)
        self.worker.progress.connect(self.on_scrape_progress)
        self.worker.lead_saved.connect(self.on_lead_saved)
        self.worker.finished_run.connect(self.on_scrape_finished)

        self.run_progress.setRange(0, 100)
        self.run_progress.setValue(0)
        self.live_status.setText("Engine Initializing...")
        self.worker.start()

    def on_scrape_progress(self, current, total):
        if total > 0:
            self.run_progress.setRange(0, total)
            self.run_progress.setValue(min(current, total))
            self.live_status.setText(f"Extraction Pipeline: {current}/{total}")

    def on_lead_saved(self, lead_dict):
        self.refresh_all()

    def on_scrape_finished(self, result):
        if result.get("ok"):
            self.live_status.setText(f"Completed. Saved {result.get('saved', 0)} lead(s).")
        else:
            self.live_status.setText(f"Stopped: {result.get('reason', 'unknown error')}")
        self.refresh_all()

    def refresh_all(self):
        stats = self.db.fetch_stats()
        self.metric_total.setText(str(stats.get("total", 0) or 0))
        self.metric_hot.setText(str(stats.get("hot", 0) or 0))
        self.metric_warm.setText(str(stats.get("warm", 0) or 0))
        self.metric_approved.setText(str(stats.get("approved", 0) or 0))
        self.metric_no_site.setText(str(stats.get("no_website", 0) or 0))
        self.metric_no_social.setText(str(stats.get("no_social", 0) or 0))
        self.refresh_recent()
        self.refresh_lead_table()
        self.refresh_page_signals()
        self.bridge_label.setText(
            f"STATUS:\n"
            f"Local Bridge: http://{BRIDGE_HOST}:{BRIDGE_PORT}\n"
            f"Ready for browser page signals"
        )

    def refresh_recent(self):
        rows = self.db.list_leads(limit=12)
        self.recent_table.setRowCount(0)
        for r in rows:
            row = self.recent_table.rowCount()
            self.recent_table.insertRow(row)
            vals = [
                r.get("business_name", ""),
                r.get("category", ""),
                r.get("phone", ""),
                r.get("website", ""),
                str(r.get("lead_score", 0)),
                r.get("lead_tier", ""),
                r.get("status", ""),
                r.get("source_name", ""),
            ]
            for col, val in enumerate(vals):
                item = QTableWidgetItem(str(val))
                if col == 0:
                    item.setData(Qt.UserRole, r.get("fingerprint"))
                self.recent_table.setItem(row, col, item)

    def filtered_rows(self):
        rows = self.db.list_leads(limit=int(self.param_max_results.value()))
        q = self.search_box.text().strip().lower()
        status = self.filter_status.currentText()

        if q:
            rows = [
                r for r in rows
                if q in " ".join([
                    str(r.get("business_name", "")),
                    str(r.get("category", "")),
                    str(r.get("phone", "")),
                    str(r.get("email", "")),
                    str(r.get("website", "")),
                    str(r.get("source_name", "")),
                    str(r.get("address", "")),
                    str(r.get("status", "")),
                    str(r.get("lead_tier", "")),
                ]).lower()
            ]
        if status != "All":
            rows = [r for r in rows if str(r.get("status", "")) == status]
        return rows

    def make_action_button(self, icon, tooltip, handler, color_hint=None):
        btn = QToolButton()
        btn.setIcon(icon)
        btn.setToolTip(tooltip)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setAutoRaise(True)
        btn.clicked.connect(handler)
        if color_hint == "danger":
            btn.setStyleSheet("background:#ef4444;")
        elif color_hint == "success":
            btn.setStyleSheet("background:#10b981;")
        return btn

    def refresh_lead_table(self):
        rows = self.filtered_rows()
        self.lead_table.setRowCount(0)

        style = self.style()

        for r in rows:
            row = self.lead_table.rowCount()
            self.lead_table.insertRow(row)

            display_vals = [
                r.get("business_name", ""),
                r.get("category", ""),
                r.get("phone", ""),
                r.get("email", ""),
                r.get("website", ""),
                str(r.get("lead_score", 0)),
                r.get("lead_tier", ""),
                r.get("status", ""),
                r.get("website_health", ""),
                r.get("source_name", ""),
            ]

            for col, val in enumerate(display_vals):
                item = QTableWidgetItem(str(val))
                if col == 0:
                    item.setData(Qt.UserRole, r.get("fingerprint"))
                self.lead_table.setItem(row, col, item)

            action_widget = QWidget()
            hl = QHBoxLayout(action_widget)
            hl.setContentsMargins(4, 2, 4, 2)
            hl.setSpacing(6)

            fp = r.get("fingerprint")
            btn_open = self.make_action_button(style.standardIcon(QStyle.SP_DialogOpenButton), "Open source page", lambda _, f=fp: self.open_source_by_fp(f))
            btn_scan = self.make_action_button(style.standardIcon(QStyle.SP_BrowserReload), "Scan website", lambda _, f=fp: self.check_website_by_fp(f))
            btn_ok = self.make_action_button(style.standardIcon(QStyle.SP_DialogApplyButton), "Approve lead", lambda _, f=fp: self.set_status(f, "approved"), "success")
            btn_no = self.make_action_button(style.standardIcon(QStyle.SP_DialogCancelButton), "Reject lead", lambda _, f=fp: self.set_status(f, "rejected"))
            btn_del = self.make_action_button(style.standardIcon(QStyle.SP_TrashIcon), "Delete lead", lambda _, f=fp: self.delete_single(f), "danger")

            for b in [btn_open, btn_scan, btn_ok, btn_no, btn_del]:
                hl.addWidget(b)

            self.lead_table.setCellWidget(row, 10, action_widget)

    def selected_fingerprint(self):
        row = self.lead_table.currentRow()
        if row < 0:
            return ""
        item = self.lead_table.item(row, 0)
        return item.data(Qt.UserRole) if item else ""

    def selected_lead(self):
        fp = self.selected_fingerprint()
        return self.db.get_lead(fp) if fp else None

    def populate_detail_panel(self):
        lead = self.selected_lead()
        if not lead:
            self.detail_title.setText("Lead Profile")
            self.detail_body.setText("Select a lead from the matrix to view attributes.")
            self.detail_notes.clear()
            return

        self.detail_title.setText(lead.get("business_name", "Lead Profile"))
        detail = {
            "Business": lead.get("business_name", ""),
            "Category": lead.get("category", ""),
            "Phone": lead.get("phone", ""),
            "Email": lead.get("email", ""),
            "Website": lead.get("website", ""),
            "Instagram": lead.get("instagram", ""),
            "Facebook": lead.get("facebook", ""),
            "LinkedIn": lead.get("linkedin", ""),
            "Address": lead.get("address", ""),
            "City": lead.get("city", ""),
            "Source Name": lead.get("source_name", ""),
            "Source Type": lead.get("source_type", ""),
            "Source Query": lead.get("source_query", ""),
            "Score": f"{lead.get('lead_score', 0)} / 100",
            "Tier": lead.get("lead_tier", ""),
            "Website Health": lead.get("website_health", ""),
            "Website Issues": lead.get("website_issues", ""),
            "Status": lead.get("status", ""),
        }
        self.detail_body.setText(json.dumps(detail, indent=2, ensure_ascii=False))
        self.detail_notes.setPlainText(lead.get("notes", ""))

    def set_status(self, fingerprint, status):
        if not fingerprint:
            return
        self.db.update_status(fingerprint, status)
        self.refresh_all()

    def delete_single(self, fingerprint):
        if fingerprint:
            self.db.delete_lead(fingerprint)
            self.refresh_all()

    def delete_selected(self):
        fp = self.selected_fingerprint()
        if not fp:
            QMessageBox.information(self, "Atlas Engine", "Select a lead first.")
            return
        self.db.delete_lead(fp)
        self.refresh_all()

    def delete_no_phone(self):
        self.db.delete_no_phone_leads()
        self.refresh_all()
        self.log.appendPlainText("[CLEANUP] Removed all leads without phone numbers.")

    def set_selected_status(self, status):
        fp = self.selected_fingerprint()
        if not fp:
            QMessageBox.information(self, "Atlas Engine", "Select a target profile first.")
            return
        self.set_status(fp, status)

    def save_selected_notes(self):
        fp = self.selected_fingerprint()
        if not fp:
            return
        self.db.update_notes(fp, self.detail_notes.toPlainText())
        self.refresh_all()

    def open_selected_source(self):
        self.open_source_by_fp(self.selected_fingerprint())

    def open_source_by_fp(self, fingerprint):
        lead = self.db.get_lead(fingerprint)
        if not lead:
            return
        url = lead.get("source_url", "")
        if url:
            QDesktopServices.openUrl(url)

    def copy_selected_json(self):
        lead = self.selected_lead()
        if not lead:
            return
        QGuiApplication.clipboard().setText(json.dumps(lead, indent=2, ensure_ascii=False))
        self.log.appendPlainText("[SYSTEM] Lead JSON copied.")

    def check_selected_website(self):
        fp = self.selected_fingerprint()
        if not fp:
            QMessageBox.information(self, "Atlas Engine", "Select a target profile first.")
            return
        self.check_website_by_fp(fp)

    def check_website_by_fp(self, fingerprint):
        lead = self.db.get_lead(fingerprint)
        if not lead:
            return
        from ..website_check import check_website_health
        health, issues = check_website_health(lead.get("website", ""))
        self.db.update_website_check(fingerprint, health, issues)
        self.log.appendPlainText(f"[SCAN] {lead.get('business_name','')} -> {health}")
        self.refresh_all()

    def export_csv(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export Database", "atlas_database.csv", "CSV Files (*.csv)")
        if not path:
            return

        rows = self.db.list_leads(limit=5000)
        if not path.lower().endswith(".csv"):
            path += ".csv"

        fields = [
            "business_name", "category", "phone", "email", "website", "instagram",
            "facebook", "linkedin", "address", "city", "source_name", "source_type",
            "source_query", "source_url", "lead_score", "lead_tier", "website_health",
            "website_issues", "confidence", "notes", "status", "created_at", "updated_at"
        ]
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            for r in rows:
                writer.writerow({k: r.get(k, "") for k in fields})

        self.log.appendPlainText(f"[EXPORT] Wrote {len(rows)} lead(s) to CSV.")

    def change_auth(self):
        u = self.set_username.text().strip()
        p = self.set_password.text().strip()
        if not u or not p:
            QMessageBox.warning(self, "Atlas Engine", "Administrator credentials missing.")
            return
        self.db.set_credentials(u, p)
        self.set_username.clear()
        self.set_password.clear()
        QMessageBox.information(self, "Atlas Engine", "Admin credentials updated.")

    def refresh_page_signals(self):
        self.signal_list.clear()
        rows = self.db.list_page_signals(limit=15)
        for r in rows:
            txt = f"{'SCRAPABLE' if r.get('scrapable') else 'CHECK'} | {r.get('page_title','')} | {r.get('page_url','')}"
            item = QListWidgetItem(txt)
            self.signal_list.addItem(item)

    def clear_page_signals(self):
        self.db.clear_page_signals()
        self.refresh_page_signals()

    def ingest_external_lead(self, payload: dict):
        # still supported for browser/manual capture
        from ..models import Lead
        from ..scoring import score_lead
        from ..utils import fingerprint_for

        lead = Lead(
            business_name=clean_text(payload.get("business_name", "")),
            category=clean_text(payload.get("category", "")),
            phone=clean_text(payload.get("phone", "")),
            email=clean_text(payload.get("email", "")),
            website=clean_text(payload.get("website", "")),
            instagram=clean_text(payload.get("instagram", "")),
            facebook=clean_text(payload.get("facebook", "")),
            linkedin=clean_text(payload.get("linkedin", "")),
            address=clean_text(payload.get("address", "")),
            city=clean_text(payload.get("city", "")),
            source_name=clean_text(payload.get("source_name", "Browser Extension")),
            source_type="browser",
            source_query="",
            source_url=clean_text(payload.get("source_url", "")),
            notes=clean_text(payload.get("notes", "")),
            raw_json=json.dumps(payload, ensure_ascii=False),
        )

        lead.website_health = payload.get("website_health", "")
        lead.website_issues = payload.get("website_issues", "")
        lead.lead_score, lead.lead_tier = score_lead(
            lead,
            [k.strip() for k in self.param_keywords.text().split(",") if k.strip()]
        )
        lead.fingerprint = fingerprint_for(lead)
        self.db.upsert_lead(lead)
        self.refresh_all()
        return {"saved": True, "fingerprint": lead.fingerprint, "score": lead.lead_score, "tier": lead.lead_tier}

    def ingest_page_signal(self, payload: dict):
        self.db.save_page_signal(
            page_url=payload.get("page_url", ""),
            page_title=payload.get("page_title", ""),
            scrapable=bool(payload.get("scrapable", False)),
            signals_json=json.dumps(payload, ensure_ascii=False),
            source_name=payload.get("source_name", "Atlas Extension")
        )
        self.refresh_page_signals()
        return {"saved": True}