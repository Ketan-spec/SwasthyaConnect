"""
SwasthyaConnect — ASHA Worker Dashboard
========================================
Door-to-door community health worker interface for rural Maharashtra.
Features:
  - Patient list (by state)
  - Health survey form with clinical risk flagging
  - Survey history with risk badges
  - PHC messages inbox
  - View patient dashboard (shared with PatientDashboard)
"""

import json
from datetime import datetime, date
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame,
    QStackedWidget, QScrollArea, QTableWidget, QTableWidgetItem,
    QHeaderView, QComboBox, QLineEdit, QTextEdit, QSpinBox,
    QDoubleSpinBox, QCheckBox, QMessageBox, QDialog, QFormLayout,
    QGridLayout, QGroupBox
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QColor

from src.ui.styles import get_sidebar_style, CONTENT_STYLE
from src.database import (
    get_patients_for_asha, save_asha_health_survey, get_asha_surveys,
    get_asha_survey_stats, get_phc_messages, get_unread_phc_message_count,
    mark_phc_message_read
)
from src.services.risk_engine import analyze_vitals, get_risk_color, get_risk_emoji
from src.ui.components.blockchain_viewer import BlockchainViewerWidget


# ═══════════════════════════════════════════════════════════════════════════════
# ASHA Dashboard Main Window
# ═══════════════════════════════════════════════════════════════════════════════

