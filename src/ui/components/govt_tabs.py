import json
import sqlite3
from datetime import datetime
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTableWidget, 
    QTableWidgetItem, QHeaderView, QMessageBox, QFileDialog, QLineEdit,
    QDialog, QFormLayout, QTextEdit, QComboBox, QGroupBox, QFrame
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont
from src.database import (
    DB_NAME, get_phc_alerts, send_phc_message, get_all_phc_messages,
    get_all_asha_workers, get_patients_for_asha
)

class GovtReportsWidget(QWidget):
    # Generates a state-wide summary report for government officials
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        self._data = []  # store loaded data for export
        
        # Header
        header_layout = QHBoxLayout()
        title = QLabel("State-Wide Aggregated Reports")
        title.setStyleSheet("font-size: 20px; font-weight: bold; color: #7c3aed;")
        header_layout.addWidget(title)
        
        export_btn = QPushButton("Export to PDF")
        export_btn.setStyleSheet("background-color: #7c3aed; color: white; padding: 8px 15px; border-radius: 5px; font-weight: bold;")
        export_btn.clicked.connect(self.export_pdf)
        header_layout.addWidget(export_btn, alignment=Qt.AlignmentFlag.AlignRight)
        
        layout.addLayout(header_layout)
        
        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["Metric Category", "Total Count", "Status", "Notes"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table)
        
        self.load_data()

    def export_pdf(self):
        """Generate a real PDF report of state-wide health data using ReportLab."""
        if not self._data:
            QMessageBox.warning(self, "No Data", "No report data to export.")
            return
        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
            from reportlab.lib.styles import getSampleStyleSheet
            from reportlab.lib import colors
            from io import BytesIO

            save_path, _ = QFileDialog.getSaveFileName(self, "Save State Report PDF", f"SwasthyaConnect_Report_{datetime.now().strftime('%Y%m%d')}.pdf", "PDF Files (*.pdf)")
            if not save_path:
                return

            buffer = BytesIO()
            doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=40, rightMargin=40, topMargin=60, bottomMargin=60)
            styles = getSampleStyleSheet()
            story = []

            story.append(Paragraph("Swasthya Connect — State-Wide Health Report", styles['h1']))
            story.append(Paragraph(f"Generated: {datetime.now().strftime('%d %B %Y, %I:%M %p')}", styles['Normal']))
            story.append(Spacer(1, 20))

            table_data = [["Metric Category", "Total Count", "Status", "Notes"]]
            for row in self._data:
                table_data.append(list(row))

            t = Table(table_data, colWidths=[180, 80, 80, 180])
            t.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#7c3aed')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 11),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.whitesmoke, colors.white]),
                ('BOX', (0, 0), (-1, -1), 0.5, colors.grey),
                ('INNERGRID', (0, 0), (-1, -1), 0.3, colors.grey),
                ('TOPPADDING', (0, 0), (-1, -1), 8),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ]))
            story.append(t)
            story.append(Spacer(1, 20))
            story.append(Paragraph("This report is generated from live Swasthya Connect database. Data is anonymized and read-only.", styles['Italic']))

            doc.build(story)
            pdf_bytes = buffer.getvalue()
            buffer.close()

            with open(save_path, 'wb') as f:
                f.write(pdf_bytes)
            QMessageBox.information(self, "Export Successful", f"State-wide health report saved to:\n{save_path}")
        except Exception as e:
            QMessageBox.critical(self, "Export Error", f"Failed to export PDF:\n{str(e)}")

    def load_data(self):
        try:
            conn = sqlite3.connect(DB_NAME, timeout=10.0)
            c = conn.cursor()
            
            c.execute("SELECT COUNT(*) FROM hospital_admissions")
            total_admissions = c.fetchone()[0]
            
            c.execute("SELECT COUNT(*) FROM appointments")
            total_appointments = c.fetchone()[0]
            
            c.execute("SELECT SUM(icu_beds_available) FROM hospital_resources")
            total_icu = c.fetchone()[0] or 0
            
            c.execute("SELECT COUNT(*) FROM hospital_ambulances WHERE status='Available'")
            total_amb = c.fetchone()[0]
            
            c.execute("SELECT COUNT(*) FROM users WHERE role='patient'")
            total_patients = c.fetchone()[0]
            
            c.execute("SELECT COUNT(*) FROM medical_records")
            total_records = c.fetchone()[0]
            
            c.execute("SELECT COUNT(*) FROM prescriptions")
            total_prescriptions = c.fetchone()[0]
            
            c.execute("SELECT COUNT(*) FROM referrals")
            total_referrals = c.fetchone()[0]

            conn.close()
            
            self._data = [
                ("Registered Patients", str(total_patients), "Normal", "Growing steadily"),
                ("Hospital Admissions", str(total_admissions), "High", "Seasonal spike"),
                ("Doctor Appointments", str(total_appointments), "Normal", ""),
                ("Medical Records Uploaded", str(total_records), "Normal", "AI-analyzed reports"),
                ("Prescriptions Digitized", str(total_prescriptions), "Normal", "From AI extraction"),
                ("Doctor Referrals", str(total_referrals), "Normal", "Cross-hospital referrals"),
                ("Available ICU Beds", str(int(total_icu)), "Critical", "Monitor closely"),
                ("Available Ambulances", str(total_amb), "Normal", "Sufficient coverage"),
            ]
            
            self.table.setRowCount(len(self._data))
            for r, row in enumerate(self._data):
                for col, val in enumerate(row):
                    item = QTableWidgetItem(val)
                    if col == 2:
                        item.setForeground(Qt.GlobalColor.white)
                        if val == "Normal": item.setBackground(Qt.GlobalColor.green)
                        elif val == "High": item.setBackground(Qt.GlobalColor.blue)
                        elif val == "Critical": item.setBackground(Qt.GlobalColor.red)
                    self.table.setItem(r, col, item)
                    
        except Exception as e:
            print(f"Govt reports error: {e}")

