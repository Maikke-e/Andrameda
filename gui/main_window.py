import sys
import asyncio
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QSpacerItem, QSizePolicy, QFrame
)
from PyQt6.QtCore import Qt, QSize, pyqtSignal, QTimer, QPoint, QPointF
from PyQt6.QtGui import QFont, QColor, QPalette, QIcon, QPainter, QBrush, QPen, QRadialGradient

# A custom widget for the glowing circle in the center
class GlowingCircleWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(300, 300)
        self.rotation_angle = 0

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_rotation)
        self.timer.start(50)  # Update every 50ms (20fps)

    def update_rotation(self):
        self.rotation_angle = (self.rotation_angle + 1) % 360
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = self.rect()
        center = rect.center()

        painter.translate(center)

        # Save painter state before rotation
        painter.save()
        painter.rotate(self.rotation_angle)

        # Draw outer dashed ring (purple)
        pen = QPen(QColor(138, 43, 226, 100)) # BlueViolet with alpha
        pen.setWidth(10)
        pen.setStyle(Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.drawEllipse(QPoint(0, 0), 120, 120)

        painter.restore()

        # Save painter state before inner rotation
        painter.save()
        painter.rotate(-self.rotation_angle * 1.5) # Rotate opposite direction and faster

        # Draw middle ring (purple, lighter)
        pen = QPen(QColor(186, 85, 211, 180)) # MediumOrchid with alpha
        pen.setWidth(4)
        pen.setStyle(Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.drawEllipse(QPoint(0, 0), 90, 90)

        painter.restore()

        # Create radial gradient for inner glowing core
        gradient = QRadialGradient(QPointF(0.0, 0.0), 40.0)
        gradient.setColorAt(0.0, QColor(238, 130, 238, 255)) # Violet at center
        gradient.setColorAt(1.0, QColor(148, 0, 211, 200))   # DarkViolet at edge

        # Draw inner glowing core
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(gradient))
        painter.drawEllipse(QPoint(0, 0), 40, 40)

        # Soft glow (large diffuse purple circle)
        painter.setBrush(QBrush(QColor(138, 43, 226, 60)))
        painter.drawEllipse(QPoint(0, 0), 70, 70)

class AndromedaMainWindow(QMainWindow):
    command_entered = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Andromeda Voice Assistant")
        self.resize(500, 750)
        self.setMinimumSize(450, 700)

        # Set dark theme for the main window
        self.setStyleSheet("""
            QMainWindow {
                background-color: #0f111a;
            }
            QLabel {
                color: #ffffff;
            }
        """)

        self._init_ui()

    def _init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(20, 20, 20, 20)

        # --- Header ---
        header_layout = QHBoxLayout()
        header_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        # Logo placeholder
        logo_label = QLabel("🌌")
        logo_label.setFont(QFont("Segoe UI", 32))
        logo_label.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        # Title
        title_layout = QVBoxLayout()
        title_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        title_layout.setSpacing(0)

        title_label = QLabel("ANDROMEDA")
        title_label.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
        title_label.setStyleSheet("color: white;")

        subtitle_label = QLabel("v3.0 beta")
        subtitle_label.setFont(QFont("Segoe UI", 9))
        subtitle_label.setStyleSheet("color: #888888;")

        title_layout.addWidget(title_label)
        title_layout.addWidget(subtitle_label)

        # We group logo and titles closely
        left_header = QHBoxLayout()
        left_header.addWidget(logo_label)
        left_header.addSpacing(10)
        left_header.addLayout(title_layout)

        header_layout.addLayout(left_header)
        header_layout.addStretch()  # pushes buttons to the right


        # Header buttons
        btn_commands = QPushButton("🔠 КОМАНДЫ")
        btn_settings = QPushButton("⚙️ НАСТРОЙКИ")

        btn_style = """
            QPushButton {
                background-color: transparent;
                color: #cccccc;
                border: none;
                font-size: 12px;
                font-weight: bold;
                padding: 5px;
            }
            QPushButton:hover {
                color: #ffffff;
            }
        """
        btn_commands.setStyleSheet(btn_style)
        btn_settings.setStyleSheet(btn_style)

        header_layout.addWidget(btn_commands)
        header_layout.addWidget(btn_settings)

        main_layout.addLayout(header_layout)

        # --- Spacer ---
        main_layout.addSpacing(30)

        # --- Input Bar ---
        input_layout = QHBoxLayout()

        self.input_field = QLineEdit()
        self.input_field.setPlaceholderText("Введите команду или скажите «Андромеда» ...")
        self.input_field.setStyleSheet("""
            QLineEdit {
                background-color: #1a1c23;
                color: white;
                border: 1px solid #333333;
                border-radius: 20px;
                padding: 10px 15px;
                font-size: 14px;
            }
        """)
        self.input_field.returnPressed.connect(self._on_submit)

        self.btn_submit = QPushButton("▶")
        self.btn_submit.setFixedSize(40, 40)
        self.btn_submit.setStyleSheet("""
            QPushButton {
                background-color: #222530;
                color: white;
                border-radius: 20px;
                font-size: 16px;
            }
            QPushButton:hover {
                background-color: #333745;
            }
        """)
        self.btn_submit.clicked.connect(self._on_submit)

        input_layout.addWidget(self.input_field)
        input_layout.addWidget(self.btn_submit)

        main_layout.addLayout(input_layout)

        # --- Output / Response label ---
        self.response_label = QLabel("")
        self.response_label.setWordWrap(True)
        self.response_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.response_label.setStyleSheet("color: #ee82ee; font-size: 14px; min-height: 40px;")
        main_layout.addWidget(self.response_label)

        # --- Spacer ---
        main_layout.addStretch()

        # --- Central Visual ---
        self.circle_widget = GlowingCircleWidget()
        visual_layout = QHBoxLayout()
        visual_layout.addStretch()
        visual_layout.addWidget(self.circle_widget)
        visual_layout.addStretch()
        main_layout.addLayout(visual_layout)

        # --- Spacer ---
        main_layout.addStretch()

        # --- Footer Status Bar ---
        footer_layout = QHBoxLayout()

        self.status_mic = self._create_status_widget("🟢", "Микрофон", "Готов (Активен)")
        self.status_nn = self._create_status_widget("🟠", "Нейросети", "Groq + Silero")
        self.status_res = self._create_status_widget("🔵", "Ресурсы", "RAM: --")

        footer_layout.addWidget(self.status_mic, alignment=Qt.AlignmentFlag.AlignLeft)
        footer_layout.addStretch()
        footer_layout.addWidget(self.status_nn, alignment=Qt.AlignmentFlag.AlignCenter)
        footer_layout.addStretch()
        footer_layout.addWidget(self.status_res, alignment=Qt.AlignmentFlag.AlignRight)

        main_layout.addLayout(footer_layout)

        # --- Credits ---
        credits_label = QLabel("© 2026. Андромеда Проект")
        credits_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        credits_label.setStyleSheet("color: #555555; font-size: 10px; margin-top: 10px;")
        main_layout.addWidget(credits_label)


    def _create_status_widget(self, icon, title, subtitle):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)

        title_layout = QHBoxLayout()
        icon_lbl = QLabel(icon)
        title_lbl = QLabel(title)

        if "Микрофон" in title:
            title_lbl.setStyleSheet("color: #00ff00; font-weight: bold;")
        elif "Нейросети" in title:
            title_lbl.setStyleSheet("color: #ffaa00; font-weight: bold;")
        else:
            title_lbl.setStyleSheet("color: #0088ff; font-weight: bold;")

        title_layout.addWidget(icon_lbl)
        title_layout.addWidget(title_lbl)
        title_layout.addStretch()

        sub_lbl = QLabel(subtitle)
        sub_lbl.setStyleSheet("color: #888888; font-size: 10px;")

        # Save reference for later updates
        if "Микрофон" in title:
            self.lbl_mic_status = sub_lbl
        elif "Ресурсы" in title:
            self.lbl_res_status = sub_lbl

        layout.addLayout(title_layout)
        layout.addWidget(sub_lbl)

        return widget

    def _on_submit(self):
        text = self.input_field.text().strip()
        if text:
            self.input_field.clear()
            self.response_label.setText(f"Обработка: {text}...")
            self.command_entered.emit(text)

    def set_response(self, text):
        self.response_label.setText(text)

    def update_resources(self, ram_mb, cpu_percent):
        if hasattr(self, 'lbl_res_status'):
            self.lbl_res_status.setText(f"RAM: {ram_mb}MB | CPU: {cpu_percent}%")

    def update_mic_status(self, text):
        if hasattr(self, 'lbl_mic_status'):
            self.lbl_mic_status.setText(text)

if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = AndromedaMainWindow()
    window.show()
    sys.exit(app.exec())
