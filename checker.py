"""Plush Name Check. Check candidate Roblox signup names from a local list."""
import json
import string
from pathlib import Path
import time
from http.client import HTTPException
import re
import secrets
import threading
from queue import Empty, Queue
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

ENDPOINT = "https://auth.roblox.com/v1/usernames/validate?"
DELAY = 2


LETTERS = string.ascii_lowercase
CHARS = LETTERS + string.digits
WORDS = tuple(dict.fromkeys("""
ace air angel apple aqua arch ash atlas aura autumn axe axis
baby bear bee berry bird black blade blaze bloom blue bolt bone breeze bunny
cake calm candy cat chaos charm cherry chill cloud clover cocoa comet coral cosmo crown crystal
dawn day dream drop dusk dust echo ember envy fairy fang fern fire flame flash flower fox frost
ghost glow gold grape green halo haze heart honey hope ice ink jade joy king kitten koi lake leaf
light lime love lucky luna magic mango mars mint mist moon moss night nova ocean olive onyx orbit
panda peach pearl petal pink pixel plush polar pop prince pulse rain raven red river rose ruby
sage sand sea shadow shine sky sleep snow solar soul spark star storm sugar summer sun sweet
tea tiger toast tree velvet violet void wave wind winter wish wolf world zen zero
""".split()))
SIZES = {"3L": 26**3, "4L": 26**4, "3C": 36**3 + 36**2,
         "4C": 36**4 + 2 * 36**3, "OG": len(WORDS)}
BATCH = 100
STATE = Path.home() / ".plush-name-progress.json"


def name_at(mode, index):
    if not 0 <= index < SIZES[mode]:
        raise IndexError(index)
    if mode == "OG":
        return WORDS[index]
    alphabet = LETTERS if mode.endswith("L") else CHARS
    length = int(mode[0])
    base = len(alphabet)
    position = None
    if index >= base**length:
        length -= 1
        position, index = divmod(index - base**(length + 1), base**length)
    chars = []
    for _ in range(length):
        index, digit = divmod(index, base)
        chars.append(alphabet[digit])
    chars.reverse()
    if position is not None:
        chars.insert(position + 1, "_")
    return "".join(chars)


def read_progress():
    try:
        data = json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in data.items() if k in SIZES and type(v) is int
            and 0 <= v <= SIZES[k]} if isinstance(data, dict) else {}


def candidates(text):
    unique = {}
    for name in re.split(r"[\s,]+", text.strip()):
        if name:
            unique.setdefault(name.casefold(), name)
    return list(unique.values())


def local_error(name):
    if not re.fullmatch(r"[A-Za-z0-9_]{3,20}", name):
        return "Invalid", "Use 3–20 letters, digits or underscores"
    if name.startswith("_") or name.endswith("_") or name.count("_") > 1:
        return "Invalid", "Use at most one interior underscore"
    return None


def validate(name):
    error = local_error(name)
    if error:
        return error
    query = urlencode({"request.username": name, "request.context": "Signup",
                       "request.birthday": "2000-01-01"})
    try:
        with urlopen(ENDPOINT + query, timeout=10) as response:
            data = json.load(response)
        code = data.get("code") if isinstance(data, dict) else None
        if type(code) is int and code == 0:
            return "Available", "Passed signup validation"
        if type(code) is int and code in (1, 2, 3, 4, 5, 6):
            return "Unavailable", "Did not pass signup validation"
        return "Unknown", "Unexpected reply"
    except HTTPError as error:
        error.close()
        if error.code == 429:
            return "Unknown", "Rate limited. Try later"
        return "Unknown", f"HTTP {error.code}"
    except (OSError, ValueError, EOFError, HTTPException):
        return "Unknown", "Connection or response error"


def run_batch(names, stop, send, history=None):
    last = 0
    for name in names:
        if stop.is_set():
            return
        if history is not None and name.casefold() in history:
            send((name, "Skipped", "Previously checked"))
            continue
        invalid = local_error(name)
        if invalid:
            send((name, *invalid))
            continue
        if stop.wait(max(0, last + DELAY - time.monotonic())):
            return
        state, detail = validate(name)
        saved = send((name, state, detail))
        if history is not None and state in ("Available", "Unavailable") and saved is not False:
            remember(name, history)
        if state == "Unknown":
            return
        if state != "Invalid":
            last = time.monotonic()


