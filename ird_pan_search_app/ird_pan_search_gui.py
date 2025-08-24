import sys
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                            QHBoxLayout, QLabel, QLineEdit, QPushButton, QMessageBox, QGroupBox, QFormLayout, QCheckBox)
from PyQt6.QtGui import QPixmap
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
import json
import requests
import re # Import re for regex parsing of captcha
from notification_utils import NotificationSystem

# Removed PIL, io, base64 as they are no longer needed for text captcha

class IrdPanSearchApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("IRD PAN Search")
        self.setGeometry(100, 100, 600, 400)

        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.main_layout = QVBoxLayout()
        self.central_widget.setLayout(self.main_layout)

        self.setup_ui()
        self.browser = None

    def setup_ui(self):
        # PAN Search Group
        pan_group = QGroupBox("PAN Search")
        pan_layout = QFormLayout()

        self.pan_input = QLineEdit()
        pan_layout.addRow("PAN Number:", self.pan_input)

        self.captcha_question_label = QLabel("Captcha Question: ") # Renamed and initialized
        pan_layout.addRow(self.captcha_question_label)
        
        self.captcha_input = QLineEdit() # Corrected typo
        pan_layout.addRow("Enter Captcha:", self.captcha_input) # Corrected typo

        self.auto_solve_checkbox = QCheckBox("Auto Solve Captcha")
        self.auto_solve_checkbox.setChecked(True) # Default to auto-solve
        pan_layout.addRow("", self.auto_solve_checkbox)

        self.search_button = QPushButton("Search PAN")
        self.search_button.clicked.connect(self.start_pan_search)
        pan_layout.addRow("", self.search_button)

        pan_group.setLayout(pan_layout)
        self.main_layout.addWidget(pan_group)

        # Results display
        self.results_label = QLabel("Results will appear here.")
        self.results_label.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.main_layout.addWidget(self.results_label)

        self.main_layout.addStretch()

    def start_pan_search(self):
        pan_number = self.pan_input.text()
        manual_captcha_answer = self.captcha_input.text() # Corrected typo
        auto_solve = self.auto_solve_checkbox.isChecked()

        if not pan_number:
            QMessageBox.warning(self, "Error", "Please enter a PAN number.")
            return
        
        if not auto_solve and not manual_captcha_answer:
            QMessageBox.warning(self, "Error", "Please enter the Captcha answer or enable Auto Solve.")
            return

        self.search_button.setEnabled(False)
        self.search_button.setText("Searching...")

        self.search_thread = PanSearchThread(pan_number, manual_captcha_answer, auto_solve)
        self.search_thread.status_signal.connect(self.handle_search_status)
        self.search_thread.captcha_text_signal.connect(self.display_captcha_info) # Corrected typo
        self.search_thread.result_signal.connect(self.display_search_results)
        self.search_thread.start()

    def handle_search_status(self, success, message):
        if not success:
            QMessageBox.warning(self, "Error", f"Search failed: {message}")
        self.search_button.setEnabled(True)
        self.search_button.setText("Search PAN")

    def display_captcha_info(self, captcha_text): # Corrected typo
        # This will be called if auto-solve is OFF, so the user can see the question
        self.captcha_question_label.setText(f"Captcha Question: {captcha_text}")
        self.captcha_input.clear() # Corrected typo
        self.captcha_input.setFocus() # Corrected typo

    def display_search_results(self, results):
        if results.get("status") == "success":
            pan_details = results.get("panDetails", [{}])[0]
            registration_details = results.get("panRegistrationDetail", [{}])[0]
            business_details = results.get("businessDetail", [{}])[0]
            latest_tax_clearance = results.get("latestTaxClearance", {})

            detail_text = "<h2>PAN Details</h2>"
            for key, value in pan_details.items():
                detail_text += f"<b>{key.replace('_', ' ').title()}:</b> {value}<br/>"
            
            detail_text += "<h2>Registration Details</h2>"
            for key, value in registration_details.items():
                detail_text += f"<b>{key.replace('_', ' ').title()}:</b> {value}<br/>"
            
            if business_details.get("name") or business_details.get("pan"):
                detail_text += "<h2>Business Details</h2>"
                for key, value in business_details.items():
                    detail_text += f"<b>{key.replace('_', ' ').title()}:</b> {value}<br/>"
            
            if latest_tax_clearance:
                detail_text += "<h2>Latest Tax Clearance</h2>"
                for key, value in latest_tax_clearance.items():
                    detail_text += f"<b>{key.replace('_', ' ').title()}:</b> {value}<br/>"

            self.results_label.setText(detail_text)
        else:
            self.results_label.setText(f"Error: {results.get('message', 'Unknown error')}")

    def closeEvent(self, event):
        if self.browser:
            self.browser.quit()
        event.accept()

