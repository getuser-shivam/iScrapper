import sys
import os
import time
import webbrowser
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox, Menu
from threading import Thread, Event
import json
from pathlib import Path

class NotificationSystem:
    @staticmethod
    def show_notification(title, message):
        """Show a notification using tkinter toplevel window"""
        notification = tk.Toplevel()
        notification.title(title)
        notification.geometry("300x150+1000+50")  # Position on screen
        notification.attributes("-topmost", True)
        
        # Add content
        ttk.Label(notification, text=title, font=("Arial", 12, "bold")).pack(pady=10)
        ttk.Label(notification, text=message, wraplength=280).pack(pady=10)
        
        # Add close button
        ttk.Button(notification, text="Close", command=notification.destroy).pack(pady=10)
        
        # Auto-close after 10 seconds
        notification.after(10000, notification.destroy)


class AutoCheckThread(Thread):
    def __init__(self, interval_minutes, check_function):
        super().__init__()
        self.interval_minutes = interval_minutes
        self.check_function = check_function
        self.stop_event = Event()
        self.daemon = True
    
    def run(self):
        while not self.stop_event.is_set():
            self.check_function()
            # Sleep for the interval, but check for stop event every second
            for _ in range(self.interval_minutes * 60):
                if self.stop_event.is_set():
                    break
                time.sleep(1)
    
    def stop(self):
        self.stop_event.set()