AUTOSAVE = Path.home() / "Plush-Available.txt"


HISTORY = Path.home() / ".plush-checked.txt"


def read_history():
    try:
        with HISTORY.open(encoding="ascii") as stream:
            return {line.strip().casefold() for line in stream if line.strip()}
    except FileNotFoundError:
        return set()


def remember(name, history):
    key = name.casefold()
    with HISTORY.open("a", encoding="ascii") as stream:
        stream.write(key + "\n")
    history.add(key)


def saved_names():
    try:
        return {line.casefold() for line in AUTOSAVE.read_text(encoding="utf-8").splitlines()}
    except FileNotFoundError:
        return set()


def autosave(name, seen):
    if name.casefold() not in seen:
        with AUTOSAVE.open("a", encoding="utf-8") as output:
            output.write(name + "\n")
        seen.add(name.casefold())



# Conservative ASCII presets for brainstorming, not signup policies.
RULES = {
    "Discord": r"(?!.*\.\.)[a-z0-9_.]{2,32}",
    "GitHub": r"(?!-)(?!.*--)[a-zA-Z0-9-]{1,39}(?<!-)",
    "Instagram": r"(?!\.)(?!.*\.\.)[a-zA-Z0-9_.]{1,30}(?<!\.)",
    "X": r"[a-zA-Z0-9_]{5,15}",
    "Twitch": r"[a-zA-Z0-9_]{4,25}",
    "TikTok": r"[a-zA-Z0-9_.]{2,24}(?<!\.)",
    "YouTube": r"[a-zA-Z0-9][a-zA-Z0-9_.-]{1,28}[a-zA-Z0-9]",
    "Reddit": r"[a-zA-Z0-9_-]{3,20}",
    "Roblox": r"(?!_)(?!.*_.*_)[a-zA-Z0-9_]{3,20}(?<!_)",
}
PATTERNS = {key: re.compile(value) for key, value in RULES.items()}


def matches(name):
    return [key for key, expr in PATTERNS.items() if expr.fullmatch(name)]


def suggestions(word):
    word = word.strip().lower() or secrets.choice(WORDS)
    if not re.fullmatch("[a-z]{1,9}", word):
        raise ValueError("Enter one word with 1–9 English letters.")
    stem = word[:-1] if word.endswith("e") and len(word) > 2 and not word.endswith("ee") else word
    endings = ["verse", "core", "wave", "bloom", "byte", "dream", "vault", "coded",
               "haven", "nova", "mode", "glow", "scape", "veil", "drift", "craft",
               "pulse", "haven", "pixel", "lab", "shift", "dust", "loop", "club"]
    pool = [word + end for end in dict.fromkeys(endings)]
    pool += [prefix + word for prefix in ("hey", "its", "only", "astro", "lunar", "neon")]
    pool += [stem + end for end in ("ist", "ology", "iverse", "ium", "ifyme")]
    return [stem + "ify", stem + "ification"] + secrets.SystemRandom().sample(pool, 8)


