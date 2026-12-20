"""Plush Name Check. Check candidate Roblox signup names from a local list."""
import json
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


def candidates(text):
    unique = {}
    for name in re.split(r"[\s,]+", text.strip()):
        if name:
            unique.setdefault(name.casefold(), name)
    return list(unique.values())


def validate(name):
    if not re.fullmatch(r"[A-Za-z0-9_]{3,20}", name):
        return "Invalid", "Use 3–20 letters, digits or underscores"
    if name.startswith("_") or name.endswith("_") or name.count("_") > 1:
        return "Invalid", "Use at most one interior underscore"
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
        if stop.wait(max(0, last + DELAY - time.monotonic())):
            return
        state, detail = validate(name)
        send((name, state, detail))
        if state == "Unknown":
            return
        if state != "Invalid":
            last = time.monotonic()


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
    label("Paste names separated by commas, spaces or new lines.", pink)
    editor = tk.Text(root, height=6, bg=panel, fg=fg, insertbackground=mint,
                     font=("Courier", 12), relief="flat", padx=12, pady=10)
    editor.pack(fill="x", pady=6)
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

    def worker(names):
        try:
            run_batch(names, stop, queue.put)
        finally:
            queue.put(None)

    def start():
        nonlocal running, pending, total
        if running:
            return
        names = candidates(editor.get("1.0", "end"))
        if not names:
            status.config(text="Add some names first.")
            return
        from collections import deque
        pending = deque(names)
        total = len(names)
        hits.clear()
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
                    status.config(text=f"{word} • {len(hits)} available • {len(pending)} unchecked")
                    break
                name, state, detail = item
                tree.insert("", "end", values=item, tags=(state,))
                if state == "Available":
                    hits.append(name)
                if state != "Unknown":
                    pending.popleft()
                progress.config(value=total-len(pending))
                status.config(text=f"{total-len(pending)}/{total} checked • {len(hits)} available")
        except Empty:
            pass
        root.after(80, poll)

    locked = [editor, button(controls, "Import TXT", load),
              button(controls, "Suggest 10", suggest),
              button(controls, "Clear", lambda: editor.delete("1.0", "end")),
              button(controls, "Check names", start, mint)]
    cancel = button(controls, "Stop", stop.set)
    cancel.config(state="disabled")
    button(footer, "Save available", lambda: save(hits), mint)
    button(footer, "Save unchecked", lambda: save(pending))
    editor.focus_set()
    poll()
    root.mainloop()


if __name__ == "__main__":
    main()

