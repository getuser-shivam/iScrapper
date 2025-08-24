import sys
import os
import time
from datetime import datetime
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                            QHBoxLayout, QLabel, QLineEdit, QPushButton, 
                            QComboBox, QTableWidget, QTableWidgetItem, 
                            QHeaderView, QMessageBox, QTabWidget, QCheckBox,
                            QGroupBox, QFormLayout, QSystemTrayIcon, QMenu)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer
from PyQt6.QtGui import QIcon, QPixmap, QAction
from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
import json
import dotenv
from pathlib import Path
from .meroshare_helper import NotificationSystem

class MeroshareAutomation(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("MeroShare Automation")
        self.setGeometry(100, 100, 800, 600)
        
        # Create tabs
        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)
        
        # Create main tabs
        self.login_tab = QWidget()
        self.ipo_tab = QWidget()
        
        # Add tabs to widget
        self.tabs.addTab(self.login_tab, "Login")
        self.tabs.addTab(self.ipo_tab, "IPO Checker")
        
        # Setup each tab
        self.setup_login_tab()
        self.setup_ipo_tab()
        
        # Load saved credentials if any
        self.load_credentials()
        
        # Initialize browser
        self.browser = None
        
        # Timer for automatic checking
        self.check_timer = QTimer()
        self.check_timer.timeout.connect(self.check_ipos)
        
        # Setup system tray
        self.tray_icon = NotificationSystem.setup_system_tray(QApplication.instance(), self)
        if self.tray_icon:
            self.setup_tray_menu()
            
        # Track IPOs we've seen to detect new ones
        self.known_ipos = set()
        
    def setup_tray_menu(self):
        # Create the menu
        tray_menu = QMenu()
        
        # Add menu actions
        check_action = QAction("Check IPOs Now", self)
        check_action.triggered.connect(self.check_ipos)
        tray_menu.addAction(check_action)
        
        show_action = QAction("Show Window", self)
        show_action.triggered.connect(self.show)
        tray_menu.addAction(show_action)
        
        tray_menu.addSeparator()
        
        quit_action = QAction("Quit", self)
        quit_action.triggered.connect(QApplication.instance().quit)
        tray_menu.addAction(quit_action)
        
        # Add the menu to the tray icon
        self.tray_icon.setContextMenu(tray_menu)
        
        # Make double click show the window
        self.tray_icon.activated.connect(self.tray_icon_activated)
        
    def tray_icon_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.show()
            self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized | Qt.WindowState.WindowActive)
            self.activateWindow()
        
    def setup_login_tab(self):
        layout = QVBoxLayout()
        
        # Credentials group
        cred_group = QGroupBox("Login Credentials")
        cred_layout = QFormLayout()
        
        # DP field
        self.dp_combo = QComboBox()
        self.dp_combo.setEditable(True)
        self.dp_combo.setMinimumWidth(300)
        cred_layout.addRow("Depository Participant:", self.dp_combo)
        
        # Username field
        self.username_input = QLineEdit()
        cred_layout.addRow("Username:", self.username_input)
        
        # Password field
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        cred_layout.addRow("Password:", self.password_input)
        
        # Remember me
        self.remember_check = QCheckBox("Remember credentials")
        cred_layout.addRow("", self.remember_check)
        
        cred_group.setLayout(cred_layout)
        layout.addWidget(cred_group)
        
        # Buttons
        btn_layout = QHBoxLayout()
        self.test_login_btn = QPushButton("Test Login")
        self.test_login_btn.clicked.connect(self.test_login)
        btn_layout.addWidget(self.test_login_btn)
        
        self.save_btn = QPushButton("Save")
        self.save_btn.clicked.connect(self.save_credentials)
        btn_layout.addWidget(self.save_btn)
        
        layout.addLayout(btn_layout)
        layout.addStretch()
        
        self.login_tab.setLayout(layout)
    
    def setup_ipo_tab(self):
        layout = QVBoxLayout()
        
        # Control panel
        control_layout = QHBoxLayout()
        
        self.check_now_btn = QPushButton("Check IPOs Now")
        self.check_now_btn.clicked.connect(self.check_ipos)
        control_layout.addWidget(self.check_now_btn)
        
        self.auto_check = QCheckBox("Auto check every")
        control_layout.addWidget(self.auto_check)
        
        self.check_interval = QComboBox()
        for interval in ["5 minutes", "15 minutes", "30 minutes", "1 hour", "3 hours"]:
            self.check_interval.addItem(interval)
        control_layout.addWidget(self.check_interval)
        
        self.auto_check.toggled.connect(self.toggle_auto_check)
        
        # Run in background
        self.minimize_check = QCheckBox("Minimize to tray when running")
        self.minimize_check.setChecked(True)
        control_layout.addWidget(self.minimize_check)
        
        control_layout.addStretch()
        
        layout.addLayout(control_layout)
        
        # IPO table
        self.ipo_table = QTableWidget(0, 4)
        self.ipo_table.setHorizontalHeaderLabels(["Company", "Open Date", "Close Date", "Status"])
        self.ipo_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.ipo_table)
        
        self.last_checked_label = QLabel("Last checked: Never")
        layout.addWidget(self.last_checked_label)
        
        self.ipo_tab.setLayout(layout)
    
    def load_credentials(self):
        # Try to load saved credentials
        credentials_file = Path("meroshare_credentials.json")
        if credentials_file.exists():
            try:
                with open(credentials_file, "r") as f:
                    data = json.load(f)
                    self.dp_combo.addItem(data.get("dp", ""))
                    self.username_input.setText(data.get("username", ""))
                    self.password_input.setText(data.get("password", ""))
                    self.remember_check.setChecked(True)
            except Exception as e:
                print(f"Error loading credentials: {e}")
    
    def save_credentials(self):
        if self.remember_check.isChecked():
            credentials = {
                "dp": self.dp_combo.currentText(),
                "username": self.username_input.text(),
                "password": self.password_input.text()
            }
            try:
                with open("meroshare_credentials.json", "w") as f:
                    json.dump(credentials, f)
                QMessageBox.information(self, "Success", "Credentials saved successfully")
            except Exception as e:
                QMessageBox.warning(self, "Error", f"Failed to save credentials: {e}")
        else:
            # Remove saved credentials if exists
            if Path("meroshare_credentials.json").exists():
                os.remove("meroshare_credentials.json")
    
    def test_login(self):
        dp = self.dp_combo.currentText()
        username = self.username_input.text()
        password = self.password_input.text()
        
        if not dp or not username or not password:
            QMessageBox.warning(self, "Error", "Please fill in all fields")
            return
        
        # Initialize browser in a separate thread
        self.login_thread = BrowserThread(dp, username, password)
        self.login_thread.status_signal.connect(self.handle_login_status)
        self.login_thread.start()
        self.test_login_btn.setEnabled(False)
        self.test_login_btn.setText("Logging in...")
    
    def handle_login_status(self, success, message):
        self.test_login_btn.setEnabled(True)
        self.test_login_btn.setText("Test Login")
        
        if success:
            QMessageBox.information(self, "Success", "Login successful!")
            # Auto save if successful and remember is checked
            if self.remember_check.isChecked():
                self.save_credentials()
        else:
            QMessageBox.warning(self, "Error", f"Login failed: {message}")
    
    def toggle_auto_check(self, checked):
        if checked:
            # Get the interval in minutes
            interval_text = self.check_interval.currentText()
            if "hour" in interval_text:
                # Convert hours to minutes
                hours = int(interval_text.split()[0])
                interval_mins = hours * 60
            else:
                interval_mins = int(interval_text.split()[0])
            
            # Start the timer (convert to milliseconds)
            self.check_timer.start(interval_mins * 60 * 1000)
            
            # Minimize to tray if option selected
            if self.minimize_check.isChecked():
                self.hide()
                if self.tray_icon:
                    self.tray_icon.showMessage(
                        "MeroShare Automation", 
                        f"Auto-checking IPOs every {interval_text}. The app will run in the background.",
                        QSystemTrayIcon.MessageIcon.Information, 
                        3000
                    )
        else:
            self.check_timer.stop()
    
    def check_ipos(self):
        dp = self.dp_combo.currentText()
        username = self.username_input.text()
        password = self.password_input.text()
        
        if not dp or not username or not password:
            QMessageBox.warning(self, "Error", "Please fill in login credentials first")
            return
        
        # Check IPOs in a separate thread
        self.ipo_thread = IPOCheckerThread(dp, username, password)
        self.ipo_thread.status_signal.connect(self.handle_ipo_check)
        self.ipo_thread.ipo_signal.connect(self.update_ipo_table)
        self.ipo_thread.start()
        
        self.check_now_btn.setEnabled(False)
        self.check_now_btn.setText("Checking...")
    
    def handle_ipo_check(self, success, message):
        self.check_now_btn.setEnabled(True)
        self.check_now_btn.setText("Check IPOs Now")
        
        if not success:
            QMessageBox.warning(self, "Error", f"Failed to check IPOs: {message}")
        
        # Update last checked time
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.last_checked_label.setText(f"Last checked: {now}")
    
    def update_ipo_table(self, ipos):
        # Clear the table
        self.ipo_table.setRowCount(0)
        
        # Track new IPOs
        new_ipos = []
        current_ipo_identifiers = set()
        
        # Add new data
        for ipo in ipos:
            row_position = self.ipo_table.rowCount()
            self.ipo_table.insertRow(row_position)
            
            self.ipo_table.setItem(row_position, 0, QTableWidgetItem(ipo["company"]))
            self.ipo_table.setItem(row_position, 1, QTableWidgetItem(ipo["open_date"]))
            self.ipo_table.setItem(row_position, 2, QTableWidgetItem(ipo["close_date"]))
            self.ipo_table.setItem(row_position, 3, QTableWidgetItem(ipo["status"]))
            
            # Create unique identifier for this IPO
            ipo_id = f"{ipo['company']}_{ipo['open_date']}_{ipo['close_date']}"
            current_ipo_identifiers.add(ipo_id)
            
            # Check if this is a new IPO we haven't seen before
            if ipo_id not in self.known_ipos and ipo["status"] == "Open for Application":
                new_ipos.append(ipo)
        
        # Update known IPOs
        self.known_ipos = current_ipo_identifiers
        
        # Show notification for new IPOs
        if new_ipos:
            notification_title = f"New IPO{'s' if len(new_ipos) > 1 else ''} Available!"
            notification_message = "\n".join([f"{ipo['company']} (Open until {ipo['close_date']})" for ipo in new_ipos])
            
            # Send system notification
            NotificationSystem.send_notification(notification_title, notification_message)
            
            # Show tray notification
            if self.tray_icon:
                self.tray_icon.showMessage(
                    notification_title, 
                    notification_message,
                    QSystemTrayIcon.MessageIcon.Information, 
                    10000  # Show for 10 seconds
                )

    def closeEvent(self, event):
        # Check if auto-check is enabled
        if self.auto_check.isChecked() and self.minimize_check.isChecked():
            event.ignore()
            self.hide()
            if self.tray_icon:
                self.tray_icon.showMessage(
                    "MeroShare Automation", 
                    "The application will continue running in the background.",
                    QSystemTrayIcon.MessageIcon.Information, 
                    3000
                )
        else:
            event.accept()


