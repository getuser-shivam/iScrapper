import os
import platform
import sys
import subprocess
from PyQt6.QtWidgets import QSystemTrayIcon
from PyQt6.QtGui import QIcon

class NotificationSystem:
    @staticmethod
    def send_notification(title, message, icon_path=None):
        """
        Send a system notification based on the operating system
        """
        # Default icon if none provided
        if icon_path is None or not os.path.exists(icon_path):
            # Use a default icon
            icon_path = ""
        
        # Determine the OS and send notification accordingly
        if platform.system() == "Windows":
            NotificationSystem._send_windows_notification(title, message, icon_path)
        elif platform.system() == "Darwin":  # macOS
            NotificationSystem._send_mac_notification(title, message)
        elif platform.system() == "Linux":
            NotificationSystem._send_linux_notification(title, message, icon_path)
    
    @staticmethod
    def _send_windows_notification(title, message, icon_path):
        """Windows notification using PowerShell"""
        try:
            # Use PowerShell to send a Windows notification
            powershell_cmd = f'''
            [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null
            $template = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
            $toastXml = [xml]$template.GetXml()
            $toastXml.GetElementsByTagName("text")[0].AppendChild($toastXml.CreateTextNode("{title}")) > $null
            $toastXml.GetElementsByTagName("text")[1].AppendChild($toastXml.CreateTextNode("{message}")) > $null
            $toast = [Windows.UI.Notifications.ToastNotification]::new($toastXml)
            [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("MeroShare Automation").Show($toast)
            '''
            subprocess.Popen(["powershell", "-Command", powershell_cmd], 
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=True)
        except Exception as e:
            print(f"Failed to send Windows notification: {e}")

    @staticmethod
    def _send_mac_notification(title, message):
        """macOS notification using osascript"""
        try:
            apple_script = f'display notification "{message}" with title "{title}"'
            subprocess.run(["osascript", "-e", apple_script])
        except Exception as e:
            print(f"Failed to send macOS notification: {e}")

    @staticmethod
    def _send_linux_notification(title, message, icon_path):
        """Linux notification using notify-send"""
        try:
            subprocess.run(["notify-send", title, message, "-i", icon_path if icon_path else "dialog-information"])
        except Exception as e:
            print(f"Failed to send Linux notification: {e}")

    @staticmethod
    def setup_system_tray(app, main_window, icon_path=None):
        """Set up system tray icon and menu"""
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return None
        
        tray_icon = QSystemTrayIcon(main_window)
        
        # Set icon
        if icon_path and os.path.exists(icon_path):
            tray_icon.setIcon(QIcon(icon_path))
        else:
            # Use a default app icon if available
            tray_icon.setIcon(QIcon.fromTheme("dialog-information"))
        
        # Set tooltip
        tray_icon.setToolTip("MeroShare Automation")
        
        # Make it visible
        tray_icon.show()
        
        return tray_icon 