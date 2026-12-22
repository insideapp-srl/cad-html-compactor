#!/usr/bin/env python3
"""Windows-friendly GUI for compact_html: drop or pick eDrawings HTML exports.

Files can be dropped on the window, picked with the Browse button, or dropped
on the executable icon (they arrive as command-line arguments). Every output is
verified before it is written.
"""
from __future__ import annotations

import locale
import os
import queue
import sys
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, font, ttk

from compact_html import DEFAULT_FORMAT, CompactError, __version__, compact_file

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
except ImportError:  # running from source without the optional dependency
    TkinterDnD = None
    DND_FILES = None

APP_NAME = "CAD HTML Compactor"
LANG_ENV = "CAD_HTML_COMPACTOR_LANG"
INSIDEAPP_URL = "https://www.insideapp.it"
KOFI_URL = "https://ko-fi.com/insideappsrl"
BRAND_BLUE = "#335EEA"
BRAND_TEAL = "#46CDCF"
# PyInstaller unpacks bundled files under sys._MEIPASS; from source they sit next to this file.
ASSETS = Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "assets"

STRINGS = {
    "en": {
        "drop": "Drop eDrawings HTML files here",
        "drop_unavailable": "Drag and drop is not available: use Browse",
        "browse": "Browse…",
        "pick_title": "Choose eDrawings HTML exports",
        "html_files": "HTML files",
        "all_files": "All files",
        "col_file": "File",
        "col_before": "Before",
        "col_after": "After",
        "col_status": "Status",
        "queued": "Queued",
        "working": "Compressing…",
        "done": "Done → {name}",
        "error": "Error: {message}",
        "ready": "Ready. The original files are never modified.",
        "busy": "Compressing {current} of {total}…",
        "finished": "Finished: {ok} compressed, {failed} failed.",
        "open_folder": "Open folder",
        "format": "Compression:",
        "format_xz": "Smallest file (xz)",
        "format_gzip": "Faster to open (gzip)",
        "made_by": "A free tool by InsideApp",
        "support": "♥ Support us on Ko-fi",
        "err_not_edrawings": "not an eDrawings HTML export",
        "err_already_compacted": "file already compressed",
        "err_unsupported_viewer": "eDrawings version not supported",
        "err_corrupt_model": "the embedded model is damaged",
        "err_verify_failed": "check failed, nothing was written",
        "err_io": "cannot read or write the file ({detail})",
        "err_memory": "not enough memory",
    },
    "it": {
        "drop": "Trascina qui i file HTML di eDrawings",
        "drop_unavailable": "Trascinamento non disponibile: usa Sfoglia",
        "browse": "Sfoglia…",
        "pick_title": "Scegli gli export HTML di eDrawings",
        "html_files": "File HTML",
        "all_files": "Tutti i file",
        "col_file": "File",
        "col_before": "Prima",
        "col_after": "Dopo",
        "col_status": "Stato",
        "queued": "In coda",
        "working": "Compressione…",
        "done": "Fatto → {name}",
        "error": "Errore: {message}",
        "ready": "Pronto. I file originali non vengono mai modificati.",
        "busy": "Compressione {current} di {total}…",
        "finished": "Finito: {ok} compressi, {failed} con errori.",
        "open_folder": "Apri cartella",
        "format": "Compressione:",
        "format_xz": "File più piccolo (xz)",
        "format_gzip": "Apertura più rapida (gzip)",
        "made_by": "Uno strumento gratuito di InsideApp",
        "support": "♥ Sostienici su Ko-fi",
        "err_not_edrawings": "non è un export HTML di eDrawings",
        "err_already_compacted": "file già compresso",
        "err_unsupported_viewer": "versione di eDrawings non supportata",
        "err_corrupt_model": "il modello contenuto è danneggiato",
        "err_verify_failed": "verifica fallita, nessun file scritto",
        "err_io": "impossibile leggere o scrivere il file ({detail})",
        "err_memory": "memoria insufficiente",
    },
}

LANG_ITALIAN = 0x10  # primary language id in a Windows LANGID


