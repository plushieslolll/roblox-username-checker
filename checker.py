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
        if error.code == 429:
            return "Unknown", "Rate limited. Try later"
        return "Unknown", f"HTTP {error.code}"
    except (OSError, ValueError, EOFError, HTTPException):
        return "Unknown", "Connection or response error"


def run_batch(names, stop, send):
    last = 0
    for name in names:
        if stop.is_set():
            return
        invalid = local_error(name)
        if invalid:
            send((name, *invalid))
            continue
        if stop.wait(max(0, last + DELAY - time.monotonic())):
            return
        state, detail = validate(name)
        send((name, state, detail))
        if state == "Unknown":
            return
        if state != "Invalid":
            last = time.monotonic()


AUTOSAVE = Path.home() / "Plush-Available.txt"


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


def main():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
    from pathlib import Path

    root = tk.Tk()
    root.title("Plush • Roblox Username Checker")
    root.geometry("760x740")
    root.minsize(620, 630)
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
    label("Roblox username checker", fg, 23)
    label("Paste names or click a preset to check the next 100.", pink)
    editor = tk.Text(root, height=4, bg=panel, fg=fg, insertbackground=mint,
                     font=("Courier", 12), relief="flat", padx=12, pady=10)
    editor.pack(fill="x", pady=6)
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
        names = [secrets.choice(["Moon", "Mint", "Peach", "Star", "Mochi", "Cloud"])
                 + secrets.choice(["Bun", "Nova", "Fern", "Orbit", "Otter", "Ripple"])
                 + str(secrets.randbelow(10000)) for _ in range(10)]
        editor.insert("end", "\n" + "\n".join(names))
        editor.see("end")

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

    def worker(names):
        try:
            run_batch(names, stop, record)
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
        nonlocal active
        nonlocal running, pending, total
        if running:
            return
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
        nonlocal running
        try:
            for _ in range(100):
                item = queue.get_nowait()
                if item is None:
                    running = False
                    for widget in locked:
                        widget.config(state="normal")
                    cancel.config(state="disabled")
                    word = "Stopped" if pending else "Done"
                    if active:
                        refresh()
                        word += f" • {active} {offsets.get(active, 0):,}/{SIZES[active]:,}"
                        if not save_progress():
                            word += " (unsaved)"
                    status.config(text=f"{word} • {len(hits)} hits this session • {len(pending)} left in batch")
                    break
                name, state, detail = item
                tree.insert("", "end", values=item, tags=(state,))
                if detail.startswith("Autosave failed"):
                    messagebox.showerror("Autosave failed", f"Cannot write {AUTOSAVE}. Use Save available.")
                if state == "Available" and name.casefold() not in session_names:
                    session_names.add(name.casefold())
                    hits.append(name)
                if state != "Unknown":
                    pending.popleft()
                    if active:
                        offsets[active] = offsets.get(active, 0) + 1
                        if offsets[active] % 10 == 0:
                            save_progress()
                progress.config(value=total-len(pending))
                prefix = f"{active} {offsets.get(active, 0):,}/{SIZES[active]:,} • " if active else ""
                status.config(text=prefix + f"{total-len(pending)}/{total} checked • {len(hits)} hits this session")
        except Empty:
            pass
        root.after(80, poll)

    locked = [editor, button(controls, "Import TXT", load),
              button(controls, "Suggest 10", suggest),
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

