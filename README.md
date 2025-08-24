# MeroShare Automation

A desktop application to automate interactions with MeroShare, specifically designed to help check for available IPOs automatically.

## Features

- Automatically check for new IPOs on MeroShare
- Set up automated checks at regular intervals
- Save your login credentials securely
- View a list of available IPOs with their details

## Installation

1. Make sure you have Python 3.8+ installed on your system
2. Install the required dependencies:

```bash
pip install -r requirements.txt
```

3. Download and install Chrome browser if you don't have it already
   (The app uses Chrome for web automation)

## Usage

1. Run the application:

```bash
python meroshare_automation.py
```

2. On the Login tab:
   - Enter your Depository Participant (DP)
   - Enter your MeroShare username
   - Enter your MeroShare password
   - Click "Test Login" to verify your credentials
   - Check "Remember credentials" to save for next time

3. On the IPO Checker tab:
   - Click "Check IPOs Now" to manually check for IPOs
   - Enable "Auto check every" to automatically check at regular intervals
   - Select your preferred check interval (5 minutes, 15 minutes, etc.)

## Notes

- The app saves credentials locally in your user directory (not sent anywhere)
- The web automation runs in the background (headless mode)
- A system tray notification will appear when new IPOs are found

## Requirements

- Python 3.8+
- Chrome Browser
- Internet connection

## License

MIT License 