def system_language() -> str:
    """Return "it" for an Italian user interface, "en" otherwise."""
    forced = os.environ.get(LANG_ENV, "").lower()
    if forced in STRINGS:
        return forced
    if sys.platform == "win32":
        import ctypes

        langid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        return "it" if langid & 0x3FF == LANG_ITALIAN else "en"
    name = locale.getlocale()[0] or os.environ.get("LANG", "")
    return "it" if name.lower().startswith("it") else "en"


def format_mb(size: int) -> str:
    return f"{size / 1e6:.1f} MB"


class App:
    def __init__(self, root: tk.Tk, dnd: bool) -> None:
        self.root = root
        self.t = STRINGS[system_language()]
        self.jobs: queue.Queue[tuple[str, Path, str]] = queue.Queue()
        self.format = tk.StringVar(root, value=DEFAULT_FORMAT)
        self.events: queue.Queue[tuple] = queue.Queue()
        self.total = 0
        self.processed = 0
        self.failed = 0
        self.last_folder: Path | None = None

        root.title(f"{APP_NAME} {__version__}")
        root.geometry("760x480")
        root.minsize(560, 360)
        icon = ASSETS / "icon.ico"
        if sys.platform == "win32" and icon.is_file():
            root.iconbitmap(default=str(icon))
        self._build(dnd)

        threading.Thread(target=self._worker, daemon=True).start()
        root.after(100, self._poll)

    def _build(self, dnd: bool) -> None:
        frame = ttk.Frame(self.root, padding=12)
        frame.pack(fill=tk.BOTH, expand=True)

        top = ttk.Frame(frame)
        top.pack(fill=tk.X)
        self.drop_label = tk.Label(
            top, text=self.t["drop"] if dnd else self.t["drop_unavailable"],
            height=4, bg="#f2fafb", fg=BRAND_BLUE, font=("Segoe UI", 11),
            highlightthickness=2, highlightbackground=BRAND_TEAL,
        )
        self.drop_label.pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(top, text=self.t["browse"], command=self._browse).pack(
            side=tk.LEFT, padx=(10, 0), ipady=18)

        options = ttk.Frame(frame)
        options.pack(fill=tk.X, pady=(8, 0))
        ttk.Label(options, text=self.t["format"]).pack(side=tk.LEFT)
        for fmt in ("xz", "gzip"):
            ttk.Radiobutton(options, text=self.t[f"format_{fmt}"], value=fmt,
                            variable=self.format).pack(side=tk.LEFT, padx=(10, 0))

        columns = ("before", "after", "status")
        self.table = ttk.Treeview(frame, columns=columns, show="tree headings")
        self.table.heading("#0", text=self.t["col_file"])
        self.table.heading("before", text=self.t["col_before"])
        self.table.heading("after", text=self.t["col_after"])
        self.table.heading("status", text=self.t["col_status"])
        self.table.column("#0", width=260)
        self.table.column("before", width=80, anchor=tk.E, stretch=False)
        self.table.column("after", width=80, anchor=tk.E, stretch=False)
        self.table.column("status", width=300)
        self.table.pack(fill=tk.BOTH, expand=True, pady=10)

        bottom = ttk.Frame(frame)
        bottom.pack(fill=tk.X)
        self.status = ttk.Label(bottom, text=self.t["ready"])
        self.status.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.open_button = ttk.Button(
            bottom, text=self.t["open_folder"], command=self._open_folder, state=tk.DISABLED)
        self.open_button.pack(side=tk.RIGHT)

        ttk.Separator(frame).pack(fill=tk.X, pady=(10, 6))
        footer = ttk.Frame(frame)
        footer.pack(fill=tk.X)
        self._link(footer, self.t["made_by"], INSIDEAPP_URL, "#666").pack(side=tk.LEFT)
        self._link(footer, self.t["support"], KOFI_URL, "#ff5e5b").pack(side=tk.RIGHT)

        if dnd:
            for widget in (self.drop_label, self.table):
                widget.drop_target_register(DND_FILES)
                widget.dnd_bind("<<Drop>>", self._on_drop)

    @staticmethod
    def _link(parent: tk.Widget, text: str, url: str, color: str) -> tk.Label:
        base = font.nametofont("TkDefaultFont").actual()
        label = tk.Label(parent, text=text, fg=color, cursor="hand2",
                         font=(base["family"], 9))
        label.bind("<Button-1>", lambda _event: webbrowser.open(url))
        label.bind("<Enter>", lambda _event: label.configure(font=(base["family"], 9, "underline")))
        label.bind("<Leave>", lambda _event: label.configure(font=(base["family"], 9)))
        return label

    def add_files(self, paths: list[str]) -> None:
        for raw in paths:
            path = Path(raw)
            item = self.table.insert("", tk.END, text=path.name,
                                     values=("", "", self.t["queued"]))
            self.total += 1
            # Read on the Tk thread: the worker thread must not touch Tk variables.
            self.jobs.put((item, path, self.format.get()))
        self._update_status()

    def _on_drop(self, event) -> str:
        self.add_files(list(self.root.tk.splitlist(event.data)))
        return event.action

    def _browse(self) -> None:
        paths = filedialog.askopenfilenames(
            title=self.t["pick_title"],
            filetypes=[(self.t["html_files"], "*.html *.htm"), (self.t["all_files"], "*.*")],
        )
        if paths:
            self.add_files(list(paths))

    def _open_folder(self) -> None:
        if self.last_folder and sys.platform == "win32":
            os.startfile(self.last_folder)

    def _worker(self) -> None:
        while True:
            item, path, fmt = self.jobs.get()
            self.events.put(("start", item))
            try:
                dst, before, after = compact_file(path, fmt=fmt)
            except CompactError as exc:
                self.events.put(("error", item, self.t.get(f"err_{exc.code}", str(exc))))
            except OSError as exc:
                detail = exc.strerror or str(exc)
                self.events.put(("error", item, self.t["err_io"].format(detail=detail)))
            except MemoryError:
                self.events.put(("error", item, self.t["err_memory"]))
            else:
                self.events.put(("done", item, dst, before, after))

    def _poll(self) -> None:
        while True:
            try:
                event = self.events.get_nowait()
            except queue.Empty:
                break
            self._handle(event)
        self.root.after(100, self._poll)

    def _handle(self, event: tuple) -> None:
        kind, item = event[0], event[1]
        if kind == "start":
            self.table.set(item, "status", self.t["working"])
            self.table.see(item)
            self._update_status(busy=True)
            return
        self.processed += 1
        if kind == "error":
            self.failed += 1
            self.table.set(item, "status", self.t["error"].format(message=event[2]))
        else:
            dst, before, after = event[2], event[3], event[4]
            self.table.set(item, "before", format_mb(before))
            self.table.set(item, "after", format_mb(after))
            self.table.set(item, "status", self.t["done"].format(name=dst.name))
            self.last_folder = dst.parent
            self.open_button.configure(state=tk.NORMAL)
        self._update_status()

    def _update_status(self, busy: bool = False) -> None:
        if self.processed < self.total and (busy or self.processed > 0):
            text = self.t["busy"].format(current=self.processed + 1, total=self.total)
        elif self.total and self.processed == self.total:
            text = self.t["finished"].format(ok=self.processed - self.failed, failed=self.failed)
        else:
            text = self.t["ready"]
        self.status.configure(text=text)


def create_root() -> tuple[tk.Tk, bool]:
    if TkinterDnD is not None:
        try:
            return TkinterDnD.Tk(), True
        except (RuntimeError, tk.TclError) as exc:
            print(f"drag and drop disabled: {exc}", file=sys.stderr)
    return tk.Tk(), False


def main() -> None:
    root, dnd = create_root()
    app = App(root, dnd)
    if len(sys.argv) > 1:  # files dropped on the executable icon
        app.add_files(sys.argv[1:])
    root.mainloop()


if __name__ == "__main__":
    main()