class MeroshareHelper:
    def __init__(self, root):
        self.root = root
        self.root.title("MeroShare Helper")
        self.root.geometry("800x600")
        
        # Create notebook (tabs)
        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Create main tabs
        self.login_tab = ttk.Frame(self.notebook)
        self.reminder_tab = ttk.Frame(self.notebook)
        
        # Add tabs to notebook
        self.notebook.add(self.login_tab, text="Credentials")
        self.notebook.add(self.reminder_tab, text="IPO Reminders")
        
        # Setup each tab
        self.setup_login_tab()
        self.setup_reminder_tab()
        
        # Load saved credentials if any
        self.load_credentials()
        
        # Auto check thread
        self.auto_check_thread = None
        
        # Intercept window close event
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        
        # Is running in background flag
        self.running_in_background = False
    
    def setup_login_tab(self):
        # Login form frame
        login_frame = ttk.LabelFrame(self.login_tab, text="Login Credentials")
        login_frame.pack(fill=tk.X, padx=20, pady=20)
        
        # DP field
        ttk.Label(login_frame, text="Depository Participant:").grid(row=0, column=0, sticky=tk.W, padx=5, pady=5)
        self.dp_var = tk.StringVar()
        self.dp_entry = ttk.Entry(login_frame, textvariable=self.dp_var, width=40)
        self.dp_entry.grid(row=0, column=1, sticky=tk.W, padx=5, pady=5)
        
        # Username field
        ttk.Label(login_frame, text="Username:").grid(row=1, column=0, sticky=tk.W, padx=5, pady=5)
        self.username_var = tk.StringVar()
        self.username_entry = ttk.Entry(login_frame, textvariable=self.username_var, width=40)
        self.username_entry.grid(row=1, column=1, sticky=tk.W, padx=5, pady=5)
        
        # Password field
        ttk.Label(login_frame, text="Password:").grid(row=2, column=0, sticky=tk.W, padx=5, pady=5)
        self.password_var = tk.StringVar()
        self.password_entry = ttk.Entry(login_frame, textvariable=self.password_var, width=40, show="*")
        self.password_entry.grid(row=2, column=1, sticky=tk.W, padx=5, pady=5)
        
        # Remember me
        self.remember_var = tk.BooleanVar()
        remember_check = ttk.Checkbutton(login_frame, text="Remember credentials", variable=self.remember_var)
        remember_check.grid(row=3, column=1, sticky=tk.W, padx=5, pady=5)
        
        # Buttons
        button_frame = ttk.Frame(login_frame)
        button_frame.grid(row=4, column=0, columnspan=2, pady=10)
        
        self.open_browser_btn = ttk.Button(button_frame, text="Open MeroShare in Browser", command=self.open_browser)
        self.open_browser_btn.pack(side=tk.LEFT, padx=5)
        
        self.save_btn = ttk.Button(button_frame, text="Save", command=self.save_credentials)
        self.save_btn.pack(side=tk.LEFT, padx=5)
        
        # Copy credentials button
        self.copy_btn = ttk.Button(button_frame, text="Copy to Clipboard", command=self.copy_credentials)
        self.copy_btn.pack(side=tk.LEFT, padx=5)
        
        # Add multiple credentials feature
        multiple_creds_frame = ttk.LabelFrame(self.login_tab, text="Stored Credentials")
        multiple_creds_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        # Treeview for credentials
        columns = ('dp', 'username')
        self.creds_tree = ttk.Treeview(multiple_creds_frame, columns=columns, show='headings')
        self.creds_tree.heading('dp', text='Depository Participant')
        self.creds_tree.heading('username', text='Username')
        self.creds_tree.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Button frame for credential actions
        cred_actions_frame = ttk.Frame(multiple_creds_frame)
        cred_actions_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Button(cred_actions_frame, text="Load Selected", 
                   command=self.load_selected_credential).pack(side=tk.LEFT, padx=5)
        ttk.Button(cred_actions_frame, text="Delete Selected", 
                   command=self.delete_selected_credential).pack(side=tk.LEFT, padx=5)
        ttk.Button(cred_actions_frame, text="Open with Selected", 
                   command=lambda: self.open_browser_with_selected()).pack(side=tk.LEFT, padx=5)
        
        # Add your credentials immediately
        add_creds_frame = ttk.LabelFrame(self.login_tab, text="Add Your Credentials")
        add_creds_frame.pack(fill=tk.X, padx=20, pady=20)
        
        add_creds_text = "Enter your credentials above and save them. You provided these credentials:\n\n"
        add_creds_text += "1. NABIL INVESTMENT BANKING LTD. (10400) - 01296779\n"
        add_creds_text += "2. User: 01417456\n"
        add_creds_text += "3. User: 01605179\n"
        add_creds_text += "4. User: 01528134\n\n"
        add_creds_text += "Password for all: Shareplus_00#"
        
        ttk.Label(add_creds_frame, text=add_creds_text, wraplength=700).pack(padx=10, pady=10)
    
    def setup_reminder_tab(self):
        # Control panel frame
        control_frame = ttk.Frame(self.reminder_tab)
        control_frame.pack(fill=tk.X, padx=10, pady=10)
        
        # Open IPO page button
        self.open_ipo_btn = ttk.Button(control_frame, text="Open IPO Page in Browser", 
                                       command=lambda: self.open_browser(url="https://meroshare.cdsc.com.np/#/asba"))
        self.open_ipo_btn.pack(side=tk.LEFT, padx=5)
        
        # Auto reminder
        self.auto_reminder_var = tk.BooleanVar()
        auto_reminder = ttk.Checkbutton(control_frame, text="Remind me every", 
                                       variable=self.auto_reminder_var, command=self.toggle_auto_reminder)
        auto_reminder.pack(side=tk.LEFT, padx=5)
        
        # Check interval
        self.interval_var = tk.StringVar(value="24 hours")
        interval_combo = ttk.Combobox(control_frame, textvariable=self.interval_var, width=10,
                                    values=["1 hour", "2 hours", "4 hours", "8 hours", "12 hours", "24 hours"])
        interval_combo.pack(side=tk.LEFT, padx=5)
        
        # Run in background
        self.minimize_var = tk.BooleanVar(value=True)
        minimize_check = ttk.Checkbutton(control_frame, text="Minimize when running", 
                                       variable=self.minimize_var)
        minimize_check.pack(side=tk.LEFT, padx=5)
        
        # Schedule Frame
        schedule_frame = ttk.LabelFrame(self.reminder_tab, text="Reminder Schedule")
        schedule_frame.pack(fill=tk.X, padx=20, pady=20)
        
        # Next reminder time display
        self.next_reminder_var = tk.StringVar(value="No reminder scheduled")
        ttk.Label(schedule_frame, text="Next reminder:").grid(row=0, column=0, sticky=tk.W, padx=5, pady=5)
        ttk.Label(schedule_frame, textvariable=self.next_reminder_var).grid(row=0, column=1, sticky=tk.W, padx=5, pady=5)
        
        # Last checked display
        self.last_checked_var = tk.StringVar(value="Never checked")
        ttk.Label(schedule_frame, text="Last checked:").grid(row=1, column=0, sticky=tk.W, padx=5, pady=5)
        ttk.Label(schedule_frame, textvariable=self.last_checked_var).grid(row=1, column=1, sticky=tk.W, padx=5, pady=5)
        
        # Instructions frame
        instructions_frame = ttk.LabelFrame(self.reminder_tab, text="Instructions")
        instructions_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        instructions_text = """
        How to check for IPOs manually:
        
        1. Click "Open IPO Page in Browser" to go to the MeroShare IPO page
        2. Log in using your credentials
           - Copy your credentials using the "Copy to Clipboard" button
           - Paste them into the MeroShare login page
        3. Check for available IPOs
        4. Set reminders to remind you to check regularly
        
        Note: Due to security measures on the MeroShare website, automatic checking isn't possible.
        This helper manages your credentials and reminds you to check manually.
        """
        
        ttk.Label(instructions_frame, text=instructions_text, wraplength=700, justify=tk.LEFT).pack(padx=10, pady=10, fill=tk.BOTH)
    
    def load_credentials(self):
        # Try to load saved credentials
        credentials_file = Path("meroshare_credentials.json")
        
        if credentials_file.exists():
            try:
                with open(credentials_file, "r") as f:
                    data = json.load(f)
                    
                    # Check if it's a list or a single credential
                    if isinstance(data, list):
                        # It's a list of credentials
                        self.update_credentials_list(data)
                        
                        # If there are credentials, load the first one
                        if data:
                            self.dp_var.set(data[0].get("dp", ""))
                            self.username_var.set(data[0].get("username", ""))
                            self.password_var.set(data[0].get("password", ""))
                            self.remember_var.set(True)
                    else:
                        # It's a single credential (old format)
                        self.dp_var.set(data.get("dp", ""))
                        self.username_var.set(data.get("username", ""))
                        self.password_var.set(data.get("password", ""))
                        self.remember_var.set(True)
                        
                        # Convert to list format
                        self.update_credentials_list([data])
            except Exception as e:
                print(f"Error loading credentials: {e}")
    
    def update_credentials_list(self, credentials_list):
        # Clear the treeview
        for item in self.creds_tree.get_children():
            self.creds_tree.delete(item)
        
        # Add each credential to the treeview
        for i, cred in enumerate(credentials_list):
            self.creds_tree.insert('', tk.END, values=(cred.get("dp", ""), cred.get("username", "")), 
                                  iid=str(i))
    
    def load_selected_credential(self):
        selected = self.creds_tree.selection()
        if not selected:
            messagebox.showwarning("No Selection", "Please select a credential to load.")
            return
        
        # Get the selected index
        index = int(selected[0])
        
        # Load the corresponding credential
        credentials_file = Path("meroshare_credentials.json")
        if credentials_file.exists():
            try:
                with open(credentials_file, "r") as f:
                    data = json.load(f)
                    
                    if isinstance(data, list) and len(data) > index:
                        self.dp_var.set(data[index].get("dp", ""))
                        self.username_var.set(data[index].get("username", ""))
                        self.password_var.set(data[index].get("password", ""))
                        self.remember_var.set(True)
            except Exception as e:
                print(f"Error loading selected credential: {e}")
    
    def delete_selected_credential(self):
        selected = self.creds_tree.selection()
        if not selected:
            messagebox.showwarning("No Selection", "Please select a credential to delete.")
            return
        
        # Get the selected index
        index = int(selected[0])
        
        # Load all credentials
        credentials_file = Path("meroshare_credentials.json")
        if credentials_file.exists():
            try:
                with open(credentials_file, "r") as f:
                    data = json.load(f)
                    
                if isinstance(data, list) and len(data) > index:
                    # Remove the selected credential
                    del data[index]
                    
                    # Save the updated list
                    with open(credentials_file, "w") as f:
                        json.dump(data, f)
                    
                    # Update the UI
                    self.update_credentials_list(data)
                    messagebox.showinfo("Success", "Credential deleted successfully.")
            except Exception as e:
                print(f"Error deleting credential: {e}")
    
    def save_credentials(self):
        dp = self.dp_var.get()
        username = self.username_var.get()
        password = self.password_var.get()
        
        if not dp or not username or not password:
            messagebox.showwarning("Error", "Please fill in all fields")
            return
        
        if self.remember_var.get():
            credential = {
                "dp": dp,
                "username": username,
                "password": password
            }
            
            # Check if credentials file exists
            credentials_file = Path("meroshare_credentials.json")
            if credentials_file.exists():
                try:
                    with open(credentials_file, "r") as f:
                        data = json.load(f)
                        
                    # Make sure data is a list
                    if not isinstance(data, list):
                        data = [data]
                    
                    # Check if this credential already exists (by username)
                    exists = False
                    for i, cred in enumerate(data):
                        if cred.get("username") == username:
                            data[i] = credential
                            exists = True
                            break
                    
                    # If it doesn't exist, append it
                    if not exists:
                        data.append(credential)
                except Exception:
                    data = [credential]
            else:
                data = [credential]
            
            try:
                with open(credentials_file, "w") as f:
                    json.dump(data, f)
                messagebox.showinfo("Success", "Credentials saved successfully")
                
                # Update the credentials list
                self.update_credentials_list(data)
            except Exception as e:
                messagebox.showwarning("Error", f"Failed to save credentials: {e}")
        else:
            # If remember is unchecked, don't save anything
            pass
    
    def open_browser(self, url="https://meroshare.cdsc.com.np/#/login"):
        """Open the MeroShare website in the default browser"""
        webbrowser.open(url)
        # Update last checked time
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.last_checked_var.set(f"{now}")
    
    def copy_credentials(self):
        """Copy the current credentials to clipboard"""
        dp = self.dp_var.get()
        username = self.username_var.get()
        password = self.password_var.get()
        
        if not dp or not username or not password:
            messagebox.showwarning("Error", "Please fill in all fields")
            return
        
        # Create formatted text
        text = f"DP: {dp}\nUsername: {username}\nPassword: {password}"
        
        # Copy to clipboard
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        
        messagebox.showinfo("Copied", "Credentials copied to clipboard!")
    
    def open_browser_with_selected(self):
        """Open browser after loading the selected credential"""
        selected = self.creds_tree.selection()
        if not selected:
            messagebox.showwarning("No Selection", "Please select a credential first.")
            return
        
        self.load_selected_credential()
        self.copy_credentials()
        self.open_browser()
    
    def toggle_auto_reminder(self):
        if self.auto_reminder_var.get():
            # Get the interval in minutes
            interval_text = self.interval_var.get()
            if "hour" in interval_text:
                # Convert hours to minutes
                hours = int(interval_text.split()[0])
                interval_mins = hours * 60
            else:
                interval_mins = int(interval_text.split()[0])
            
            # Start the auto-reminder thread
            if self.auto_check_thread:
                self.auto_check_thread.stop()
            
            self.auto_check_thread = AutoCheckThread(interval_mins, self.show_reminder)
            self.auto_check_thread.start()
            
            # Update next reminder time
            next_time = datetime.now()
            next_time = next_time.replace(second=0, microsecond=0)
            next_time = next_time.replace(minute=next_time.minute + interval_mins)
            self.next_reminder_var.set(next_time.strftime("%Y-%m-%d %H:%M"))
            
            # Minimize to tray if option selected
            if self.minimize_var.get():
                self.root.iconify()
                # Show notification
                self.running_in_background = True
                NotificationSystem.show_notification(
                    "MeroShare Helper", 
                    f"Reminder set for every {interval_text}.\nThe app will run in the background."
                )
        else:
            # Stop the auto-reminder thread if it exists
            if self.auto_check_thread:
                self.auto_check_thread.stop()
                self.auto_check_thread = None
            
            # Update next reminder time
            self.next_reminder_var.set("No reminder scheduled")
    
    def show_reminder(self):
        """Show a reminder to check for IPOs"""
        # Update next reminder time
        if self.auto_reminder_var.get():
            interval_text = self.interval_var.get()
            if "hour" in interval_text:
                hours = int(interval_text.split()[0])
                interval_mins = hours * 60
            else:
                interval_mins = int(interval_text.split()[0])
            
            next_time = datetime.now()
            next_time = next_time.replace(second=0, microsecond=0)
            next_time = next_time.replace(minute=next_time.minute + interval_mins)
            self.next_reminder_var.set(next_time.strftime("%Y-%m-%d %H:%M"))
        
        # Show notification
        NotificationSystem.show_notification(
            "IPO Check Reminder", 
            "It's time to check for available IPOs on MeroShare.\n\nClick 'Open IPO Page in Browser' to check now."
        )
    
    def on_close(self):
        if self.auto_reminder_var.get() and self.minimize_var.get():
            # Just minimize instead of closing
            self.root.iconify()
            if not self.running_in_background:
                NotificationSystem.show_notification(
                    "MeroShare Helper", 
                    "The application will continue running in the background to provide reminders."
                )
                self.running_in_background = True
        else:
            # Stop any running threads
            if self.auto_check_thread:
                self.auto_check_thread.stop()
            # Destroy the window and exit
            self.root.destroy()


def add_default_credentials():
    """Add the default credentials provided by the user"""
    credentials = [
        {
            "dp": "NABIL INVESTMENT BANKING LTD. (10400)",
            "username": "01296779",
            "password": "Shareplus_00#"
        },
        {
            "dp": "NABIL INVESTMENT BANKING LTD. (10400)",
            "username": "01417456",
            "password": "Shareplus_00#"
        },
        {
            "dp": "NABIL INVESTMENT BANKING LTD. (10400)",
            "username": "01605179",
            "password": "Shareplus_00#"
        },
        {
            "dp": "NABIL INVESTMENT BANKING LTD. (10400)",
            "username": "01528134",
            "password": "Shareplus_00#"
        }
    ]
    
    # Save to file
    credentials_file = Path("meroshare_credentials.json")
    if not credentials_file.exists():
        with open(credentials_file, "w") as f:
            json.dump(credentials, f)
        print("Default credentials added")


def main():
    # Add default credentials if not already present
    add_default_credentials()
    
    # Create the main application
    root = tk.Tk()
    app = MeroshareHelper(root)
    root.mainloop()


if __name__ == "__main__":
    main() 