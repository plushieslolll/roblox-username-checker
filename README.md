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

## Short-name presets

Click a preset to immediately check the next 100 candidates (or fewer at the end). Click again after it stops to continue. Only start a batch you intend to check. A full 4C pass would take over 41 days even without network overhead. The app never loops batches automatically.

| Button | Candidates | Count |
| --- | --- | ---: |
| 3L | Three letters | 17,576 |
| 4L | Four letters | 456,976 |
| 3C | Three characters | 47,952 |
| 4C | Four characters | 1,772,928 |
| OG | Curated single words | 146 |

C includes lowercase English letters, digits and optionally one interior underscore. L names also appear in C. Each preset has its own counter. No case variants. OG is a fixed starter list. Import your own TXT for more words.

Progress is saved in `.plush-name-progress.json` in your home folder every ten results and at batch end. Use one window at a time. Reset presets clears all five counters. Unknown results stay pending. Save unchecked exports only the current batch. Save available exports hits across this session. Save before closing.

## Automatic saving in 1.2

The app appends each available result to Plush-Available.txt in your home folder. Use **Autosave info** to see its full path. The file is local plain text and persists after closing. Results are deduplicated across sessions and can become stale. Delete it with the app closed to clear the history.

Local format errors skip the network wait. Online checks keep their original pacing and stop on errors. Preset batches still require a click to continue.
