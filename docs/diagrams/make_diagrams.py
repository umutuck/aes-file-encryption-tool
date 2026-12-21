"""
make_diagrams.py - Generates the design diagrams used in the project report.

Run from the aes_file_tool folder:
    python docs/diagrams/make_diagrams.py

Requires matplotlib (only for documentation, not for the application).
Output (PNG, 200 dpi) is written next to this script:
    architecture.png, flowchart_encrypt.png, flowchart_decrypt.png,
    uml_class.png, file_format.png
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Polygon, Rectangle  # noqa: E402

OUT = Path(__file__).resolve().parent

# Colours
INK = "#1e293b"
PROC_FILL, PROC_EDGE = "#e0e7ff", "#4f46e5"
IO_FILL, IO_EDGE = "#f1f5f9", "#475569"
DEC_FILL, DEC_EDGE = "#fef3c7", "#d97706"
ERR_FILL, ERR_EDGE = "#fee2e2", "#dc2626"
OK_FILL, OK_EDGE = "#d1fae5", "#059669"
TERM_FILL = "#1e293b"
FONT = 9


# ---------------------------------------------------------------------------
# Generic drawing helpers
# ---------------------------------------------------------------------------
def new_canvas(xmin, xmax, ymin, ymax, scale=0.62):
    fig = plt.figure(figsize=((xmax - xmin) * scale, (ymax - ymin) * scale))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(xmin, xmax)
    ax.set_ylim(ymin, ymax)
    ax.set_aspect("equal")
    ax.axis("off")
    return fig, ax


def save(fig, name):
    fig.savefig(OUT / name, dpi=200, facecolor="white")
    plt.close(fig)
    print("wrote", OUT / name)


class Node:
    def __init__(self, x, y, w, h):
        self.x, self.y, self.w, self.h = x, y, w, h

    @property
    def top(self):
        return (self.x, self.y + self.h / 2)

    @property
    def bottom(self):
        return (self.x, self.y - self.h / 2)

    @property
    def left(self):
        return (self.x - self.w / 2, self.y)

    @property
    def right(self):
        return (self.x + self.w / 2, self.y)


def node(ax, x, y, text, kind="process", w=5.4, h=0.8, fontsize=FONT):
    """Draw a flowchart symbol and return a Node with anchor points."""
    color = INK
    weight = "normal"
    if kind == "process":
        ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h,
                                    boxstyle="round,pad=0,rounding_size=0.12",
                                    fc=PROC_FILL, ec=PROC_EDGE, lw=1.3))
    elif kind == "ok":
        ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h,
                                    boxstyle="round,pad=0,rounding_size=0.12",
                                    fc=OK_FILL, ec=OK_EDGE, lw=1.3))
    elif kind == "error":
        ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h,
                                    boxstyle="round,pad=0,rounding_size=0.12",
                                    fc=ERR_FILL, ec=ERR_EDGE, lw=1.3))
    elif kind == "io":
        s = 0.3
        ax.add_patch(Polygon([(x - w / 2 + s, y + h / 2), (x + w / 2 + s, y + h / 2),
                              (x + w / 2 - s, y - h / 2), (x - w / 2 - s, y - h / 2)],
                             closed=True, fc=IO_FILL, ec=IO_EDGE, lw=1.3))
    elif kind == "decision":
        ax.add_patch(Polygon([(x, y + h / 2), (x + w / 2, y), (x, y - h / 2), (x - w / 2, y)],
                             closed=True, fc=DEC_FILL, ec=DEC_EDGE, lw=1.3))
    elif kind == "terminal":
        ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h,
                                    boxstyle=f"round,pad=0,rounding_size={h / 2}",
                                    fc=TERM_FILL, ec=TERM_FILL))
        color, weight = "white", "bold"
    ax.text(x, y, text, ha="center", va="center", fontsize=fontsize, color=color,
            weight=weight, linespacing=1.35)
    return Node(x, y, w, h)


def path(ax, points, label=None, label_at=0, label_offset=(0.12, 0.12), arrow=True):
    """Poly-line through `points`; arrow head on the last segment."""
    xs, ys = zip(*points)
    ax.plot(xs[:-1] + (xs[-1],), ys[:-1] + (ys[-1],), color=INK, lw=1.2,
            solid_capstyle="round") if not arrow else None
    if arrow:
        if len(points) > 2:
            ax.plot(xs[:-1], ys[:-1], color=INK, lw=1.2, solid_capstyle="round")
        ax.annotate("", xy=points[-1], xytext=points[-2],
                    arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.2,
                                    shrinkA=0, shrinkB=0, mutation_scale=12))
    if label:
        lx, ly = points[label_at]
        ax.text(lx + label_offset[0], ly + label_offset[1], label, fontsize=8.5,
                color="#b91c1c" if label == "No" else "#047857", weight="bold")


def legend(ax, x, y):
    items = [("Start / End", "terminal"), ("Input / Output", "io"),
             ("Process", "process"), ("Decision", "decision"), ("Error", "error")]
    for i, (t, k) in enumerate(items):
        node(ax, x + i * 2.3, y, t, kind=k, w=2.0, h=0.5, fontsize=7.5)


# ---------------------------------------------------------------------------
# 1. Encryption flowchart
# ---------------------------------------------------------------------------
def flowchart_encrypt():
    fig, ax = new_canvas(-4, 8, -14.6, 1.6)
    ax.text(2, 1.05, "Encryption flowchart", ha="center", fontsize=13, weight="bold", color=INK)

    start = node(ax, 0, 0, "Start", "terminal", w=1.8, h=0.6)
    inp = node(ax, 0, -1.2, "Select file, enter password\nand confirm password", "io")
    d1 = node(ax, 0, -2.75, "File exists and\nsize \u2264 50 MB?", "decision", w=4.6, h=1.35)
    d2 = node(ax, 0, -4.45, "Password \u2265 8 characters\nand both entries match?",
              "decision", w=4.6, h=1.35)
    p1 = node(ax, 0, -6.0, "Generate random salt (16 B) and nonce (12 B)\nsecrets.token_bytes()")
    p2 = node(ax, 0, -7.2, "key = PBKDF2-HMAC-SHA256(password, salt,\n600,000 iterations)  \u2192  256-bit key")
    p3 = node(ax, 0, -8.4, "Build header:\n\"AESF\" | version | iterations | salt | nonce")
    p4 = node(ax, 0, -9.6, "AES-256-GCM encrypt(key, nonce, file data,\nAAD = header)  \u2192  ciphertext + 16 B tag")
    p5 = node(ax, 0, -10.8, "Write header + ciphertext + tag\nto <file>.enc (atomic write)", "io")
    p6 = node(ax, 0, -12.0, "Clear password fields,\nshow success message", "ok")
    end = node(ax, 0, -13.2, "End", "terminal", w=1.8, h=0.6)
    err = node(ax, 4.8, -3.6, "Show helpful error\nmessage (no file written)", "error", w=3.0, h=0.95)

    for a, b in [(start, inp), (inp, d1), (p1, p2), (p2, p3), (p3, p4), (p4, p5), (p5, p6), (p6, end)]:
        path(ax, [a.bottom, b.top])
    path(ax, [d1.bottom, d2.top], label="Yes", label_at=0, label_offset=(0.12, -0.3))
    path(ax, [d2.bottom, p1.top], label="Yes", label_at=0, label_offset=(0.12, -0.3))
    path(ax, [d1.right, (err.x, d1.y), err.top], label="No", label_offset=(0.1, 0.1))
    path(ax, [d2.right, (err.x, d2.y), err.bottom], label="No", label_offset=(0.1, 0.1))
    path(ax, [err.right, (6.8, err.y), (6.8, end.y), end.right])

    legend(ax, -2.6, -14.25)
    save(fig, "flowchart_encrypt.png")


# ---------------------------------------------------------------------------
# 2. Decryption flowchart
# ---------------------------------------------------------------------------
def flowchart_decrypt():
    fig, ax = new_canvas(-4, 8, -13.6, 1.6)
    ax.text(2, 1.05, "Decryption flowchart", ha="center", fontsize=13, weight="bold", color=INK)

    start = node(ax, 0, 0, "Start", "terminal", w=1.8, h=0.6)
    inp = node(ax, 0, -1.2, "Select .enc file and enter password", "io")
    d1 = node(ax, 0, -2.75, "Starts with \"AESF\" and\nheader is valid?", "decision", w=4.6, h=1.35)
    p1 = node(ax, 0, -4.3, "Read salt, nonce and iteration count\nfrom the 37-byte header")
    p2 = node(ax, 0, -5.5, "key = PBKDF2-HMAC-SHA256(password, salt,\niterations)  \u2192  256-bit key")
    p3 = node(ax, 0, -6.7, "AES-256-GCM decrypt and verify tag\n(AAD = header)")
    d2 = node(ax, 0, -8.25, "Authentication\ntag valid?", "decision", w=4.6, h=1.35)
    p4 = node(ax, 0, -9.8, "Write original file (atomic write)", "io")
    p5 = node(ax, 0, -11.0, "Clear password fields,\nshow success message", "ok")
    end = node(ax, 0, -12.2, "End", "terminal", w=1.8, h=0.6)
    errA = node(ax, 4.8, -2.75, "\"Not a file encrypted\nby this tool\"", "error", w=3.0, h=0.95)
    errB = node(ax, 4.8, -8.25, "\"Wrong password, or the\nfile has been modified\"\nNo output is written",
                "error", w=3.0, h=1.15)

    for a, b in [(start, inp), (inp, d1), (p1, p2), (p2, p3), (p3, d2), (p4, p5), (p5, end)]:
        path(ax, [a.bottom, b.top])
    path(ax, [d1.bottom, p1.top], label="Yes", label_at=0, label_offset=(0.12, -0.3))
    path(ax, [d2.bottom, p4.top], label="Yes", label_at=0, label_offset=(0.12, -0.3))
    path(ax, [d1.right, errA.left], label="No", label_offset=(0.1, 0.1))
    path(ax, [d2.right, errB.left], label="No", label_offset=(0.1, 0.1))
    path(ax, [errA.right, (6.8, errA.y), (6.8, end.y), end.right])
    path(ax, [errB.right, (6.8, errB.y)], arrow=False)
    ax.plot([errB.right[0], 6.8], [errB.y, errB.y], color=INK, lw=1.2)

    legend(ax, -2.6, -13.25)
    save(fig, "flowchart_decrypt.png")


# ---------------------------------------------------------------------------
# 3. Architecture diagram
# ---------------------------------------------------------------------------
def block(ax, x, y, w, h, title, lines, fc, ec, title_color=INK):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.15",
                                fc=fc, ec=ec, lw=1.5))
    ax.text(x + w / 2, y + h - 0.35, title, ha="center", va="center", fontsize=10,
            weight="bold", color=title_color)
    if lines:
        ax.text(x + 0.25, y + h - 0.75, "\n".join(lines), ha="left", va="top", fontsize=8.5,
                color=INK, linespacing=1.5)


def arrow(ax, p, q, text=None, both=False, dashed=False, text_offset=(0, 0.18)):
    ax.annotate("", xy=q, xytext=p,
                arrowprops=dict(arrowstyle="<|-|>" if both else "-|>", color=INK, lw=1.3,
                                linestyle="--" if dashed else "-", mutation_scale=12,
                                shrinkA=2, shrinkB=2))
    if text:
        ax.text((p[0] + q[0]) / 2 + text_offset[0], (p[1] + q[1]) / 2 + text_offset[1], text,
                ha="center", va="center", fontsize=8, color="#334155",
                bbox=dict(fc="white", ec="none", pad=1))


def architecture():
    fig, ax = new_canvas(0, 17, 0.5, 10.2, scale=0.6)
    ax.text(8.5, 9.75, "System architecture - AES File Encryption Tool", ha="center",
            fontsize=13, weight="bold", color=INK)

    # User
    block(ax, 0.3, 5.9, 2.4, 2.1, "User", ["selects file", "types password", "chooses mode"],
          IO_FILL, IO_EDGE)
    # Presentation layer
    block(ax, 4.0, 5.2, 5.0, 3.5, "Presentation layer\napp_gui.py (tkinter)",
          ["", "\u2022 Encrypt / Decrypt switch", "\u2022 file chooser and file card",
           "\u2022 masked password + confirm", "\u2022 strength meter (search space)",
           "\u2022 background thread + activity log"], PROC_FILL, PROC_EDGE)
    # Security layer
    block(ax, 10.6, 5.2, 6.0, 3.5, "Security layer\ncrypto_core.py",
          ["", "\u2022 validate_password(), _check_input_file()",
           "\u2022 derive_key()         PBKDF2-HMAC-SHA256",
           "\u2022 encrypt_bytes()       AES-256-GCM",
           "\u2022 decrypt_bytes()       verify tag, then decrypt",
           "\u2022 encrypt_file() / decrypt_file()"], DEC_FILL, DEC_EDGE)

    # Below security layer
    block(ax, 10.0, 1.0, 2.3, 2.1, "cryptography", ["AESGCM", "PBKDF2HMAC", "hashes.SHA256"],
          OK_FILL, OK_EDGE)
    block(ax, 12.5, 1.0, 2.0, 2.1, "secrets", ["CSPRNG for", "salt + nonce"], OK_FILL, OK_EDGE)
    block(ax, 14.7, 1.0, 2.1, 2.1, "File system", ["input file", "<file>.enc", "(atomic write)"],
          IO_FILL, IO_EDGE)
    # Tests
    block(ax, 4.0, 1.0, 5.0, 2.1, "Automated tests\ntests/test_crypto_core.py",
          ["", "16 unittest cases: normal, boundary,", "wrong password, tampering, invalid input"],
          "#f8fafc", "#94a3b8")

    arrow(ax, (2.7, 6.95), (4.0, 6.95), both=True)
    arrow(ax, (9.0, 7.5), (10.6, 7.5), "file path,\npassword", text_offset=(0, 0.45))
    arrow(ax, (10.6, 6.2), (9.0, 6.2), "result path /\nerror message", text_offset=(0, -0.45))
    arrow(ax, (11.15, 5.2), (11.15, 3.1))
    arrow(ax, (13.5, 5.2), (13.5, 3.1))
    arrow(ax, (15.75, 5.2), (15.75, 3.1), both=True)
    arrow(ax, (9.0, 2.0), (10.6, 5.4), "tests", dashed=True, text_offset=(-0.35, 0))

    ax.text(8.5, 9.2, "The GUI never sees the AES key; all cryptography is isolated in crypto_core.py",
            ha="center", fontsize=8.5, style="italic", color="#475569")
    save(fig, "architecture.png")


# ---------------------------------------------------------------------------
# 4. UML class diagram
# ---------------------------------------------------------------------------
LINE = 0.34


def uml_box(ax, x, y_top, w, name, stereotype, attrs, methods, fc="#ffffff"):
    head_h = 0.95 if stereotype else 0.6
    a_h = max(len(attrs), 1) * LINE + 0.2
    m_h = max(len(methods), 1) * LINE + 0.2 if methods is not None else 0
    total = head_h + a_h + m_h
    y0 = y_top - total
    ax.add_patch(Rectangle((x, y0), w, total, fc=fc, ec=INK, lw=1.3))
    ax.add_patch(Rectangle((x, y_top - head_h), w, head_h, fc="#e0e7ff", ec=INK, lw=1.3))
    if stereotype:
        ax.text(x + w / 2, y_top - 0.3, f"\u00ab{stereotype}\u00bb", ha="center", va="center",
                fontsize=8, style="italic", color="#475569")
        ax.text(x + w / 2, y_top - 0.66, name, ha="center", va="center", fontsize=10,
                weight="bold", color=INK)
    else:
        ax.text(x + w / 2, y_top - 0.3, name, ha="center", va="center", fontsize=10,
                weight="bold", color=INK)
    ya = y_top - head_h
    ax.plot([x, x + w], [ya - a_h, ya - a_h], color=INK, lw=1.0) if methods is not None else None
    for i, t in enumerate(attrs):
        ax.text(x + 0.15, ya - 0.1 - (i + 0.5) * LINE, t, va="center", fontsize=7.8,
                family="monospace", color=INK)
    for i, t in enumerate(methods or []):
        ax.text(x + 0.15, ya - a_h - 0.1 - (i + 0.5) * LINE, t, va="center", fontsize=7.8,
                family="monospace", color=INK)
    return dict(x=x, y0=y0, top=y_top, w=w, cx=x + w / 2, cy=(y0 + y_top) / 2)


def uml_class():
    fig, ax = new_canvas(0, 20.4, 0, 13.4, scale=0.58)
    ax.text(10.2, 13.0, "UML class diagram", ha="center", fontsize=13, weight="bold", color=INK)

    app = uml_box(ax, 0.3, 12.3, 6.4, "AESFileApp", "tk.Tk",
                  ["- mode: str", "- file_path: Path | None", "- pw_var: StringVar",
                   "- pw2_var: StringVar", "- _busy: bool"],
                  ["+ _set_mode(mode)", "+ _browse()", "+ _update_strength()",
                   "+ _on_encrypt()", "+ _on_decrypt()", "+ _run(verb, src, job)",
                   "+ _done(verb, result, error)", "+ _clear_passwords()"])
    btn = uml_box(ax, 0.3, 4.3, 3.0, "FlatButton", "tk.Label",
                  ["- _enabled: bool"], ["+ set_colors(bg, hover)", "+ set_enabled(flag)"])
    fld = uml_box(ax, 3.7, 4.3, 3.0, "FieldEntry", "tk.Frame",
                  ["+ entry: tk.Entry", "+ accent: str"], [])

    core = uml_box(ax, 8.6, 12.3, 6.6, "crypto_core", "module",
                   ["SALT_SIZE = 16", "NONCE_SIZE = 12", "KEY_SIZE = 32",
                    "DEFAULT_ITERATIONS = 600000", "MIN_PASSWORD_LENGTH = 8",
                    "MAX_FILE_SIZE = 50 MB"],
                   ["+ validate_password(pw)", "+ password_strength(pw)",
                    "+ derive_key(pw, salt, iterations)", "+ encrypt_bytes(data, pw)",
                    "+ decrypt_bytes(blob, pw)", "+ encrypt_file(in, pw, out)",
                    "+ decrypt_file(in, pw, out)", "+ is_encrypted_file(path)"], fc="#fffbeb")

    base = uml_box(ax, 16.6, 8.6, 3.2, "CryptoToolError", "Exception", [], None)
    inv = uml_box(ax, 15.0, 5.5, 2.9, "InvalidInputError", None, [], None)
    dec = uml_box(ax, 18.1, 5.5, 2.2, "DecryptionError", None, [], None)
    ax.texts[-1].set_fontsize(9)

    # composition: AESFileApp <>-- FlatButton / FieldEntry
    for c in (btn, fld):
        ax.plot([c["cx"], c["cx"]], [c["top"], app["y0"] - 0.0], color=INK, lw=1.2)
        ax.plot(c["cx"], app["y0"] - 0.12, marker="D", ms=8, color=INK)
        ax.text(c["cx"] + 0.15, c["top"] + 0.3, "1..*", fontsize=8)
    # dependency: AESFileApp ..> crypto_core
    ax.annotate("", xy=(core["x"], 9.6), xytext=(app["x"] + app["w"], 9.6),
                arrowprops=dict(arrowstyle="->", ls="--", color=INK, lw=1.2))
    ax.text((app["x"] + app["w"] + core["x"]) / 2, 9.85, "\u00abuses\u00bb", ha="center",
            fontsize=8.5, style="italic")
    # dependency: crypto_core ..> CryptoToolError
    ax.annotate("", xy=(base["x"], base["cy"]), xytext=(core["x"] + core["w"], base["cy"]),
                arrowprops=dict(arrowstyle="->", ls="--", color=INK, lw=1.2))
    ax.text(15.9, base["cy"] + 0.3, "\u00abraises\u00bb", ha="center", fontsize=8.5,
            style="italic")
    # inheritance
    for c in (inv, dec):
        ax.annotate("", xy=(c["cx"] if False else base["cx"], base["y0"]),
                    xytext=(c["cx"], c["top"]),
                    arrowprops=dict(arrowstyle="-|>", fc="white", ec=INK, lw=1.2,
                                    mutation_scale=16))
    # external library note
    ax.add_patch(FancyBboxPatch((8.6, 0.6), 6.6, 1.3, boxstyle="round,pad=0,rounding_size=0.1",
                                fc=OK_FILL, ec=OK_EDGE))
    ax.text(11.9, 1.25, "cryptography library\nAESGCM  \u2022  PBKDF2HMAC  \u2022  hashes.SHA256",
            ha="center", va="center", fontsize=9, color=INK)
    ax.annotate("", xy=(11.9, 1.9), xytext=(11.9, core["y0"]),
                arrowprops=dict(arrowstyle="->", ls="--", color=INK, lw=1.2))
    ax.text(12.05, (2.1 + core["y0"]) / 2, "\u00abuses\u00bb", fontsize=8.5, style="italic")
    save(fig, "uml_class.png")


# ---------------------------------------------------------------------------
# 5. Encrypted file format
# ---------------------------------------------------------------------------
def file_format():
    fig, ax = new_canvas(0, 18, 0.9, 6.9, scale=0.6)
    ax.text(9, 6.45, "Encrypted file format (.enc, version 1)", ha="center", fontsize=13,
            weight="bold", color=INK)
    segs = [("MAGIC\n\"AESF\"", "4 B", 1.6, "#cbd5e1", "0"),
            ("VER", "1 B", 1.0, "#cbd5e1", "4"),
            ("ITER", "4 B", 1.5, "#cbd5e1", "5"),
            ("SALT", "16 B", 2.6, "#fde68a", "9"),
            ("NONCE", "12 B", 2.2, "#fde68a", "25"),
            ("CIPHERTEXT", "n B  (same size as file)", 5.3, "#c7d2fe", "37"),
            ("TAG", "16 B", 2.2, "#fecaca", "37+n")]
    x, y, h = 0.8, 2.6, 1.3
    starts = []
    for name, size, w, color, off in segs:
        ax.add_patch(Rectangle((x, y), w, h, fc=color, ec=INK, lw=1.3))
        ax.text(x + w / 2, y + h / 2 + 0.15, name, ha="center", va="center", fontsize=9,
                weight="bold")
        ax.text(x + w / 2, y + 0.2, size, ha="center", va="center", fontsize=7.5,
                color="#334155")
        ax.text(x, y + h + 0.15, off, ha="center", fontsize=8, color="#475569")
        starts.append((x, w))
        x += w

    def bracket(x0, x1, yb, text, color):
        ax.plot([x0, x0, x1, x1], [yb + 0.2, yb, yb, yb + 0.2], color=color, lw=1.5)
        ax.text((x0 + x1) / 2, yb - 0.3, text, ha="center", va="top", fontsize=8.5,
                color=color, linespacing=1.4)

    hx0 = starts[0][0]
    hx1 = starts[4][0] + starts[4][1]
    bracket(hx0, hx1, 2.3, "Header - 37 bytes, stored in clear\n(salt and nonce are not secret)",
            "#475569")
    cx0 = starts[5][0]
    bracket(cx0, cx0 + starts[5][1], 2.3, "Confidentiality:\nAES-256 (counter mode)", "#4338ca")
    tx0 = starts[6][0]
    bracket(tx0, tx0 + starts[6][1], 2.3, "Integrity:\nGCM tag", "#b91c1c")

    ax.annotate("", xy=(hx1 / 2 + 0.4, 4.45), xytext=(tx0 + 1.1, 4.45),
                arrowprops=dict(arrowstyle="-|>", color="#b91c1c", lw=1.2,
                                connectionstyle="arc3,rad=0.15", ls="--"))
    ax.text(9.5, 5.6, "the tag also authenticates the header (passed as AAD)", ha="center",
            fontsize=8.5, color="#b91c1c", style="italic")
    save(fig, "file_format.png")


if __name__ == "__main__":
    flowchart_encrypt()
    flowchart_decrypt()
    architecture()
    uml_class()
    file_format()