class AshaWorkerDashboard(QWidget):
    def __init__(self, user_data, logout_callback):
        super().__init__()
        self.user_data = user_data
        self.logout_callback = logout_callback
        from src.ui.vm_launcher import ACTIVE_VM_PROFILE
        self.setWindowTitle(f"ASHA Worker Dashboard [UTM VM: {ACTIVE_VM_PROFILE['name']}]")
        self.resize(1250, 800)
        self.setMinimumSize(850, 600)

        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # ── Sidebar ──
        self.sidebar = QWidget()
        self.sidebar.setObjectName("Sidebar")
        self.sidebar.setFixedWidth(260)
        self.sidebar.setStyleSheet(get_sidebar_style("asha"))

        sidebar_layout = QVBoxLayout(self.sidebar)
        sidebar_layout.setContentsMargins(0, 0, 0, 0)
        sidebar_layout.setSpacing(0)

        title_label = QLabel("ASHA\nWorker")
        title_label.setObjectName("SidebarTitle")
        sidebar_layout.addWidget(title_label)

        # VM pill
        vm_pill = QLabel(f"⚡ {ACTIVE_VM_PROFILE['badge']}\n{ACTIVE_VM_PROFILE['cpu_cores']} vCPU • {ACTIVE_VM_PROFILE['ram_mb']}MB RAM")
        vm_pill.setStyleSheet("color: #cbd5e1; font-size: 10px; font-weight: bold; background: rgba(71, 85, 105, 0.25); border: 1px solid rgba(148, 163, 184, 0.3); border-radius: 6px; padding: 4px 8px; margin: 4px 10px 8px 10px;")
        sidebar_layout.addWidget(vm_pill)

        # Worker info badge
        worker_name = self.user_data.get('full_name', 'ASHA Worker')
        worker_state = self.user_data.get('state', 'Maharashtra')
        info_badge = QLabel(f"👩‍⚕️ {worker_name}\n📍 {worker_state}")
        info_badge.setStyleSheet("color: #e2e8f0; font-size: 11px; background: rgba(16, 185, 129, 0.15); border: 1px solid rgba(16, 185, 129, 0.3); border-radius: 8px; padding: 8px 10px; margin: 4px 10px 8px 10px;")
        info_badge.setWordWrap(True)
        sidebar_layout.addWidget(info_badge)

        # Menu Items
        self.menu_btns = {}
        unread = get_unread_phc_message_count(self.user_data['id'])
        msg_label = f"💬 PHC Messages ({unread})" if unread > 0 else "💬 PHC Messages"

        menu_items = [
            "🏠 My Patients",
            "📋 New Health Survey",
            "📊 Survey History",
            msg_label,
            "⛓️ Blockchain Audit"
        ]
        self._msg_menu_label = msg_label  # track current label for refreshing

        for item in menu_items:
            btn = QPushButton(item)
            btn.setCheckable(True)
            btn.clicked.connect(lambda checked, i=item: self.switch_page(i))
            self.menu_btns[item] = btn
            sidebar_layout.addWidget(btn)

        self.menu_btns[menu_items[0]].setChecked(True)

        sidebar_layout.addStretch()

        logout_btn = QPushButton("🚪 Logout")
        logout_btn.clicked.connect(self.logout_callback)
        sidebar_layout.addWidget(logout_btn)

        # ── Content Area ──
        self.content_area = QWidget()
        self.content_area.setObjectName("ContentArea")
        self.content_area.setStyleSheet(CONTENT_STYLE)

        content_layout = QVBoxLayout(self.content_area)
        content_layout.setContentsMargins(0, 0, 0, 0)

        self.stack = QStackedWidget()
        content_layout.addWidget(self.stack)

        # Pages
        self.patients_page = AshaPatientListPage(self.user_data, self)
        self.stack.addWidget(self.patients_page)

        self.survey_page = AshaHealthSurveyPage(self.user_data, self)
        self.stack.addWidget(self.survey_page)

        self.history_page = AshaSurveyHistoryPage(self.user_data)
        self.stack.addWidget(self.history_page)

        self.messages_page = AshaMessagesPage(self.user_data)
        self.stack.addWidget(self.messages_page)

        self.blockchain_page = BlockchainViewerWidget(patient_id=None)
        self.stack.addWidget(self.blockchain_page)

        main_layout.addWidget(self.sidebar)
        main_layout.addWidget(self.content_area)

    def switch_page(self, page_name):
        for name, btn in self.menu_btns.items():
            if name != page_name:
                btn.setChecked(False)
        self.menu_btns[page_name].setChecked(True)

        if "My Patients" in page_name:
            self.patients_page.load_data()
            self.stack.setCurrentIndex(0)
        elif "New Health Survey" in page_name:
            self.survey_page.refresh_patient_list()
            self.stack.setCurrentIndex(1)
        elif "Survey History" in page_name:
            self.history_page.load_data()
            self.stack.setCurrentIndex(2)
        elif "PHC Messages" in page_name:
            self.messages_page.load_data()
            self.stack.setCurrentIndex(3)
        elif "Blockchain" in page_name:
            self.blockchain_page.load_data()
            self.stack.setCurrentIndex(4)

    def refresh_message_badge(self):
        """Refresh the PHC Messages badge count in sidebar."""
        unread = get_unread_phc_message_count(self.user_data['id'])
        new_label = f"💬 PHC Messages ({unread})" if unread > 0 else "💬 PHC Messages"
        if self._msg_menu_label in self.menu_btns:
            old_btn = self.menu_btns.pop(self._msg_menu_label)
            old_btn.setText(new_label)
            self.menu_btns[new_label] = old_btn
            self._msg_menu_label = new_label


# ═══════════════════════════════════════════════════════════════════════════════
# Page 1: Patient List
# ═══════════════════════════════════════════════════════════════════════════════

