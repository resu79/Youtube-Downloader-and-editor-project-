import sys
import os
import tempfile
import atexit
from PySide6.QtWidgets import QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton

from gui import DownloadTab, EditTab, AutomationTab, AutoBulkTab  # Make sure AutoBulkTab is imported here

# --------------------------
# Dark Theme Stylesheet
# --------------------------
DARK_THEME = """
QWidget {
    background-color: #121212;
    color: #E0E0E0;
    font-family: Segoe UI, sans-serif;
    font-size: 14px;
}

QPushButton {
    background-color: #9b59b6;
    color: white;
    border-radius: 10px;
    padding: 8px 16px;
    font-weight: bold;
}
QPushButton:hover {
    background-color: #e056fd;
}
QPushButton:checked {
    background-color: #8e44ad;
}

QLineEdit, QComboBox {
    background-color: #1e1e1e;
    border: 1px solid #333;
    border-radius: 6px;
    padding: 6px;
    color: #E0E0E0;
}

QProgressBar {
    border: 1px solid #333;
    border-radius: 8px;
    text-align: center;
    background-color: #1e1e1e;
    color: white;
}
QProgressBar::chunk {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #9b59b6, stop:1 #e056fd);
    border-radius: 8px;
}

QListWidget {
    background-color: #1e1e1e;
    border: 1px solid #333;
    border-radius: 8px;
    padding: 4px;
}
QListWidget::item {
    padding: 6px;
}
QListWidget::item:selected {
    background-color: #9b59b6;
    color: white;
}

QSlider::groove:horizontal {
    border: 1px solid #333;
    height: 6px;
    background: #1e1e1e;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    background: #9b59b6;
    border: 1px solid #333;
    width: 16px;
    margin: -5px 0;
    border-radius: 8px;
}
QSlider::handle:horizontal:hover {
    background: #e056fd;
}
"""

@atexit.register
def cleanup_temp():
    temp = tempfile.gettempdir()
    for f in os.listdir(temp):
        if f.startswith("cut_preview_") and f.endswith(".mp4"):
            try:
                os.remove(os.path.join(temp, f))
            except:
                pass

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("YouTube Downloader & Video Cutter")
        self.resize(1000, 720)

        # Sidebar
        self.sidebar = QWidget()
        self.sidebar_layout = QVBoxLayout()
        self.sidebar.setLayout(self.sidebar_layout)

        # Sidebar buttons for tabs
        self.download_button = QPushButton("Download")
        self.edit_button = QPushButton("Edit")
        self.automation_button = QPushButton("Automation")
        self.autoBulk_button = QPushButton("Auto Bulk")  # New button for Auto Bulk tab

        self.sidebar_layout.addWidget(self.download_button)
        self.sidebar_layout.addWidget(self.edit_button)
        self.sidebar_layout.addWidget(self.automation_button)
        self.sidebar_layout.addWidget(self.autoBulk_button)  # Add Auto Bulk button
        self.sidebar_layout.addStretch()

        # Create tab widgets
        self.download_tab = DownloadTab()
        self.edit_tab = EditTab()
        self.automation_tab = AutomationTab()
        self.autoBulk_tab = AutoBulkTab()  # Auto Bulk tab widget

        # Main layout
        self.main_widget = QWidget()
        self.main_layout = QHBoxLayout()
        self.main_widget.setLayout(self.main_layout)

        self.main_layout.addWidget(self.sidebar)

        # Add all tabs to main layout (only one visible at a time)
        self.main_layout.addWidget(self.download_tab)
        self.main_layout.addWidget(self.edit_tab)
        self.main_layout.addWidget(self.automation_tab)
        self.main_layout.addWidget(self.autoBulk_tab)

        self.setCentralWidget(self.main_widget)

        # Show only download tab initially
        self.show_download()

        # Connect sidebar buttons to tab show/hide methods
        self.download_button.clicked.connect(self.show_download)
        self.edit_button.clicked.connect(self.show_edit)
        self.automation_button.clicked.connect(self.show_automation)
        self.autoBulk_button.clicked.connect(self.show_autoBulk)

    # -------------------- Show/hide tab methods --------------------
    def show_download(self):
        self.download_tab.show()
        self.edit_tab.hide()
        self.automation_tab.hide()
        self.autoBulk_tab.hide()

    def show_edit(self):
        self.download_tab.hide()
        self.edit_tab.show()
        self.automation_tab.hide()
        self.autoBulk_tab.hide()

    def show_automation(self):
        self.download_tab.hide()
        self.edit_tab.hide()
        self.automation_tab.show()
        self.autoBulk_tab.hide()

    def show_autoBulk(self):
        self.download_tab.hide()
        self.edit_tab.hide()
        self.automation_tab.hide()
        self.autoBulk_tab.show()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyleSheet(DARK_THEME)  # Apply dark purple theme globally
    window = MainWindow()
    window.show()
    sys.exit(app.exec())