class PanSearchThread(QThread):
    status_signal = pyqtSignal(bool, str)
    captcha_text_signal = pyqtSignal(str) # Signal to send captcha text
    result_signal = pyqtSignal(dict)   # Signal to send search results

    def __init__(self, pan_number, manual_captcha_answer, auto_solve):
        super().__init__()
        self.pan_number = pan_number
        self.manual_captcha_answer = manual_captcha_answer
        self.auto_solve = auto_solve
        self.token = None

    def solve_captcha(self, captcha_text):
        # Expected format: "What is X+Y" or "What is X-Y" (adjust regex as needed)
        match = re.search(r"What is (\d+)([\+\-])(\d+)", captcha_text)
        if match:
            num1 = int(match.group(1))
            operator = match.group(2)
            num2 = int(match.group(3))
            
            if operator == '+':
                return str(num1 + num2)
            elif operator == '-':
                return str(num1 - num2)
        return None

    def run(self):
        browser = None 
        try:
            chrome_options = Options()
            # chrome_options.add_argument("--headless")  # Comment out for headful mode debugging
            chrome_options.add_argument("--log-level=3") 

            browser = webdriver.Chrome(service=ChromeService(ChromeDriverManager().install()), options=chrome_options)
            browser.get("https://ird.gov.np/pan-search")
            print("Navigated to PAN search page.")

            WebDriverWait(browser, 10).until(
                EC.presence_of_element_located((By.ID, "pan"))
            )
            print("PAN input element found.")
            
            # Extract captcha question text
            captcha_question_element = browser.find_element(By.XPATH, "//label[contains(@class, 'control-label') and contains(text(), 'What is')]")
            captcha_text = captcha_question_element.text.strip()
            print(f"Extracted Captcha Question: {captcha_text}")

            captcha_to_submit = None
            if self.auto_solve:
                captcha_to_submit = self.solve_captcha(captcha_text)
                if captcha_to_submit is None:
                    self.status_signal.emit(False, "Failed to auto-solve captcha.")
                    print("Failed to auto-solve captcha.")
                    return
                else:
                    self.captcha_text_signal.emit(f"Captcha Auto-Solved: {captcha_to_submit}")
                    print(f"Captcha Auto-Solved: {captcha_to_submit}")
            else:
                self.captcha_text_signal.emit(captcha_text) # Emit for manual entry
                captcha_to_submit = self.manual_captcha_answer
                print(f"Manual Captcha Answer: {captcha_to_submit}")
            
            # Fill PAN and Captcha and submit form using Selenium
            pan_input_element = browser.find_element(By.ID, "pan")
            pan_input_element.clear()
            pan_input_element.send_keys(self.pan_number)
            print(f"Entered PAN number: {self.pan_number}")

            captch_input_element = browser.find_element(By.ID, "captcha")
            captch_input_element.clear()
            captch_input_element.send_keys(captcha_to_submit)
            print(f"Entered Captcha: {captcha_to_submit}")

            search_button = browser.find_element(By.XPATH, "//button[text()='Search']")
            search_button.click()
            print("Clicked search button.")

            # Wait for results to load (assuming results appear in a table with ID 'datatable1')
            WebDriverWait(browser, 10).until(
                EC.presence_of_element_located((By.ID, "datatable1"))
            )
            print("Results table found.")

            # Save page source for debugging
            with open("debug_page_source.html", "w", encoding="utf-8") as f:
                f.write(browser.page_source)
            print("Page source saved to debug_page_source.html")

            # Extract data from the HTML table
            results = {"status": "success", "panRegistrationDetail": [{}], "businessDetail": [{}], "panDetails": [{}],"latestTaxClearance": {}}
            
            pan_details_dict = {}
            registration_details_dict = {}
            latest_tax_clearance_dict = {}

            # Extract PAN Details, Registration Details and Latest Tax Clearance
            pan_details_table = browser.find_element(By.XPATH, "//table[@id='datatable1']")
            rows = pan_details_table.find_elements(By.XPATH, ".//tr")
            current_section = None
            for row in rows:
                # Check for section headers (th elements)
                th_elements = row.find_elements(By.TAG_NAME, "th")
                if th_elements and len(th_elements) == 1 and th_elements[0].get_attribute("colspan") == "3":
                    section_title = th_elements[0].text.strip()
                    if "PAN Details" in section_title:
                        current_section = "panDetails"
                    elif "Registration Details" in section_title:
                        current_section = "panRegistrationDetail"
                    elif "Latest Tax Clearance" in section_title:
                        current_section = "latestTaxClearance"
                else:
                    # Check for data rows (td elements)
                    cells = row.find_elements(By.TAG_NAME, "td")
                    if len(cells) >= 2 and current_section:
                        key = cells[0].text.strip().replace(" ", "_").lower()
                        value = cells[1].text.strip()

                        if current_section == "panDetails":
                            pan_details_dict[key] = value
                        elif current_section == "panRegistrationDetail":
                            registration_details_dict[key] = value
                        elif current_section == "latestTaxClearance":
                            latest_tax_clearance_dict[key] = value

            results["panDetails"][0] = pan_details_dict
            results["panRegistrationDetail"][0] = registration_details_dict
            results["latestTaxClearance"] = latest_tax_clearance_dict # Assign to a new key
            results["businessDetail"][0]["name"] = pan_details_dict.get("name", "N/A") # Assuming 'Name' is business name
            results["businessDetail"][0]["pan"] = pan_details_dict.get("pan", "N/A") # Assuming 'PAN' is also relevant for business

            print("Extracted Results:", json.dumps(results, indent=4)) # Add this line for debugging

            self.result_signal.emit(results)
            self.status_signal.emit(True, "Search completed successfully")

        except Exception as e:
            self.status_signal.emit(False, str(e))
        finally:
            if browser:
                browser.quit()

def main():
    app = QApplication(sys.argv)
    app.setApplicationName("IRD PAN Search")
    window = IrdPanSearchApp()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()