class AshaPatientListPage(QWidget):
    def __init__(self, user_data, parent_dashboard):
        super().__init__()
        self.user_data = user_data
        self.parent_dashboard = parent_dashboard
        self.patients = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(15)

        # Header
        header = QHBoxLayout()
        title = QLabel("🏠 Registered Patients in Your Area")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #0f172a;")
        header.addWidget(title)
        header.addStretch()

        self.count_label = QLabel("")
        self.count_label.setStyleSheet("color: #64748b; font-size: 14px; font-weight: 600;")
        header.addWidget(self.count_label)
        layout.addLayout(header)

        subtitle = QLabel("These are patients registered in SwasthyaConnect from your state. Click on a patient to view their health dashboard.")
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet("color: #64748b; font-size: 13px; margin-bottom: 10px;")
        layout.addWidget(subtitle)

        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["Patient Name", "Phone", "State", "Last Survey", "Risk Status"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.setStyleSheet("""
            QTableWidget { background: white; border: 1px solid #e2e8f0; border-radius: 8px; font-size: 13px; }
            QTableWidget::item { padding: 8px; }
            QHeaderView::section { background: #f8fafc; font-weight: bold; padding: 8px; border: none; border-bottom: 2px solid #e2e8f0; }
        """)
        self.table.doubleClicked.connect(self.open_patient_dashboard)
        layout.addWidget(self.table)

        # Action buttons
        btn_row = QHBoxLayout()
        view_btn = QPushButton("👁️ View Patient Dashboard")
        view_btn.setStyleSheet("background: #0ea5e9; color: white; font-weight: bold; padding: 10px 20px; border-radius: 8px; font-size: 14px;")
        view_btn.clicked.connect(self.open_patient_dashboard)
        btn_row.addWidget(view_btn)

        survey_btn = QPushButton("📋 Start New Survey for Patient")
        survey_btn.setStyleSheet("background: #10b981; color: white; font-weight: bold; padding: 10px 20px; border-radius: 8px; font-size: 14px;")
        survey_btn.clicked.connect(self.start_survey_for_selected)
        btn_row.addWidget(survey_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        self.load_data()

    def load_data(self):
        state = self.user_data.get('state', None)
        self.patients = get_patients_for_asha(state)
        self.count_label.setText(f"{len(self.patients)} patients found")

        # Get latest survey info for each patient
        all_surveys = get_asha_surveys(asha_worker_id=self.user_data['id'])
        latest_survey = {}
        for s in all_surveys:
            pid = s['patient_id']
            if pid not in latest_survey:
                latest_survey[pid] = s

        self.table.setRowCount(len(self.patients))
        for r, p in enumerate(self.patients):
            self.table.setItem(r, 0, QTableWidgetItem(p.get('full_name', '')))
            self.table.setItem(r, 1, QTableWidgetItem(p.get('phone', '') or p.get('email', '') or ''))
            self.table.setItem(r, 2, QTableWidgetItem(p.get('state', '')))

            survey = latest_survey.get(p['id'])
            if survey:
                self.table.setItem(r, 3, QTableWidgetItem(survey.get('survey_date', '')))
                risk = survey.get('risk_level', 'Normal')
                risk_item = QTableWidgetItem(f"{get_risk_emoji(risk)} {risk}")
                risk_item.setForeground(QColor(get_risk_color(risk)))
                risk_item.setFont(QFont("Inter", 11, QFont.Weight.Bold))
                self.table.setItem(r, 4, risk_item)
            else:
                self.table.setItem(r, 3, QTableWidgetItem("No surveys yet"))
                self.table.setItem(r, 4, QTableWidgetItem("➖ Not assessed"))

    def open_patient_dashboard(self):
        row = self.table.currentRow()
        if row < 0 or row >= len(self.patients):
            QMessageBox.warning(self, "Selection", "Please select a patient from the list.")
            return
        patient = self.patients[row]
        # Open shared patient dashboard in a dialog
        from src.ui.dashboards.patient_dashboard import PatientDashboard
        # Build full user_data dict for PatientDashboard
        patient_data = {
            'id': patient['id'],
            'full_name': patient.get('full_name', ''),
            'phone': patient.get('phone', ''),
            'email': patient.get('email', ''),
            'state': patient.get('state', ''),
            'role': 'patient',
        }
        self._patient_window = PatientDashboard(patient_data, lambda: self._patient_window.close(), viewer_role='asha_worker')
        self._patient_window.setWindowTitle(f"👩‍⚕️ ASHA View — {patient['full_name']}'s Health Dashboard")
        self._patient_window.show()

    def start_survey_for_selected(self):
        row = self.table.currentRow()
        if row < 0 or row >= len(self.patients):
            QMessageBox.warning(self, "Selection", "Please select a patient first.")
            return
        patient = self.patients[row]
        # Switch to survey page and pre-select this patient
        self.parent_dashboard.switch_page("📋 New Health Survey")
        self.parent_dashboard.survey_page.preselect_patient(patient['id'])


# ═══════════════════════════════════════════════════════════════════════════════
# Page 2: Health Survey Form
# ═══════════════════════════════════════════════════════════════════════════════

class AshaHealthSurveyPage(QWidget):
    def __init__(self, user_data, parent_dashboard):
        super().__init__()
        self.user_data = user_data
        self.parent_dashboard = parent_dashboard

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        scroll_content = QWidget()
        main_layout = QVBoxLayout(scroll_content)
        main_layout.setContentsMargins(30, 30, 30, 30)
        main_layout.setSpacing(15)

        # Header
        title = QLabel("📋 Door-to-Door Health Survey Form")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #0f172a;")
        main_layout.addWidget(title)

        subtitle = QLabel("Fill in the patient's vitals collected during your visit. The system will automatically flag abnormal values and notify the PHC if critical.")
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet("color: #64748b; font-size: 13px; margin-bottom: 10px;")
        main_layout.addWidget(subtitle)

        # Patient Selection
        patient_group = QGroupBox("👤 Select Patient")
        patient_group.setStyleSheet("QGroupBox { font-weight: bold; font-size: 14px; border: 1px solid #e2e8f0; border-radius: 8px; padding: 15px; margin-top: 10px; } QGroupBox::title { padding: 0 8px; }")
        pg_layout = QHBoxLayout(patient_group)

        self.patient_combo = QComboBox()
        self.patient_combo.setMinimumWidth(350)
        self.patient_combo.setStyleSheet("padding: 8px; font-size: 13px; border: 1px solid #cbd5e1; border-radius: 6px;")
        pg_layout.addWidget(QLabel("Patient:"))
        pg_layout.addWidget(self.patient_combo)
        pg_layout.addStretch()
        main_layout.addWidget(patient_group)

        # Vitals Form
        vitals_group = QGroupBox("🩺 Vital Signs")
        vitals_group.setStyleSheet("QGroupBox { font-weight: bold; font-size: 14px; border: 1px solid #e2e8f0; border-radius: 8px; padding: 15px; margin-top: 10px; } QGroupBox::title { padding: 0 8px; }")
        vg_layout = QGridLayout(vitals_group)
        vg_layout.setSpacing(12)

        # Temperature
        vg_layout.addWidget(QLabel("🌡️ Temperature (°C):"), 0, 0)
        self.temp_input = QDoubleSpinBox()
        self.temp_input.setRange(30.0, 45.0)
        self.temp_input.setValue(36.6)
        self.temp_input.setSingleStep(0.1)
        self.temp_input.setDecimals(1)
        self._style_spin(self.temp_input)
        vg_layout.addWidget(self.temp_input, 0, 1)

        # Blood Pressure
        vg_layout.addWidget(QLabel("🫀 BP Systolic (mmHg):"), 1, 0)
        self.bp_sys_input = QSpinBox()
        self.bp_sys_input.setRange(50, 250)
        self.bp_sys_input.setValue(120)
        self._style_spin(self.bp_sys_input)
        vg_layout.addWidget(self.bp_sys_input, 1, 1)

        vg_layout.addWidget(QLabel("🫀 BP Diastolic (mmHg):"), 1, 2)
        self.bp_dia_input = QSpinBox()
        self.bp_dia_input.setRange(30, 160)
        self.bp_dia_input.setValue(80)
        self._style_spin(self.bp_dia_input)
        vg_layout.addWidget(self.bp_dia_input, 1, 3)

        # Heart Rate
        vg_layout.addWidget(QLabel("💓 Heart Rate (bpm):"), 2, 0)
        self.hr_input = QSpinBox()
        self.hr_input.setRange(20, 220)
        self.hr_input.setValue(72)
        self._style_spin(self.hr_input)
        vg_layout.addWidget(self.hr_input, 2, 1)

        # SpO2
        vg_layout.addWidget(QLabel("🫁 SpO2 (%):"), 2, 2)
        self.spo2_input = QSpinBox()
        self.spo2_input.setRange(50, 100)
        self.spo2_input.setValue(98)
        self._style_spin(self.spo2_input)
        vg_layout.addWidget(self.spo2_input, 2, 3)

        # Weight
        vg_layout.addWidget(QLabel("⚖️ Weight (kg):"), 3, 0)
        self.weight_input = QDoubleSpinBox()
        self.weight_input.setRange(1.0, 200.0)
        self.weight_input.setValue(55.0)
        self.weight_input.setSingleStep(0.5)
        self._style_spin(self.weight_input)
        vg_layout.addWidget(self.weight_input, 3, 1)

        # Hemoglobin
        vg_layout.addWidget(QLabel("🩸 Hemoglobin (g/dL):"), 3, 2)
        self.hb_input = QDoubleSpinBox()
        self.hb_input.setRange(3.0, 20.0)
        self.hb_input.setValue(12.5)
        self.hb_input.setSingleStep(0.1)
        self.hb_input.setDecimals(1)
        self._style_spin(self.hb_input)
        vg_layout.addWidget(self.hb_input, 3, 3)

        # Blood Sugar
        vg_layout.addWidget(QLabel("🍬 Blood Sugar (mg/dL):"), 4, 0)
        self.sugar_input = QSpinBox()
        self.sugar_input.setRange(20, 600)
        self.sugar_input.setValue(100)
        self._style_spin(self.sugar_input)
        vg_layout.addWidget(self.sugar_input, 4, 1)

        main_layout.addWidget(vitals_group)

        # Pregnancy Section
        preg_group = QGroupBox("🤰 Pregnancy Information")
        preg_group.setStyleSheet("QGroupBox { font-weight: bold; font-size: 14px; border: 1px solid #e2e8f0; border-radius: 8px; padding: 15px; margin-top: 10px; } QGroupBox::title { padding: 0 8px; }")
        preg_layout = QHBoxLayout(preg_group)

        self.pregnant_check = QCheckBox("Patient is Pregnant")
        self.pregnant_check.setStyleSheet("font-size: 14px; font-weight: bold; color: #7c3aed;")
        self.pregnant_check.stateChanged.connect(self._toggle_pregnancy)
        preg_layout.addWidget(self.pregnant_check)

        preg_layout.addWidget(QLabel("Weeks of Pregnancy:"))
        self.preg_weeks_input = QSpinBox()
        self.preg_weeks_input.setRange(1, 42)
        self.preg_weeks_input.setValue(20)
        self.preg_weeks_input.setEnabled(False)
        self._style_spin(self.preg_weeks_input)
        preg_layout.addWidget(self.preg_weeks_input)
        preg_layout.addStretch()
        main_layout.addWidget(preg_group)

        # Notes
        notes_group = QGroupBox("📝 Additional Notes")
        notes_group.setStyleSheet("QGroupBox { font-weight: bold; font-size: 14px; border: 1px solid #e2e8f0; border-radius: 8px; padding: 15px; margin-top: 10px; } QGroupBox::title { padding: 0 8px; }")
        ng_layout = QVBoxLayout(notes_group)
        self.notes_input = QTextEdit()
        self.notes_input.setPlaceholderText("Any observations, symptoms reported by patient, or environmental notes...")
        self.notes_input.setMaximumHeight(100)
        self.notes_input.setStyleSheet("border: 1px solid #cbd5e1; border-radius: 6px; padding: 8px; font-size: 13px;")
        ng_layout.addWidget(self.notes_input)
        main_layout.addWidget(notes_group)

        # Save Button
        save_btn = QPushButton("💾 Save Survey & Analyze Risk")
        save_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #059669, stop:1 #10b981);
                color: white; font-size: 16px; font-weight: bold; padding: 14px 30px;
                border-radius: 10px; border: none;
            }
            QPushButton:hover { background: #047857; }
        """)
        save_btn.clicked.connect(self.save_survey)
        main_layout.addWidget(save_btn)

        main_layout.addStretch()

        scroll.setWidget(scroll_content)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

        self.refresh_patient_list()

    def _style_spin(self, spin):
        spin.setStyleSheet("padding: 6px; font-size: 13px; border: 1px solid #cbd5e1; border-radius: 6px; min-width: 100px;")

    def _toggle_pregnancy(self, state):
        self.preg_weeks_input.setEnabled(state == Qt.CheckState.Checked.value)

    def refresh_patient_list(self):
        self.patient_combo.clear()
        state = self.user_data.get('state', None)
        patients = get_patients_for_asha(state)
        self._patients = patients
        for p in patients:
            self.patient_combo.addItem(f"{p['full_name']} ({p.get('phone', '') or p.get('email', '')})", p['id'])

    def preselect_patient(self, patient_id):
        for i in range(self.patient_combo.count()):
            if self.patient_combo.itemData(i) == patient_id:
                self.patient_combo.setCurrentIndex(i)
                break

    def save_survey(self):
        if self.patient_combo.count() == 0:
            QMessageBox.warning(self, "No Patient", "No patients available. Register patients first.")
            return

        patient_id = self.patient_combo.currentData()
        patient_name = self.patient_combo.currentText()

        # Gather vitals
        vitals_data = {
            'temperature': self.temp_input.value(),
            'bp_sys': self.bp_sys_input.value(),
            'bp_dia': self.bp_dia_input.value(),
            'heart_rate': self.hr_input.value(),
            'spo2': self.spo2_input.value(),
            'hemoglobin': self.hb_input.value(),
            'blood_sugar': self.sugar_input.value(),
            'is_pregnant': self.pregnant_check.isChecked(),
            'pregnancy_weeks': self.preg_weeks_input.value() if self.pregnant_check.isChecked() else None,
        }

        # Run risk analysis
        risk_level, risk_flags = analyze_vitals(vitals_data)
        phc_notified = risk_level == 'Critical'

        # Save to database
        ok, result = save_asha_health_survey(
            asha_worker_id=self.user_data['id'],
            patient_id=patient_id,
            survey_date=date.today().isoformat(),
            temperature=vitals_data['temperature'],
            bp_sys=vitals_data['bp_sys'],
            bp_dia=vitals_data['bp_dia'],
            heart_rate=vitals_data['heart_rate'],
            spo2=vitals_data['spo2'],
            weight_kg=self.weight_input.value(),
            hemoglobin=vitals_data['hemoglobin'],
            blood_sugar=vitals_data['blood_sugar'],
            is_pregnant=vitals_data['is_pregnant'],
            pregnancy_weeks=vitals_data['pregnancy_weeks'],
            notes=self.notes_input.toPlainText(),
            risk_flags=risk_flags,
            risk_level=risk_level,
            phc_notified=phc_notified,
        )

        if not ok:
            QMessageBox.critical(self, "Error", f"Failed to save survey: {result}")
            return

        # Show risk analysis result
        if risk_level == 'Critical':
            flags_text = "\n".join([f"🚨 {f['explanation']}" for f in risk_flags])
            QMessageBox.critical(self, "🚨 CRITICAL RISK DETECTED — PHC NOTIFIED",
                f"Patient: {patient_name}\n\n"
                f"The following critical abnormalities were detected:\n\n"
                f"{flags_text}\n\n"
                f"⚡ The Primary Health Centre (PHC) has been automatically notified.\n"
                f"Please advise the patient to visit the nearest health facility immediately.")
        elif risk_level == 'Warning':
            flags_text = "\n".join([f"⚠️ {f['explanation']}" for f in risk_flags])
            QMessageBox.warning(self, "⚠️ WARNING — Abnormal Values Detected",
                f"Patient: {patient_name}\n\n"
                f"The following parameters are outside normal range:\n\n"
                f"{flags_text}\n\n"
                f"Please monitor the patient closely and consider follow-up.")
        else:
            QMessageBox.information(self, "✅ Survey Saved Successfully",
                f"Patient: {patient_name}\n\n"
                f"All vitals are within normal range.\n"
                f"Survey ID: #{result}")

        # Reset form
        self.notes_input.clear()
        self.pregnant_check.setChecked(False)


# ═══════════════════════════════════════════════════════════════════════════════
# Page 3: Survey History
# ═══════════════════════════════════════════════════════════════════════════════

class AshaSurveyHistoryPage(QWidget):
    def __init__(self, user_data):
        super().__init__()
        self.user_data = user_data

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(15)

        title = QLabel("📊 Survey History — All Door-to-Door Visits")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #0f172a;")
        layout.addWidget(title)

        # Stats row
        self.stats_row = QHBoxLayout()
        layout.addLayout(self.stats_row)

        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(9)
        self.table.setHorizontalHeaderLabels([
            "Date", "Patient", "Temp (°C)", "BP (sys/dia)", "HR (bpm)",
            "SpO2 (%)", "Hb (g/dL)", "Sugar (mg/dL)", "Risk Level"
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.setStyleSheet("""
            QTableWidget { background: white; border: 1px solid #e2e8f0; border-radius: 8px; font-size: 13px; }
            QTableWidget::item { padding: 6px; }
            QHeaderView::section { background: #f8fafc; font-weight: bold; padding: 6px; border: none; border-bottom: 2px solid #e2e8f0; }
        """)
        self.table.doubleClicked.connect(self.show_survey_detail)
        layout.addWidget(self.table)

        self.load_data()

    def load_data(self):
        # Clear stats
        while self.stats_row.count():
            item = self.stats_row.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)

        stats = get_asha_survey_stats(self.user_data['id'])
        stat_cards = [
            ("📋 Total Surveys", str(stats['total_surveys']), "#3b82f6"),
            ("🚨 Critical Flags", str(stats['critical_flags']), "#dc2626"),
            ("👥 Patients Covered", str(stats['patients_covered']), "#059669"),
            ("💬 Unread Messages", str(stats['unread_messages']), "#7c3aed"),
        ]
        for label, value, color in stat_cards:
            card = QFrame()
            card.setStyleSheet(f"background: white; border: 1px solid #e2e8f0; border-radius: 10px; border-left: 4px solid {color}; padding: 12px;")
            card.setFixedHeight(80)
            cl = QVBoxLayout(card)
            cl.addWidget(QLabel(f"<b style='font-size:22px; color:{color};'>{value}</b>"))
            cl.addWidget(QLabel(f"<span style='color:#64748b; font-size:12px;'>{label}</span>"))
            self.stats_row.addWidget(card)

        # Load surveys
        surveys = get_asha_surveys(asha_worker_id=self.user_data['id'])
        self.surveys = surveys
        self.table.setRowCount(len(surveys))
        for r, s in enumerate(surveys):
            self.table.setItem(r, 0, QTableWidgetItem(s.get('survey_date', '')))
            self.table.setItem(r, 1, QTableWidgetItem(s.get('patient_name', '')))
            self.table.setItem(r, 2, QTableWidgetItem(str(s.get('temperature', '') or '')))
            bp = f"{s.get('blood_pressure_sys', '')} / {s.get('blood_pressure_dia', '')}"
            self.table.setItem(r, 3, QTableWidgetItem(bp))
            self.table.setItem(r, 4, QTableWidgetItem(str(s.get('heart_rate', '') or '')))
            self.table.setItem(r, 5, QTableWidgetItem(str(s.get('spo2', '') or '')))
            self.table.setItem(r, 6, QTableWidgetItem(str(s.get('hemoglobin', '') or '')))
            self.table.setItem(r, 7, QTableWidgetItem(str(s.get('blood_sugar', '') or '')))

            risk = s.get('risk_level', 'Normal')
            risk_item = QTableWidgetItem(f"{get_risk_emoji(risk)} {risk}")
            risk_item.setForeground(QColor(get_risk_color(risk)))
            risk_item.setFont(QFont("Inter", 11, QFont.Weight.Bold))
            self.table.setItem(r, 8, risk_item)

    def show_survey_detail(self):
        row = self.table.currentRow()
        if row < 0 or row >= len(self.surveys):
            return
        s = self.surveys[row]
        flags = []
        try:
            flags = json.loads(s.get('risk_flags', '[]'))
        except Exception:
            pass

        flags_text = ""
        if flags:
            flags_text = "\n\n🚩 Risk Flags:\n" + "\n".join([f"  • {f['explanation']}" for f in flags])

        preg_info = ""
        if s.get('is_pregnant'):
            preg_info = f"\n🤰 Pregnant: {s.get('pregnancy_weeks', '?')} weeks"

        QMessageBox.information(self, f"Survey Detail — {s.get('patient_name', '')}",
            f"📅 Date: {s.get('survey_date', '')}\n"
            f"👤 Patient: {s.get('patient_name', '')}\n"
            f"👩‍⚕️ ASHA: {s.get('asha_name', '')}\n\n"
            f"🌡️ Temp: {s.get('temperature', 'N/A')} °C\n"
            f"🫀 BP: {s.get('blood_pressure_sys', '')} / {s.get('blood_pressure_dia', '')} mmHg\n"
            f"💓 HR: {s.get('heart_rate', 'N/A')} bpm\n"
            f"🫁 SpO2: {s.get('spo2', 'N/A')} %\n"
            f"⚖️ Weight: {s.get('weight_kg', 'N/A')} kg\n"
            f"🩸 Hb: {s.get('hemoglobin', 'N/A')} g/dL\n"
            f"🍬 Sugar: {s.get('blood_sugar', 'N/A')} mg/dL\n"
            f"{preg_info}"
            f"\n📝 Notes: {s.get('notes', '') or 'None'}"
            f"\n\n🏥 Risk Level: {get_risk_emoji(s.get('risk_level', 'Normal'))} {s.get('risk_level', 'Normal')}"
            f"{'  |  📡 PHC Notified' if s.get('phc_notified') else ''}"
            f"{flags_text}"
        )


# ═══════════════════════════════════════════════════════════════════════════════
# Page 4: PHC Messages Inbox
# ═══════════════════════════════════════════════════════════════════════════════

class AshaMessagesPage(QWidget):
    def __init__(self, user_data):
        super().__init__()
        self.user_data = user_data
        self.messages = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(15)

        title = QLabel("💬 PHC Messages — Instructions from Primary Health Centre")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #0f172a;")
        layout.addWidget(title)

        subtitle = QLabel("Messages from Government PHC officers regarding patient referrals, alerts, and instructions.")
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet("color: #64748b; font-size: 13px;")
        layout.addWidget(subtitle)

        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(["Date", "From Officer", "Patient", "Type", "Message", "Status"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.setStyleSheet("""
            QTableWidget { background: white; border: 1px solid #e2e8f0; border-radius: 8px; font-size: 13px; }
            QTableWidget::item { padding: 8px; }
            QHeaderView::section { background: #f8fafc; font-weight: bold; padding: 8px; border: none; border-bottom: 2px solid #e2e8f0; }
        """)
        layout.addWidget(self.table)

        btn_row = QHBoxLayout()
        mark_btn = QPushButton("✅ Mark as Read")
        mark_btn.setStyleSheet("background: #059669; color: white; font-weight: bold; padding: 10px 20px; border-radius: 8px;")
        mark_btn.clicked.connect(self.mark_read)
        btn_row.addWidget(mark_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        self.load_data()

    def load_data(self):
        self.messages = get_phc_messages(self.user_data['id'])
        self.table.setRowCount(len(self.messages))
        for r, m in enumerate(self.messages):
            ts = m.get('timestamp', '')
            if ts:
                ts = ts.split('.')[0]  # Remove microseconds
            self.table.setItem(r, 0, QTableWidgetItem(ts))
            self.table.setItem(r, 1, QTableWidgetItem(m.get('from_officer_name', '')))
            self.table.setItem(r, 2, QTableWidgetItem(m.get('patient_name', '') or 'General'))

            msg_type = m.get('message_type', 'INFO')
            type_colors = {'REFERRAL': '#dc2626', 'ALERT': '#d97706', 'INFO': '#3b82f6'}
            type_item = QTableWidgetItem(msg_type)
            type_item.setForeground(QColor(type_colors.get(msg_type, '#64748b')))
            type_item.setFont(QFont("Inter", 11, QFont.Weight.Bold))
            self.table.setItem(r, 3, type_item)

            self.table.setItem(r, 4, QTableWidgetItem(m.get('message', '')))

            is_read = m.get('is_read', 0)
            status_item = QTableWidgetItem("Read" if is_read else "🔴 Unread")
            if not is_read:
                status_item.setForeground(QColor("#dc2626"))
                status_item.setFont(QFont("Inter", 11, QFont.Weight.Bold))
            self.table.setItem(r, 5, status_item)

    def mark_read(self):
        row = self.table.currentRow()
        if row < 0 or row >= len(self.messages):
            QMessageBox.warning(self, "Select", "Please select a message first.")
            return
        msg = self.messages[row]
        mark_phc_message_read(msg['id'])
        self.load_data()
        # Refresh parent sidebar badge
        parent = self.parent()
        while parent:
            if isinstance(parent, AshaWorkerDashboard):
                parent.refresh_message_badge()
                break
            parent = parent.parent()