class BrowserThread(QThread):
    status_signal = pyqtSignal(bool, str)
    
    def __init__(self, dp, username, password):
        super().__init__()
        self.dp = dp
        self.username = username
        self.password = password
    
    def run(self):
        try:
            # Initialize Chrome options
            chrome_options = Options()
            chrome_options.add_argument("--headless")  # Run in headless mode
            
            # Initialize browser
            browser = webdriver.Chrome(service=ChromeService(ChromeDriverManager().install()), 
                                     options=chrome_options)
            
            # Navigate to login page
            browser.get("https://meroshare.cdsc.com.np/#/login")
            
            # Wait for page to load
            WebDriverWait(browser, 10).until(
                EC.presence_of_element_located((By.ID, "selectBranch"))
            )
            
            # Fill in login form
            # Select DP
            dp_dropdown = browser.find_element(By.ID, "selectBranch")
            dp_dropdown.click()
            dp_dropdown.send_keys(self.dp)
            time.sleep(1)  # Wait for dropdown options
            
            # Enter username
            username_input = browser.find_element(By.ID, "username")
            username_input.clear()
            username_input.send_keys(self.username)
            
            # Enter password
            password_input = browser.find_element(By.ID, "password")
            password_input.clear()
            password_input.send_keys(self.password)
            
            # Click login
            login_button = browser.find_element(By.XPATH, "//button[text()='Login']")
            login_button.click()
            
            # Wait for login success
            try:
                WebDriverWait(browser, 10).until(
                    EC.presence_of_element_located((By.XPATH, "//span[contains(text(), 'Dashboard')]"))
                )
                self.status_signal.emit(True, "Login successful")
            except:
                self.status_signal.emit(False, "Invalid credentials or login failed")
            
            # Clean up
            browser.quit()
            
        except Exception as e:
            self.status_signal.emit(False, str(e))