def main():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
    from pathlib import Path

    root = tk.Tk()
    root.title("Plush • Roblox Username Checker")
    root.geometry("760x740")
    root.minsize(620, 680)
    bg, panel, pink, mint, fg = "#121321", "#22263b", "#ffb5d5", "#85f3d4", "#eef0ff"
    root.configure(bg=bg, padx=24, pady=18)
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure("Treeview", background=panel, fieldbackground=panel,
                    foreground=fg, rowheight=29, borderwidth=0)
    style.configure("Treeview.Heading", background="#343952", foreground=fg)
    style.configure("Horizontal.TProgressbar", background=mint, troughcolor=panel)
    stop, queue = threading.Event(), Queue()
    hits, pending = [], []
    session_names = set()
    try:
        seen = saved_names()
    except (OSError, UnicodeError):
        seen = set()
    try:
        history = read_history()
        if not HISTORY.exists() and seen:
            with HISTORY.open("x", encoding="ascii") as stream:
                for key in seen:
                    if not local_error(key):
                        stream.write(key + "\n")
                        history.add(key)
    except (OSError, UnicodeError) as error:
        messagebox.showerror("Cannot read history", str(error))
        root.destroy()
        return
    skipped = 0
    running = False
    total = 0

    def label(text, color=fg, size=11):
        widget = tk.Label(root, text=text, bg=bg, fg=color, font=("Arial", size, "bold"))
        widget.pack(anchor="w", pady=4)
        return widget

    def button(frame, text, action, color=pink):
        widget = tk.Button(frame, text=text, command=action, bg=color,
                           fg=bg, relief="flat", padx=11, pady=7, cursor="hand2")
        widget.pack(side="left", padx=(0, 8))
        return widget

    label("PLUSH   /   NAME LAB", mint)
    label("Username studio", fg, 21)
    label("Roblox live checks • Presets check 100. Format grid runs locally.", pink)
    editor = tk.Text(root, height=4, bg=panel, fg=fg, insertbackground=mint,
                     font=("Courier", 12), relief="flat", padx=12, pady=10)
    editor.pack(fill="x", pady=6)
    design = tk.Frame(root, bg=bg)
    design.pack(fill="x", pady=3)
    tk.Label(design, text="Word", bg=bg, fg=mint).pack(side="left", padx=5)
    seed = tk.Entry(design, width=14, bg=panel, fg=fg, insertbackground=mint, font=("Arial", 12))
    seed.pack(side="left", padx=8, ipady=5)
    seed.insert(0, "plush")
    modes = tk.Frame(root, bg=bg)
    modes.pack(fill="x", pady=4)
    label("L = letters  •  C = letters, digits, optional _  •  OG = words", mint, 10)
    controls = tk.Frame(root, bg=bg)
    controls.pack(fill="x", pady=6)
    status = label("Ready • Signup estimates only. Names are sent to Roblox.", mint)
    progress = ttk.Progressbar(root)
    progress.pack(fill="x", pady=6)
    area = tk.Frame(root, bg=bg)
    area.pack(fill="both", expand=True, pady=8)
    tree = ttk.Treeview(area, columns=("Name", "Result", "Details"), show="headings")
    for col, width in zip(tree["columns"], [175, 125, 280]):
        tree.heading(col, text=col, anchor="w")
        tree.column(col, width=width, anchor="w")
    tree.tag_configure("Available", foreground=mint)
    tree.tag_configure("Unknown", foreground=pink)
    scroll = ttk.Scrollbar(area, command=tree.yview)
    tree.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    tree.pack(fill="both", expand=True)
    footer = tk.Frame(root, bg=bg)
    footer.pack(fill="x")

    def load():
        path = filedialog.askopenfilename(filetypes=[("Text", "*.txt"), ("All files", "*")])
        if path:
            try:
                editor.insert("end", "\n" + Path(path).read_text(encoding="utf-8-sig"))
            except (OSError, UnicodeError) as exc:
                messagebox.showerror("Import failed", str(exc))

    def suggest():
        try:
            names = suggestions(seed.get())
        except ValueError as exc:
            status.config(text=str(exc))
            return
        existing = {n.casefold() for n in candidates(editor.get("1.0", "end"))}
        fresh = [n for n in names if n not in existing]
        editor.insert("end", "\n" + "\n".join(fresh))
        editor.see("end")
        status.config(text=f"Added {len(fresh)} ideas. Use Format grid for offline comparisons.")

    def grid():
        names = candidates(editor.get("1.0", "end"))
        if not names:
            status.config(text="Paste names or click Suggest 10 first.")
            return
        win = tk.Toplevel(root, bg=bg)
        win.title("Format grid • Offline only")
        win.geometry("1020x520")
        win.transient(root)
        win.grab_set()
        tk.Label(win, text="Basic ASCII filters only • A match does not mean available",
                 fg=pink, bg=bg, font=("Arial", 12, "bold")).pack(pady=8)
        info = tk.Label(win, bg=bg, fg=mint)
        info.pack()
        bottom = tk.Frame(win, bg=bg)
        bottom.pack(side="bottom", pady=10)
        body = tk.Frame(win)
        body.pack(fill="both", expand=True, padx=12)
        table = ttk.Treeview(body, columns=["Name", *PATTERNS], show="headings")
        for col in table["columns"]:
            table.heading(col, text=col)
            table.column(col, width=165 if col == "Name" else 88, anchor="center", stretch=False)
        for orient, side, fill, view, option in [
            ("horizontal", "bottom", "x", table.xview, "xscrollcommand"),
            ("vertical", "right", "y", table.yview, "yscrollcommand")
        ]:
            bar = ttk.Scrollbar(body, orient=orient, command=view)
            bar.pack(side=side, fill=fill)
            table.configure(**{option: bar.set})
        table.pack(fill="both", expand=True)
        selected = tk.StringVar(win, value="All platforms")
        choice = ttk.Combobox(bottom, textvariable=selected, state="readonly",
                              values=["All platforms", *PATTERNS])
        choice.pack(side="left", padx=8)
        passed = {key: [] for key in ["All platforms", *PATTERNS]}
        export = button(bottom, "Save format matches", lambda: save(passed[selected.get()]), mint)
        export.config(state="disabled")
        button(bottom, "Close", win.destroy)
        def chunk(i=0):
            end = min(i+100, len(names))
            for name in names[i:end]:
                good = matches(name)
                for key in good:
                    passed[key].append(name)
                if len(good) == len(PATTERNS):
                    passed["All platforms"].append(name)
                if i < 1000:
                    table.insert("", "end", values=[name, *["Yes" if k in good else "—" for k in PATTERNS]])
            text = f"{end:,}/{len(names):,} processed   •   {len(passed['All platforms']):,} fit all"
            if end > 1000:
                text += "   •   Preview limited to 1,000 rows"
            info.config(text=text)
            if end < len(names):
                win.after(1, chunk, end)
            else:
                export.config(state="normal")
        chunk()

    def save(values):
        if not values:
            messagebox.showinfo("Export", "No matching names to export yet.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".txt")
        if path:
            try:
                Path(path).write_text("\n".join(values) + "\n", encoding="utf-8")
            except OSError as exc:
                messagebox.showerror("Export failed", str(exc))

    def record(item):
        name, state, detail = item
        if state == "Available":
            try:
                autosave(name, seen)
            except OSError:
                stop.set()
                item = (name, state, "Autosave failed — use Save available")
        queue.put(item)
        return not item[2].startswith("Autosave failed")

    def worker(names):
        try:
            run_batch(names, stop, record, history)
        except OSError as error:
            queue.put(("History", "Unknown", f"History error: {error}"))
        finally:
            queue.put(None)

    offsets = read_progress()
    mode_buttons = {}

    def refresh():
        for key, widget in mode_buttons.items():
            widget.config(text=key + (" ✓" if offsets.get(key, 0) == SIZES[key] else ""))

    def save_progress():
        try:
            temp = STATE.with_suffix(".tmp")
            temp.write_text(json.dumps(offsets), encoding="utf-8")
            temp.replace(STATE)
            return True
        except OSError:
            return False

    def reset():
        if messagebox.askyesno("Reset presets", "Restart all five preset lists from the beginning?"):
            offsets.clear()
            refresh()
            status.config(text="Presets reset." if save_progress() else "Reset in memory only.")

    active = None

    def start(mode=None):
        nonlocal active, skipped
        nonlocal running, pending, total
        if running:
            return
        skipped = 0
        active = mode
        if mode:
            first = offsets.get(mode, 0)
            if first == SIZES[mode]:
                status.config(text=f"{mode} complete • {first:,} candidates checked.")
                return
            names = [name_at(mode, i) for i in range(first, min(first + BATCH, SIZES[mode]))]
            tree.delete(*tree.get_children())
        else:
            names = candidates(editor.get("1.0", "end"))
        if not names:
            status.config(text="Add some names first.")
            return
        from collections import deque
        pending = deque(names)
        total = len(names)
        if not mode:
            tree.delete(*tree.get_children())
        progress.config(maximum=total, value=0)
        stop.clear()
        running = True
        for widget in locked:
            widget.config(state="disabled")
        cancel.config(state="normal")
        status.config(text=f"Checking {total} unique names…")
        threading.Thread(target=worker, args=(names,), daemon=True).start()

    def poll():
        nonlocal running, skipped
        try:
            for row_index in range(500):
                item = queue.get_nowait()
                if item is None:
                    running = False
                    for widget in locked:
                        widget.config(state="normal")
                    cancel.config(state="disabled")
                    progress.config(value=total-len(pending))
                    word = "Stopped" if pending else "Done"
                    if active:
                        refresh()
                        word += f" • {active} {offsets.get(active, 0):,}/{SIZES[active]:,}"
                        if not save_progress():
                            word += " (unsaved)"
                    status.config(text=f"{word} • {skipped} skipped • {len(hits)} hits • {len(pending)} left")
                    break
                name, state, detail = item
                if state == "Skipped":
                    skipped += 1
                else:
                    tree.insert("", "end", values=item, tags=(state,))
                if detail.startswith("History error:"):
                    messagebox.showerror("History write failed", detail)
                if detail.startswith("Autosave failed"):
                    messagebox.showerror("Autosave failed", f"Cannot write {AUTOSAVE}. Use Save available.")
                if state == "Available" and name.casefold() not in session_names:
                    session_names.add(name.casefold())
                    hits.append(name)
                if state != "Unknown":
                    pending.popleft()
                    if active:
                        offsets[active] = offsets.get(active, 0) + 1
                        if state != "Skipped" and offsets[active] % 10 == 0:
                            save_progress()
                if state == "Skipped" and row_index < 499:
                    continue
                progress.config(value=total-len(pending))
                prefix = f"{active} {offsets.get(active, 0):,}/{SIZES[active]:,} • " if active else ""
                status.config(text=prefix + f"{total-len(pending)}/{total} checked • {len(hits)} hits this session")
        except Empty:
            pass
        root.after(1 if not queue.empty() else 80, poll)

    def clear_history():
        if messagebox.askyesno("Clear checked history", "Forget previous checks? Saved hits and preset positions stay intact."):
            try:
                HISTORY.unlink(missing_ok=True)
                HISTORY.touch()
            except OSError as error:
                messagebox.showerror("History error", str(error))
                return
            history.clear()
            status.config(text="History cleared. Saved hits kept.")

    locked = [editor, button(footer, "Clear history", clear_history), button(controls, "Import TXT", load),
              seed, button(design, "Suggest 10", suggest),
              button(design, "Format grid", grid, mint),
              button(controls, "Clear", lambda: editor.delete("1.0", "end")),
              button(controls, "Check names", start, mint)]
    for mode in SIZES:
        mode_buttons[mode] = button(modes, mode, lambda key=mode: start(key), mint)
    locked.extend(mode_buttons.values())
    locked.append(button(modes, "Reset presets", reset))
    refresh()
    cancel = button(controls, "Stop", stop.set)
    cancel.config(state="disabled")
    button(footer, "Save available", lambda: save(hits), mint)
    button(footer, "Save unchecked", lambda: save(pending))
    button(footer, "Autosave info", lambda: messagebox.showinfo(
        "Autosave", f"Available names are appended to {AUTOSAVE} as they are found.\n"
        "Older results may no longer be available."))

    def close():
        if running:
            stop.set()
            status.config(text="Stopping after the current request…")
            root.after(200, close)
            return
        if hits and not messagebox.askyesno("Close", "Closing clears session hits. Close anyway?"):
            return
        stop.set()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", close)
    editor.focus_set()
    poll()
    root.mainloop()


if __name__ == "__main__":
    main()

