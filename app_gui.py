"""
app_gui.py - Modern tkinter desktop interface for the AES File Encryption Tool.

Run with:   python app_gui.py

The GUI only collects input and shows results; all cryptography lives in
crypto_core.py. Passwords are never printed in the log and the password
fields are cleared after every operation.

Only the Python standard library (tkinter) is used for the interface, so no
extra package is needed besides `cryptography`.
"""

from __future__ import annotations

import threading
import time
import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path
from tkinter import filedialog, messagebox

import crypto_core as cc

APP_TITLE = "AES File Encryption Tool"

# ---------------------------------------------------------------------------
# Colour palette (dark theme)
# ---------------------------------------------------------------------------
BG = "#0f172a"          # window background
CARD = "#1e293b"        # card background
FIELD = "#0b1222"       # input background
BORDER = "#334155"
TEXT = "#e2e8f0"
MUTED = "#94a3b8"
ENC = "#6366f1"         # encrypt accent (indigo)
ENC_HOVER = "#818cf8"
DEC = "#10b981"         # decrypt accent (green)
DEC_HOVER = "#34d399"
ERR = "#f87171"
WARN = "#fbbf24"
OK = "#34d399"
DISABLED = "#475569"

STRENGTH_COLORS = {"Weak": ERR, "Medium": WARN, "Strong": OK}


def _human_size(n: int) -> str:
    for unit in ("B", "KB", "MB"):
        if n < 1024 or unit == "MB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} MB"


# ---------------------------------------------------------------------------
# Small custom widgets
# ---------------------------------------------------------------------------
class FlatButton(tk.Label):
    """A flat, coloured button with hover effect (tk.Button cannot be styled well on Windows)."""

    def __init__(self, master, text, command, bg, hover, fg="white", font=None, padx=18, pady=10):
        super().__init__(master, text=text, bg=bg, fg=fg, font=font, padx=padx, pady=pady,
                         cursor="hand2")
        self._command = command
        self._bg, self._hover = bg, hover
        self._enabled = True
        self.bind("<Enter>", lambda _: self._enabled and self.configure(bg=self._hover))
        self.bind("<Leave>", lambda _: self._enabled and self.configure(bg=self._bg))
        self.bind("<Button-1>", lambda _: self._enabled and self._command())

    def set_colors(self, bg: str, hover: str) -> None:
        self._bg, self._hover = bg, hover
        if self._enabled:
            self.configure(bg=bg)

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        self.configure(bg=self._bg if enabled else DISABLED,
                       cursor="hand2" if enabled else "arrow")


class FieldEntry(tk.Frame):
    """Entry with a rounded-looking border that lights up on focus."""

    def __init__(self, master, textvariable, show="", font=None):
        super().__init__(master, bg=BORDER, padx=1, pady=1)
        inner = tk.Frame(self, bg=FIELD)
        inner.pack(fill="both", expand=True)
        self.entry = tk.Entry(inner, textvariable=textvariable, show=show, bg=FIELD, fg=TEXT,
                              insertbackground=TEXT, relief="flat", font=font,
                              disabledbackground=FIELD)
        self.entry.pack(side="left", fill="both", expand=True, padx=10, pady=8)
        self.inner = inner
        self.accent = ENC
        self.entry.bind("<FocusIn>", lambda _: self.configure(bg=self.accent))
        self.entry.bind("<FocusOut>", lambda _: self.configure(bg=BORDER))


