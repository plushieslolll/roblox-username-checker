# Plush · Roblox Username Checker

Check a batch of possible Roblox signup names from your desktop. Paste a list, import a UTF-8 text file or generate ten suggestions. No Roblox login, cookies or API keys required.

## Start

Install Python 3.10+ with Tkinter. On Windows, extract the ZIP and double-click **Start.bat**. On Linux or macOS, run `python3 checker.py` in the extracted folder. On Debian or Ubuntu the Tkinter package is python3-tk.

## Check a list

1. Separate names with spaces, commas or newlines. Duplicates are removed case-insensitively.
2. Click **Check names**. Local format checks run before network validation. Allow about 3–4 minutes per 100 valid candidates, plus network time.
3. **Stop** lets the current request finish. **Save available** exports passing names. **Save unchecked** exports remaining candidates including uncertain results. Clear the input and import that file later to resume.

Each eligible name goes to Roblox's signup validation endpoint with a fixed example birthday (2000-01-01). No personal birthday is requested. The app waits two seconds between requests and stops on rate limits, connection errors or unrecognized responses. Use only where permitted by Roblox.

Available means the name passed validation at that moment. It does not reserve the name or guarantee signup. Filtering can vary by age and the endpoint may change. This independent project is unaffiliated with Roblox.

## Tests

Run `python -m unittest` for offline tests using simulated responses.