class IPOCheckerThread(QThread):
    status_signal = pyqtSignal(bool, str)
    ipo_signal = pyqtSignal(list)
    
    def __init__(self, dp, username, password):
        super().__init__()
        self.dp = dp
        self.username = username
        self.password = password
    
    def run(self):
        try:
            # Initialize Chrome options
            chrome_options = Options()
            chrome_options.add_argument("--headless")  # Run in headless mode
            
            # Initialize browser
            browser = webdriver.Chrome(service=ChromeService(ChromeDriverManager().install()), 
                                     options=chrome_options)
            
            # Navigate to login page
            browser.get("https://meroshare.cdsc.com.np/#/login")
            
            # Wait for page to load
            WebDriverWait(browser, 10).until(
                EC.presence_of_element_located((By.ID, "selectBranch"))
            )
            
            # Fill in login form
            # Select DP
            dp_dropdown = browser.find_element(By.ID, "selectBranch")
            dp_dropdown.click()
            dp_dropdown.send_keys(self.dp)
            time.sleep(1)  # Wait for dropdown options
            
            # Enter username
            username_input = browser.find_element(By.ID, "username")
            username_input.clear()
            username_input.send_keys(self.username)
            
            # Enter password
            password_input = browser.find_element(By.ID, "password")
            password_input.clear()
            password_input.send_keys(self.password)
            
            # Click login
            login_button = browser.find_element(By.XPATH, "//button[text()='Login']")
            login_button.click()
            
            # Wait for login success
            try:
                WebDriverWait(browser, 10).until(
                    EC.presence_of_element_located((By.XPATH, "//span[contains(text(), 'Dashboard')]"))
                )
            except:
                self.status_signal.emit(False, "Invalid credentials or login failed")
                browser.quit()
                return
            
            # Navigate to the IPO page
            browser.get("https://meroshare.cdsc.com.np/#/asba")
            
            # Wait for page to load
            WebDriverWait(browser, 10).until(
                EC.presence_of_element_located((By.XPATH, "//div[contains(@class, 'company-list')]"))
            )
            
            # Extract IPO data
            ipos = []
            
            # Find all IPO rows
            ipo_elements = browser.find_elements(By.XPATH, "//div[contains(@class, 'company-list')]//div[contains(@class, 'row')]")
            
            for element in ipo_elements:
                try:
                    company = element.find_element(By.XPATH, ".//div[contains(@class, 'company-name')]").text
                    dates = element.find_elements(By.XPATH, ".//div[contains(@class, 'text-center')]/span")
                    
                    if len(dates) >= 2:
                        open_date = dates[0].text
                        close_date = dates[1].text
                    else:
                        open_date = "N/A"
                        close_date = "N/A"
                    
                    # Check if Apply button is active
                    try:
                        apply_btn = element.find_element(By.XPATH, ".//button[contains(text(), 'Apply')]")
                        status = "Open for Application" if apply_btn.is_enabled() else "Closed"
                    except:
                        status = "Closed"
                    
                    ipos.append({
                        "company": company,
                        "open_date": open_date,
                        "close_date": close_date,
                        "status": status
                    })
                except Exception as e:
                    print(f"Error extracting IPO details: {e}")
            
            # Signal the IPO data
            self.ipo_signal.emit(ipos)
            self.status_signal.emit(True, "IPOs checked successfully")
            
            # Clean up
            browser.quit()
            
        except Exception as e:
            self.status_signal.emit(False, str(e))


def main():
    app = QApplication(sys.argv)
    
    # Set application name (used for notifications)
    app.setApplicationName("MeroShare Automation")
    
    window = MeroshareAutomation()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main() 