# ---------------------------------------------------------------------------
# Main window
# ---------------------------------------------------------------------------
class AESFileApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(APP_TITLE)
        self.configure(bg=BG)

        self.f_title = tkfont.Font(family="Segoe UI", size=18, weight="bold")
        self.f_sub = tkfont.Font(family="Segoe UI", size=10)
        self.f_label = tkfont.Font(family="Segoe UI", size=10, weight="bold")
        self.f_body = tkfont.Font(family="Segoe UI", size=10)
        self.f_small = tkfont.Font(family="Segoe UI", size=9)
        self.f_btn = tkfont.Font(family="Segoe UI", size=11, weight="bold")
        self.f_log = tkfont.Font(family="Consolas", size=9)

        self.mode = "encrypt"
        self.file_path: Path | None = None
        self.pw_var = tk.StringVar()
        self.pw2_var = tk.StringVar()
        self.show_pw = False
        self._busy = False

        self._build()
        self.pw_var.trace_add("write", lambda *_: self._update_strength())
        self._set_mode("encrypt")
        self._log("Ready. Choose a file, enter a password and press the button.", MUTED)
        # Size the window from its content so nothing is cut off on high-DPI screens.
        self.update_idletasks()
        scale = self.winfo_fpixels("1i") / 96
        w = max(self.winfo_reqwidth(), int(600 * scale))
        h = self.winfo_reqheight()
        self.minsize(w, h)
        self.geometry(f"{w}x{h}")

    # ------------------------------------------------------------------ build
    def _card(self, parent) -> tk.Frame:
        outer = tk.Frame(parent, bg=BORDER, padx=1, pady=1)
        outer.pack(fill="x", pady=(0, 14))
        inner = tk.Frame(outer, bg=CARD, padx=18, pady=16)
        inner.pack(fill="both", expand=True)
        return inner

    def _build(self) -> None:
        root = tk.Frame(self, bg=BG, padx=26, pady=22)
        root.pack(fill="both", expand=True)

        # ---- Header
        head = tk.Frame(root, bg=BG)
        head.pack(fill="x", pady=(0, 16))
        self.icon = tk.Label(head, text="\U0001F512", bg=ENC, fg="white",
                             font=("Segoe UI Emoji", 18), width=2, pady=4)
        self.icon.pack(side="left", padx=(0, 14))
        titles = tk.Frame(head, bg=BG)
        titles.pack(side="left", fill="x")
        tk.Label(titles, text="AES File Encryption", bg=BG, fg=TEXT,
                 font=self.f_title).pack(anchor="w")
        tk.Label(titles, text="AES-256-GCM  \u2022  PBKDF2 key derivation  \u2022  random salt",
                 bg=BG, fg=MUTED, font=self.f_sub).pack(anchor="w")

        # ---- Mode switch (segmented control)
        seg_outer = tk.Frame(root, bg=CARD, padx=4, pady=4)
        seg_outer.pack(fill="x", pady=(0, 14))
        seg_outer.columnconfigure((0, 1), weight=1)
        self.seg_enc = tk.Label(seg_outer, text="\U0001F512  Encrypt", font=self.f_btn,
                                pady=8, cursor="hand2")
        self.seg_dec = tk.Label(seg_outer, text="\U0001F513  Decrypt", font=self.f_btn,
                                pady=8, cursor="hand2")
        self.seg_enc.grid(row=0, column=0, sticky="ew", padx=(0, 2))
        self.seg_dec.grid(row=0, column=1, sticky="ew", padx=(2, 0))
        self.seg_enc.bind("<Button-1>", lambda _: self._set_mode("encrypt"))
        self.seg_dec.bind("<Button-1>", lambda _: self._set_mode("decrypt"))

        # ---- File card
        fc = self._card(root)
        tk.Label(fc, text="FILE", bg=CARD, fg=MUTED, font=self.f_small).pack(anchor="w")
        row = tk.Frame(fc, bg=CARD)
        row.pack(fill="x", pady=(6, 0))
        self.file_icon = tk.Label(row, text="\U0001F4C4", bg=CARD, fg=TEXT,
                                  font=("Segoe UI Emoji", 20))
        self.file_icon.pack(side="left", padx=(0, 10))
        info = tk.Frame(row, bg=CARD)
        info.pack(side="left", fill="x", expand=True)
        self.file_name = tk.Label(info, text="No file selected", bg=CARD, fg=TEXT,
                                  font=self.f_label, anchor="w")
        self.file_name.pack(fill="x")
        self.file_meta = tk.Label(info, text="Choose a file up to 50 MB", bg=CARD, fg=MUTED,
                                  font=self.f_small, anchor="w")
        self.file_meta.pack(fill="x")
        self.browse_btn = FlatButton(row, "Choose file", self._browse, bg=BORDER,
                                     hover="#475569", font=self.f_body, padx=14, pady=7)
        self.browse_btn.pack(side="right")

        # ---- Password card
        pc = self._card(root)
        top = tk.Frame(pc, bg=CARD)
        top.pack(fill="x")
        tk.Label(top, text="PASSWORD", bg=CARD, fg=MUTED, font=self.f_small).pack(side="left")
        self.eye = tk.Label(top, text="\U0001F441  Show", bg=CARD, fg=MUTED, font=self.f_small,
                            cursor="hand2")
        self.eye.pack(side="right")
        self.eye.bind("<Button-1>", lambda _: self._toggle_show())

        self.pw_field = FieldEntry(pc, self.pw_var, show="\u2022", font=self.f_body)
        self.pw_field.pack(fill="x", pady=(6, 8))

        # strength bar
        self.bar = tk.Canvas(pc, height=6, bg=FIELD, highlightthickness=0)
        self.bar.pack(fill="x")
        self.bar.bind("<Configure>", lambda _: self._update_strength())
        self.strength_lbl = tk.Label(pc, text=f"At least {cc.MIN_PASSWORD_LENGTH} characters",
                                     bg=CARD, fg=MUTED, font=self.f_small, anchor="w")
        self.strength_lbl.pack(fill="x", pady=(4, 0))

        self.confirm_box = tk.Frame(pc, bg=CARD)
        tk.Label(self.confirm_box, text="CONFIRM PASSWORD", bg=CARD, fg=MUTED,
                 font=self.f_small).pack(anchor="w", pady=(12, 0))
        self.pw2_field = FieldEntry(self.confirm_box, self.pw2_var, show="\u2022",
                                    font=self.f_body)
        self.pw2_field.pack(fill="x", pady=(6, 0))
        self.confirm_box.pack(fill="x")
        self.bind("<Return>", lambda _: self._on_action())

        # ---- Action button
        self.action_btn = FlatButton(root, "", self._on_action, bg=ENC, hover=ENC_HOVER,
                                     font=self.f_btn, pady=13)
        self.action_btn.pack(fill="x", pady=(0, 6))
        self.status = tk.Label(root, text="", bg=BG, fg=MUTED, font=self.f_small)
        self.status.pack(fill="x", pady=(0, 10))

        # ---- Activity log
        tk.Label(root, text="ACTIVITY", bg=BG, fg=MUTED, font=self.f_small).pack(anchor="w")
        log_outer = tk.Frame(root, bg=BORDER, padx=1, pady=1)
        log_outer.pack(fill="both", expand=True, pady=(6, 0))
        self.log = tk.Text(log_outer, height=5, bg=CARD, fg=TEXT, relief="flat", wrap="word",
                           font=self.f_log, padx=10, pady=8, state="disabled", cursor="arrow")
        self.log.pack(fill="both", expand=True)
        for name, color in (("muted", MUTED), ("ok", OK), ("err", ERR), ("text", TEXT)):
            self.log.tag_configure(name, foreground=color)

    # ---------------------------------------------------------------- helpers
    def _log(self, msg: str, color: str = TEXT) -> None:
        tag = {MUTED: "muted", OK: "ok", ERR: "err"}.get(color, "text")
        self.log.configure(state="normal")
        self.log.insert("end", time.strftime("%H:%M:%S  "), "muted")
        self.log.insert("end", msg + "\n", tag)
        self.log.see("end")
        self.log.configure(state="disabled")

    def _set_mode(self, mode: str) -> None:
        if self._busy:
            return
        self.mode = mode
        accent, hover = (ENC, ENC_HOVER) if mode == "encrypt" else (DEC, DEC_HOVER)
        on = dict(bg=accent, fg="white")
        off = dict(bg=CARD, fg=MUTED)
        self.seg_enc.configure(**(on if mode == "encrypt" else off))
        self.seg_dec.configure(**(on if mode == "decrypt" else off))
        self.icon.configure(bg=accent, text="\U0001F512" if mode == "encrypt" else "\U0001F513")
        self.action_btn.set_colors(accent, hover)
        self.action_btn.configure(text="Encrypt file" if mode == "encrypt" else "Decrypt file")
        self.pw_field.accent = self.pw2_field.accent = accent
        if mode == "encrypt":
            self.confirm_box.pack(fill="x")
            self.bar.pack(fill="x", before=self.strength_lbl)
            self.strength_lbl.pack(fill="x", pady=(4, 0), before=self.confirm_box)
        else:
            self.confirm_box.pack_forget()
            self.bar.pack_forget()
            self.strength_lbl.pack_forget()
        self._refresh_file_info()

    def _toggle_show(self) -> None:
        self.show_pw = not self.show_pw
        ch = "" if self.show_pw else "\u2022"
        self.pw_field.entry.configure(show=ch)
        self.pw2_field.entry.configure(show=ch)
        self.eye.configure(text="\U0001F648  Hide" if self.show_pw else "\U0001F441  Show")

    def _update_strength(self) -> None:
        label, bits = cc.password_strength(self.pw_var.get())
        self.bar.delete("all")
        if label == "Empty":
            self.strength_lbl.configure(text=f"At least {cc.MIN_PASSWORD_LENGTH} characters",
                                        fg=MUTED)
            return
        color = STRENGTH_COLORS[label]
        width = self.bar.winfo_width()
        if width < 10:   # not drawn yet; <Configure> will call us again
            width = 400
        frac = min(bits / 80, 1.0)
        self.bar.create_rectangle(0, 0, int(width * frac), 6, fill=color, width=0)
        self.strength_lbl.configure(text=f"{label}  \u2022  ~{bits} bits search space", fg=color)

    def _browse(self) -> None:
        path = filedialog.askopenfilename(title="Select a file")
        if path:
            self.file_path = Path(path)
            self._refresh_file_info()
            # Helpful: pick the right mode automatically.
            self._set_mode("decrypt" if cc.is_encrypted_file(self.file_path) else "encrypt")

    def _refresh_file_info(self) -> None:
        p = self.file_path
        if p is None:
            return
        if not p.is_file():
            self.file_name.configure(text=p.name)
            self.file_meta.configure(text="File not found", fg=ERR)
            return
        enc = cc.is_encrypted_file(p)
        self.file_icon.configure(text="\U0001F510" if enc else "\U0001F4C4")
        self.file_name.configure(text=p.name)
        kind = "Encrypted file (AESF)" if enc else "Regular file"
        self.file_meta.configure(text=f"{_human_size(p.stat().st_size)}  \u2022  {kind}",
                                 fg=DEC if enc else MUTED)

    def _clear_passwords(self) -> None:
        self.pw_var.set("")
        self.pw2_var.set("")

    def _set_busy(self, busy: bool, text: str = "") -> None:
        self._busy = busy
        self.action_btn.set_enabled(not busy)
        self.browse_btn.set_enabled(not busy)
        state = "disabled" if busy else "normal"
        self.pw_field.entry.configure(state=state)
        self.pw2_field.entry.configure(state=state)
        self.status.configure(text=text, fg=MUTED)

    # ---------------------------------------------------------------- actions
    def _on_action(self) -> None:
        if self._busy:
            return
        if self.mode == "encrypt":
            self._on_encrypt()
        else:
            self._on_decrypt()

    def _selected_file(self) -> Path | None:
        if self.file_path is None:
            messagebox.showwarning(APP_TITLE, "Please select a file first.")
            return None
        if not self.file_path.is_file():
            messagebox.showerror(APP_TITLE, f"File not found:\n{self.file_path}")
            return None
        return self.file_path

    def _on_encrypt(self) -> None:
        src = self._selected_file()
        if src is None:
            return
        pw, pw2 = self.pw_var.get(), self.pw2_var.get()
        try:
            cc.validate_password(pw)
        except cc.InvalidInputError as e:
            messagebox.showerror(APP_TITLE, str(e))
            return
        if pw != pw2:
            messagebox.showerror(APP_TITLE, "Passwords do not match.")
            return
        if cc.is_encrypted_file(src) and not messagebox.askyesno(
                APP_TITLE, "This file already looks encrypted by this tool.\nEncrypt it again?"):
            return

        default = cc.default_encrypted_name(src)
        out = filedialog.asksaveasfilename(
            title="Save encrypted file as", initialdir=str(default.parent),
            initialfile=default.name, defaultextension=cc.ENCRYPTED_EXTENSION)
        if not out:
            return
        # The save dialog already asked about overwriting, so overwrite=True here.
        self._run("Encrypting", src, lambda: cc.encrypt_file(src, pw, out, overwrite=True))

    def _on_decrypt(self) -> None:
        src = self._selected_file()
        if src is None:
            return
        pw = self.pw_var.get()
        if not pw:
            messagebox.showerror(APP_TITLE, "Password must not be empty.")
            return
        if not cc.is_encrypted_file(src):
            messagebox.showerror(APP_TITLE,
                                 "This file was not encrypted by this tool (unknown format).")
            return

        default = cc.default_decrypted_name(src)
        out = filedialog.asksaveasfilename(
            title="Save decrypted file as", initialdir=str(default.parent),
            initialfile=default.name)
        if not out:
            return
        self._run("Decrypting", src, lambda: cc.decrypt_file(src, pw, out, overwrite=True))

    def _run(self, verb: str, src: Path, job) -> None:
        """Run the slow PBKDF2 + AES work in a thread so the window stays responsive."""
        self._set_busy(True, f"{verb} \u2026 deriving key (600,000 PBKDF2 iterations)")
        self._log(f"{verb} '{src.name}' \u2026")

        def worker():
            try:
                result = job()
                self.after(0, self._done, verb, result, None)
            except cc.CryptoToolError as e:
                self.after(0, self._done, verb, None, str(e))
            except OSError as e:
                self.after(0, self._done, verb, None, f"File error: {e.strerror or e}")

        threading.Thread(target=worker, daemon=True).start()

    def _done(self, verb: str, result: Path | None, error: str | None) -> None:
        self._set_busy(False)
        self._clear_passwords()   # do not keep the password in the form
        if error:
            self._log(f"\u2716 {error}", ERR)
            self.status.configure(text="\u2716 " + error, fg=ERR)
            messagebox.showerror(APP_TITLE, error)
        else:
            self._log(f"\u2714 Saved: {result}", OK)
            self.status.configure(text=f"\u2714 {verb[:-3]}ed successfully \u2192 {result.name}",
                                  fg=OK)
            self.file_path = result
            self._set_mode("decrypt" if cc.is_encrypted_file(result) else "encrypt")


def main() -> None:
    try:  # sharper text on high-DPI Windows screens
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    AESFileApp().mainloop()


if __name__ == "__main__":
    main()