class GovtGrantApprovalWidget(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        
        title = QLabel("🏛️ Hospital Resource & Budget Grant Applications")
        title.setStyleSheet("font-size: 20px; font-weight: bold; color: #475569;")
        layout.addWidget(title)
        
        sub = QLabel("Review and disburse budget grants requested by hospitals. Disbursed funds are cryptographically recorded into SHA-256 Blockchain blocks to prevent corruption or fraudulent reallocation.")
        sub.setWordWrap(True)
        sub.setStyleSheet("color: #64748b; font-size: 13px; margin-bottom: 10px;")
        layout.addWidget(sub)
        
        # Action Bar
        act_frame = QWidget()
        act_frame.setStyleSheet("background: white; border: 1px solid #cbd5e1; border-radius: 8px; padding: 10px;")
        alayout = QHBoxLayout(act_frame)
        
        alayout.addWidget(QLabel("Approved Budget Allocation (₹):"))
        self.approved_amount_input = QLineEdit()
        self.approved_amount_input.setPlaceholderText("Enter Amount ₹ (e.g. 500000)")
        alayout.addWidget(self.approved_amount_input)
        
        approve_btn = QPushButton("✅ Approve & Disburse (Block Sealed)")
        approve_btn.setStyleSheet("background-color: #059669; color: white; font-weight: bold; padding: 8px 14px; border-radius: 6px;")
        approve_btn.clicked.connect(self.approve_grant)
        alayout.addWidget(approve_btn)
        
        reject_btn = QPushButton("❌ Reject Application")
        reject_btn.setStyleSheet("background-color: #dc2626; color: white; font-weight: bold; padding: 8px 14px; border-radius: 6px;")
        reject_btn.clicked.connect(self.reject_grant)
        alayout.addWidget(reject_btn)
        
        layout.addWidget(act_frame)
        
        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels(["Req ID", "Hospital Name", "Resource Category", "Qty", "Requested Budget (₹)", "Approved Budget (₹)", "Status", "Reason / Justification"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table)
        
        self.load_data()

    def load_data(self):
        from src.database import get_resource_requests
        rows = get_resource_requests()
        self.table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            self.table.setItem(r, 0, QTableWidgetItem(str(row['id'])))
            self.table.setItem(r, 1, QTableWidgetItem(str(row['hospital_name'])))
            self.table.setItem(r, 2, QTableWidgetItem(str(row['resource_category'])))
            self.table.setItem(r, 3, QTableWidgetItem(str(row['quantity'])))
            self.table.setItem(r, 4, QTableWidgetItem(f"₹ {row['requested_amount']:,.2f}"))
            self.table.setItem(r, 5, QTableWidgetItem(f"₹ {row['approved_amount']:,.2f}"))
            
            st_item = QTableWidgetItem(str(row['status']))
            if row['status'] == 'Approved':
                st_item.setForeground(Qt.GlobalColor.darkGreen)
            elif row['status'] == 'Rejected':
                st_item.setForeground(Qt.GlobalColor.red)
            else:
                st_item.setForeground(Qt.GlobalColor.darkYellow)
            self.table.setItem(r, 6, st_item)
            
            self.table.setItem(r, 7, QTableWidgetItem(str(row.get('reason') or '')))

    def approve_grant(self):
        from src.database import update_resource_request_status
        row_idx = self.table.currentRow()
        if row_idx < 0:
            QMessageBox.warning(self, "Selection Error", "Please select a grant request row from the table first.")
            return
            
        req_id = int(self.table.item(row_idx, 0).text())
        try:
            amt = float(self.approved_amount_input.text().strip() or 0)
        except ValueError:
            QMessageBox.warning(self, "Error", "Approved Amount must be a valid number.")
            return
            
        if amt <= 0:
            # Fallback to requested amount
            req_str = self.table.item(row_idx, 4).text().replace("₹", "").replace(",", "").strip()
            amt = float(req_str or 0)
            
        ok, msg = update_resource_request_status(req_id, "Approved", amt)
        if ok:
            QMessageBox.information(self, "Success", msg)
            self.approved_amount_input.clear()
            self.load_data()
        else:
            QMessageBox.warning(self, "Error", msg)

    def reject_grant(self):
        from src.database import update_resource_request_status
        row_idx = self.table.currentRow()
        if row_idx < 0:
            QMessageBox.warning(self, "Selection Error", "Please select a grant request row from the table first.")
            return
            
        req_id = int(self.table.item(row_idx, 0).text())
        ok, msg = update_resource_request_status(req_id, "Rejected", 0)
        if ok:
            QMessageBox.information(self, "Success", msg)
            self.load_data()
        else:
            QMessageBox.warning(self, "Error", msg)


class SendPHCMessageDialog(QDialog):
    """Dialog for a PHC Government officer to send a direct directive/referral to an ASHA worker."""
    def __init__(self, alert_data, govt_user_id, parent=None):
        super().__init__(parent)
        self.alert_data = alert_data
        self.govt_user_id = govt_user_id
        self.setWindowTitle("PHC Directive & Referral Dispatch")
        self.setMinimumWidth(520)
        self.setStyleSheet("background-color: #ffffff; color: #1e293b; font-family: Inter, sans-serif;")

        layout = QVBoxLayout(self)
        layout.setSpacing(14)
        layout.setContentsMargins(20, 20, 20, 20)

        # Header banner
        is_crit = alert_data.get('risk_level') == 'Critical'
        tag_color = "#dc2626" if is_crit else "#d97706"
        tag_bg = "#fee2e2" if is_crit else "#fef3c7"

        info_frame = QFrame()
        info_frame.setStyleSheet(f"background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 12px;")
        info_layout = QVBoxLayout(info_frame)
        info_layout.setSpacing(6)
        
        title_lbl = QLabel(f"<b>Dispatch to:</b> ASHA Worker <b>{alert_data.get('asha_name', 'ASHA Worker')}</b> ({alert_data.get('asha_phone', 'N/A')})")
        title_lbl.setStyleSheet("font-size: 13px; color: #0f172a;")
        info_layout.addWidget(title_lbl)

        patient_lbl = QLabel(f"<b>Patient:</b> {alert_data.get('patient_name')} (ID #{alert_data.get('patient_id')}) • "
                            f"<span style='background: {tag_bg}; color: {tag_color}; padding: 2px 6px; border-radius: 4px; font-weight: bold;'>{alert_data.get('risk_level')} RISK</span>")
        patient_lbl.setStyleSheet("font-size: 13px; color: #334155;")
        info_layout.addWidget(patient_lbl)
        layout.addWidget(info_frame)

        form = QFormLayout()
        form.setSpacing(10)

        self.type_combo = QComboBox()
        self.type_combo.addItems(["REFERRAL", "ALERT", "INFO"])
        self.type_combo.setStyleSheet("padding: 6px; border: 1px solid #cbd5e1; border-radius: 5px; font-size: 13px;")
        form.addRow("Directive Type:", self.type_combo)

        # Prepopulate smart recommendation
        if is_crit:
            default_text = (
                f"CRITICAL MEDICAL DIRECTIVE: Patient {alert_data.get('patient_name')} has critical vital anomalies "
                f"flagged during the survey. Please immediately assist in arranging transport and escort the patient "
                f"to the nearest Primary Health Centre / Taluka Hospital for emergency clinical evaluation."
            )
        else:
            default_text = (
                f"CLINICAL ADVISORY: Patient {alert_data.get('patient_name')} vitals indicate moderate risk flags. "
                f"Please conduct an in-person follow-up visit within 48 hours to monitor blood pressure/sugar, and ensure "
                f"compliance with prescribed medication."
            )

        self.msg_edit = QTextEdit()
        self.msg_edit.setPlainText(default_text)
        self.msg_edit.setStyleSheet("padding: 8px; border: 1px solid #cbd5e1; border-radius: 5px; font-size: 13px;")
        self.msg_edit.setMinimumHeight(110)
        form.addRow("Directive Body:", self.msg_edit)
        layout.addLayout(form)

        # Buttons
        btn_layout = QHBoxLayout()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setStyleSheet("padding: 8px 16px; border: 1px solid #cbd5e1; border-radius: 6px; color: #64748b; font-weight: 600;")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)

        send_btn = QPushButton("🚀 Dispatch Directive to ASHA")
        send_btn.setStyleSheet("background: #0284c7; color: white; font-weight: bold; padding: 8px 20px; border-radius: 6px;")
        send_btn.clicked.connect(self.handle_send)
        btn_layout.addWidget(send_btn)

        layout.addLayout(btn_layout)

    def handle_send(self):
        msg = self.msg_edit.toPlainText().strip()
        if not msg:
            QMessageBox.warning(self, "Validation Error", "Directive body cannot be empty.")
            return
        mtype = self.type_combo.currentText()
        ok = send_phc_message(
            from_govt_id=self.govt_user_id,
            to_asha_id=self.alert_data['asha_worker_id'],
            patient_id=self.alert_data['patient_id'],
            patient_name=self.alert_data.get('patient_name', 'Patient'),
            message=msg,
            message_type=mtype
        )
        if ok:
            QMessageBox.information(self, "Success", f"Directive successfully sent to ASHA worker {self.alert_data.get('asha_name')}.")
            self.accept()
        else:
            QMessageBox.warning(self, "Failed", "Could not dispatch directive. Please check database connection.")


class PHCAlertsWidget(QWidget):
    """Primary Health Centre Alerts — Displays Critical & Warning surveys from ASHA workers."""
    def __init__(self, govt_user_id=1):
        super().__init__()
        self.govt_user_id = govt_user_id
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(16)

        # Header row
        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("🏥 PHC Clinical Alerts & Rural Triage")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #0f172a;")
        sub = QLabel("Automated clinical risk flags triggered by door-to-door ASHA health surveys.")
        sub.setStyleSheet("font-size: 13px; color: #64748b;")
        title_box.addWidget(title)
        title_box.addWidget(sub)
        header.addLayout(title_box)

        header.addStretch()
        refresh_btn = QPushButton("🔄 Refresh Alerts")
        refresh_btn.setStyleSheet("background: #f1f5f9; border: 1px solid #cbd5e1; padding: 8px 16px; border-radius: 6px; font-weight: 600; color: #1e293b;")
        refresh_btn.clicked.connect(self.load_alerts)
        header.addWidget(refresh_btn)
        layout.addLayout(header)

        # Alerts summary stats card
        self.stats_card = QLabel()
        self.stats_card.setStyleSheet("background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 10px 16px; font-size: 13px; color: #334155;")
        layout.addWidget(self.stats_card)

        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels([
            "Survey Date", "Patient Name", "Phone", "State", "ASHA Worker", "Risk Level", "Flagged Vitals & Reasons", "Action"
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setDefaultSectionSize(48)
        self.table.setStyleSheet("""
            QTableWidget {
                background: white;
                border: 1px solid #e2e8f0;
                border-radius: 8px;
                gridline-color: #f1f5f9;
                font-size: 12px;
            }
            QHeaderView::section {
                background-color: #f8fafc;
                font-weight: bold;
                padding: 10px 8px;
                border: none;
                border-bottom: 2px solid #e2e8f0;
                color: #475569;
            }
        """)
        layout.addWidget(self.table)
        self.load_alerts()

    def load_alerts(self):
        alerts = get_phc_alerts()
        crit_count = sum(1 for a in alerts if a.get('risk_level') == 'Critical')
        warn_count = sum(1 for a in alerts if a.get('risk_level') == 'Warning')
        self.stats_card.setText(f"📊 <b>Active Clinical Flags:</b> <span style='color: #dc2626; font-weight: bold;'>{crit_count} Critical</span> &nbsp;|&nbsp; <span style='color: #d97706; font-weight: bold;'>{warn_count} Warning</span> &nbsp;|&nbsp; Total Pending Triage: {len(alerts)}")

        self.table.setRowCount(len(alerts))
        for row, a in enumerate(alerts):
            # 0: Date
            dt_str = a.get('survey_date') or a.get('timestamp', '')[:10]
            self.table.setItem(row, 0, QTableWidgetItem(str(dt_str)))

            # 1: Patient Name
            p_name = a.get('patient_name', 'Unknown')
            if a.get('is_pregnant'):
                p_name += f" (🤰 {a.get('pregnancy_weeks', '?')} wks)"
            self.table.setItem(row, 1, QTableWidgetItem(p_name))

            # 2: Phone
            self.table.setItem(row, 2, QTableWidgetItem(str(a.get('patient_phone') or 'N/A')))

            # 3: State
            self.table.setItem(row, 3, QTableWidgetItem(str(a.get('patient_state') or 'Maharashtra')))

            # 4: ASHA Worker
            asha_name = a.get('asha_name', 'ASHA')
            self.table.setItem(row, 4, QTableWidgetItem(asha_name))

            # 5: Risk Level
            risk = a.get('risk_level', 'Normal')
            risk_item = QTableWidgetItem(f"🔴 {risk}" if risk == 'Critical' else f"🟡 {risk}")
            risk_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if risk == 'Critical':
                risk_item.setForeground(QColor("#dc2626"))
                risk_item.setBackground(QColor("#fee2e2"))
                risk_item.setFont(QFont("Inter", 11, QFont.Weight.Bold))
            else:
                risk_item.setForeground(QColor("#b45309"))
                risk_item.setBackground(QColor("#fef3c7"))
                risk_item.setFont(QFont("Inter", 11, QFont.Weight.Bold))
            self.table.setItem(row, 5, risk_item)

            # 6: Flagged details
            raw_flags = a.get('risk_flags') or '[]'
            flag_texts = []
            try:
                flags_data = json.loads(raw_flags) if isinstance(raw_flags, str) else raw_flags
                for f in flags_data:
                    param = f.get('parameter', '')
                    val = f.get('value', '')
                    unit = f.get('unit', '')
                    msg = f.get('message', '')
                    flag_texts.append(f"{param}: {val} {unit} ({msg})")
            except Exception:
                flag_texts = [str(raw_flags)]

            # Vitals snippet
            vitals_parts = []
            if a.get('blood_pressure_sys') and a.get('blood_pressure_dia'):
                vitals_parts.append(f"BP {a.get('blood_pressure_sys')}/{a.get('blood_pressure_dia')}")
            if a.get('heart_rate'):
                vitals_parts.append(f"HR {a.get('heart_rate')} bpm")
            if a.get('spo2'):
                vitals_parts.append(f"SpO2 {a.get('spo2')}%")
            if a.get('hemoglobin'):
                vitals_parts.append(f"Hb {a.get('hemoglobin')} g/dL")
            if a.get('blood_sugar'):
                vitals_parts.append(f"Sugar {a.get('blood_sugar')} mg/dL")

            vitals_summary = " | ".join(vitals_parts)
            reasons_summary = "; ".join(flag_texts)
            cell_text = f"{reasons_summary}\n[{vitals_summary}]" if vitals_summary else reasons_summary
            self.table.setItem(row, 6, QTableWidgetItem(cell_text))

            # 7: Action Button
            action_btn = QPushButton("📩 Send Referral")
            if risk == 'Critical':
                action_btn.setStyleSheet("background: #dc2626; color: white; font-weight: bold; padding: 6px 12px; border-radius: 5px;")
            else:
                action_btn.setStyleSheet("background: #d97706; color: white; font-weight: bold; padding: 6px 12px; border-radius: 5px;")
            action_btn.clicked.connect(lambda checked, alert_item=a: self.open_dispatch_dialog(alert_item))
            self.table.setCellWidget(row, 7, action_btn)

    def open_dispatch_dialog(self, alert_data):
        dlg = SendPHCMessageDialog(alert_data, self.govt_user_id, self)
        dlg.exec()


class PHCMessagingWidget(QWidget):
    """PHC Directives & ASHA Communications Hub for Government Officials."""
    def __init__(self, govt_user_id=1):
        super().__init__()
        self.govt_user_id = govt_user_id
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(18)

        # Header
        hdr = QVBoxLayout()
        title = QLabel("💬 PHC & ASHA Communications Hub")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #0f172a;")
        sub = QLabel("Issue official medical directives, emergency referrals, and maternal care guidance to field ASHA workers.")
        sub.setStyleSheet("font-size: 13px; color: #64748b;")
        hdr.addWidget(title)
        hdr.addWidget(sub)
        layout.addLayout(hdr)

        # Compose Card
        compose_box = QGroupBox("Compose New PHC Directive")
        compose_box.setStyleSheet("""
            QGroupBox {
                background: white;
                border: 1px solid #e2e8f0;
                border-radius: 8px;
                font-weight: bold;
                font-size: 14px;
                padding-top: 20px;
                margin-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top left;
                padding: 0 10px;
                color: #0284c7;
            }
        """)
        compose_layout = QVBoxLayout(compose_box)
        compose_layout.setSpacing(12)

        form = QFormLayout()
        form.setSpacing(10)

        # ASHA worker selector
        self.asha_combo = QComboBox()
        self.asha_combo.setStyleSheet("padding: 6px; border: 1px solid #cbd5e1; border-radius: 5px; font-size: 13px;")
        form.addRow("Target ASHA Worker:", self.asha_combo)

        # Patient name / selector
        self.patient_combo = QComboBox()
        self.patient_combo.setStyleSheet("padding: 6px; border: 1px solid #cbd5e1; border-radius: 5px; font-size: 13px;")
        form.addRow("Regarding Patient:", self.patient_combo)

        # Message type
        self.type_combo = QComboBox()
        self.type_combo.addItems(["REFERRAL", "ALERT", "INFO"])
        self.type_combo.setStyleSheet("padding: 6px; border: 1px solid #cbd5e1; border-radius: 5px; font-size: 13px;")
        form.addRow("Directive Type:", self.type_combo)

        # Message body
        self.msg_edit = QTextEdit()
        self.msg_edit.setPlaceholderText("Enter official instructions, PHC doctor referral details, or required intervention...")
        self.msg_edit.setStyleSheet("padding: 8px; border: 1px solid #cbd5e1; border-radius: 5px; font-size: 13px;")
        self.msg_edit.setMaximumHeight(85)
        form.addRow("Directive Content:", self.msg_edit)
        compose_layout.addLayout(form)

        # Send row
        send_row = QHBoxLayout()
        send_row.addStretch()
        send_btn = QPushButton("🚀 Send PHC Directive")
        send_btn.setStyleSheet("background: #0284c7; color: white; font-weight: bold; padding: 10px 24px; border-radius: 6px;")
        send_btn.clicked.connect(self.handle_send_directive)
        send_row.addWidget(send_btn)
        compose_layout.addLayout(send_row)

        layout.addWidget(compose_box)

        # History Header & Table
        hist_header = QHBoxLayout()
        hist_title = QLabel("📋 Dispatch History (Sent Directives)")
        hist_title.setStyleSheet("font-size: 16px; font-weight: bold; color: #1e293b;")
        hist_header.addWidget(hist_title)
        hist_header.addStretch()
        refresh_hist_btn = QPushButton("🔄 Refresh")
        refresh_hist_btn.setStyleSheet("background: #f1f5f9; border: 1px solid #cbd5e1; padding: 6px 14px; border-radius: 4px; font-weight: 600; color: #334155;")
        refresh_hist_btn.clicked.connect(self.load_messages)
        hist_header.addWidget(refresh_hist_btn)
        layout.addLayout(hist_header)

        self.history_table = QTableWidget()
        self.history_table.setColumnCount(7)
        self.history_table.setHorizontalHeaderLabels([
            "Timestamp", "ASHA Worker", "Phone", "Patient", "Type", "Status", "Message Content"
        ])
        self.history_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.history_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.history_table.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeMode.Stretch)
        self.history_table.setStyleSheet("""
            QTableWidget {
                background: white;
                border: 1px solid #e2e8f0;
                border-radius: 8px;
                gridline-color: #f1f5f9;
                font-size: 12px;
            }
            QHeaderView::section {
                background-color: #f8fafc;
                font-weight: bold;
                padding: 8px;
                border: none;
                border-bottom: 2px solid #e2e8f0;
                color: #475569;
            }
        """)
        layout.addWidget(self.history_table)

        self.populate_dropdowns()
        self.load_messages()

    def populate_dropdowns(self):
        self.asha_combo.clear()
        workers = get_all_asha_workers()
        for w in workers:
            display_name = f"{w['full_name']} ({w.get('unique_id') or w.get('phone')}) — {w.get('state', 'Maharashtra')}"
            self.asha_combo.addItem(display_name, w['id'])

        if not workers:
            self.asha_combo.addItem("No registered ASHA workers found", None)

        self.patient_combo.clear()
        self.patient_combo.addItem("General / No Specific Patient", None)
        patients = get_patients_for_asha()
        for p in patients:
            self.patient_combo.addItem(f"{p['full_name']} (Phone: {p.get('phone')}, {p.get('state')})", p['id'])

    def handle_send_directive(self):
        asha_id = self.asha_combo.currentData()
        if not asha_id:
            QMessageBox.warning(self, "Error", "Please select a registered ASHA worker.")
            return

        msg = self.msg_edit.toPlainText().strip()
        if not msg:
            QMessageBox.warning(self, "Error", "Directive message cannot be empty.")
            return

        p_id = self.patient_combo.currentData()
        p_name = self.patient_combo.currentText() if p_id else "Community / General"
        if p_id:
            p_name = p_name.split(" (")[0]

        mtype = self.type_combo.currentText()
        ok = send_phc_message(
            from_govt_id=self.govt_user_id,
            to_asha_id=asha_id,
            patient_id=p_id or 0,
            patient_name=p_name,
            message=msg,
            message_type=mtype
        )
        if ok:
            QMessageBox.information(self, "Success", "Directive successfully dispatched to ASHA worker.")
            self.msg_edit.clear()
            self.load_messages()
        else:
            QMessageBox.warning(self, "Error", "Failed to dispatch message.")

    def load_messages(self):
        messages = get_all_phc_messages()
        self.history_table.setRowCount(len(messages))
        for row, m in enumerate(messages):
            self.history_table.setItem(row, 0, QTableWidgetItem(str(m.get('timestamp', ''))[:19]))
            self.history_table.setItem(row, 1, QTableWidgetItem(str(m.get('to_asha_name') or 'ASHA Worker')))
            self.history_table.setItem(row, 2, QTableWidgetItem(str(m.get('to_asha_phone') or 'N/A')))
            self.history_table.setItem(row, 3, QTableWidgetItem(str(m.get('patient_name') or 'General')))

            mtype = m.get('message_type', 'INFO')
            type_item = QTableWidgetItem(mtype)
            if mtype == 'REFERRAL':
                type_item.setForeground(QColor("#0284c7"))
                type_item.setFont(QFont("Inter", 11, QFont.Weight.Bold))
            elif mtype == 'ALERT':
                type_item.setForeground(QColor("#dc2626"))
                type_item.setFont(QFont("Inter", 11, QFont.Weight.Bold))
            self.history_table.setItem(row, 4, type_item)

            status_str = "✓ Read" if m.get('is_read') else "⏳ Delivered"
            status_item = QTableWidgetItem(status_str)
            if m.get('is_read'):
                status_item.setForeground(QColor("#16a34a"))
            else:
                status_item.setForeground(QColor("#ea580c"))
            self.history_table.setItem(row, 5, status_item)

            self.history_table.setItem(row, 6, QTableWidgetItem(str(m.get('message', ''))))

