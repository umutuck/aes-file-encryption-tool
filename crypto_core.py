"""
crypto_core.py - Core security module of the AES File Encryption Tool.

Security design (summary)
-------------------------
* Cipher      : AES-256 in GCM mode (Galois/Counter Mode).
                - AES is the block cipher taught in the course (Chapter 6-1, 3.3).
                - GCM is used instead of ECB because ECB encrypts identical
                  plaintext blocks into identical ciphertext blocks (patterns leak).
                - GCM is an *authenticated* mode: it also produces a 16-byte
                  authentication tag, so any change to the encrypted file is
                  detected during decryption (integrity).
* Key         : The AES key is never typed by the user. It is derived from the
                user's password with PBKDF2-HMAC-SHA256 (Week 9: "use a dedicated
                password hashing algorithm such as ... PBKDF2").
* Salt        : 16 random bytes per file. The same password therefore gives a
                different key for every file, so precomputed dictionaries are
                useless (Week 9: salted password hashing).
* Nonce (IV)  : 12 random bytes per encryption. It must never repeat with the
                same key.
* Library     : Python `cryptography` package (no AES written from scratch).

Encrypted file format (version 1)
---------------------------------
    offset  size  field
    0       4     MAGIC  b"AESF"           (identifies our files)
    4       1     VERSION = 1
    5       4     PBKDF2 iterations (big-endian unsigned int)
    9       16    salt
    25      12    nonce
    37      ...   ciphertext + 16-byte GCM tag

The 37-byte header is passed to GCM as "associated data", so the header is
also protected: changing the salt, nonce or iteration count makes
decryption fail, just like changing the ciphertext.
"""

from __future__ import annotations

import os
import secrets
import struct
import tempfile
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
MAGIC = b"AESF"
FORMAT_VERSION = 1
SALT_SIZE = 16              # bytes (128 bits)
NONCE_SIZE = 12             # bytes (96 bits) - recommended size for GCM
KEY_SIZE = 32               # bytes (256 bits) -> AES-256
TAG_SIZE = 16               # bytes, appended by AESGCM to the ciphertext

DEFAULT_ITERATIONS = 600_000    # OWASP 2023 recommendation for PBKDF2-HMAC-SHA256
MIN_ITERATIONS = 1_000          # lower values only accepted for unit tests
MAX_ITERATIONS = 5_000_000      # refuse absurd values from a damaged header

MIN_PASSWORD_LENGTH = 8
MAX_FILE_SIZE = 50 * 1024 * 1024    # 50 MB - "small local files" scope
ENCRYPTED_EXTENSION = ".enc"

_HEADER_FORMAT = ">4sBI16s12s"      # magic, version, iterations, salt, nonce
HEADER_SIZE = struct.calcsize(_HEADER_FORMAT)   # 37


# ---------------------------------------------------------------------------
# Exceptions - the GUI shows their messages directly to the user, so the
# messages must be helpful and must never contain the password or key.
# ---------------------------------------------------------------------------
class CryptoToolError(Exception):
    """Base class for all errors raised by this module."""


class InvalidInputError(CryptoToolError):
    """Bad user input: missing file, weak password, file too large, ..."""


class DecryptionError(CryptoToolError):
    """Wrong password, or the encrypted file was modified/corrupted."""


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------
def validate_password(password: str) -> None:
    """Raise InvalidInputError if the password does not meet the minimum rules."""
    if not isinstance(password, str) or password == "":
        raise InvalidInputError("Password must not be empty.")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise InvalidInputError(
            f"Password must be at least {MIN_PASSWORD_LENGTH} characters long."
        )
    if password.strip() != password:
        raise InvalidInputError("Password must not start or end with spaces.")


def password_strength(password: str) -> tuple[str, int]:
    """
    Rough strength estimate used only for user feedback in the GUI.

    Search space = (number of possible characters) ^ (length)   (Week 10 slides)
    Returned value: (label, estimated bits) where bits = log2(search space).
    """
    import math

    if not password:
        return ("Empty", 0)
    charset = 0
    if any(c.islower() for c in password):
        charset += 26
    if any(c.isupper() for c in password):
        charset += 26
    if any(c.isdigit() for c in password):
        charset += 10
    if any(not c.isalnum() for c in password):
        charset += 33
    bits = int(len(password) * math.log2(max(charset, 2)))
    if len(password) < MIN_PASSWORD_LENGTH or bits < 40:
        label = "Weak"
    elif bits < 60:
        label = "Medium"
    else:
        label = "Strong"
    return (label, bits)


def _check_input_file(path: Path) -> None:
    if not path.exists():
        raise InvalidInputError(f"File not found: {path}")
    if not path.is_file():
        raise InvalidInputError(f"Not a regular file: {path}")
    size = path.stat().st_size
    if size > MAX_FILE_SIZE:
        raise InvalidInputError(
            f"File is too large ({size / 1_048_576:.1f} MB). "
            f"Maximum allowed size is {MAX_FILE_SIZE // 1_048_576} MB."
        )


def _check_output_file(in_path: Path, out_path: Path, overwrite: bool) -> None:
    if in_path.resolve() == out_path.resolve():
        raise InvalidInputError("Output file must be different from the input file.")
    if out_path.exists() and not overwrite:
        raise InvalidInputError(f"Output file already exists: {out_path}")
    if not out_path.parent.exists():
        raise InvalidInputError(f"Output folder does not exist: {out_path.parent}")


def is_encrypted_file(path: str | os.PathLike) -> bool:
    """True if the file starts with our MAGIC bytes (i.e. made by this tool)."""
    try:
        with open(path, "rb") as f:
            return f.read(len(MAGIC)) == MAGIC
    except OSError:
        return False


# ---------------------------------------------------------------------------
# Key derivation
# ---------------------------------------------------------------------------
def derive_key(password: str, salt: bytes, iterations: int = DEFAULT_ITERATIONS) -> bytes:
    """Derive a 256-bit AES key from a password with PBKDF2-HMAC-SHA256."""
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=KEY_SIZE,
        salt=salt,
        iterations=iterations,
    )
    return kdf.derive(password.encode("utf-8"))


# ---------------------------------------------------------------------------
# In-memory encryption / decryption
# ---------------------------------------------------------------------------
def encrypt_bytes(data: bytes, password: str, iterations: int = DEFAULT_ITERATIONS) -> bytes:
    """Encrypt `data` and return header + ciphertext + tag."""
    validate_password(password)
    if not MIN_ITERATIONS <= iterations <= MAX_ITERATIONS:
        raise InvalidInputError("Invalid PBKDF2 iteration count.")

    salt = secrets.token_bytes(SALT_SIZE)       # cryptographically secure RNG
    nonce = secrets.token_bytes(NONCE_SIZE)
    key = derive_key(password, salt, iterations)

    header = struct.pack(_HEADER_FORMAT, MAGIC, FORMAT_VERSION, iterations, salt, nonce)
    ciphertext_and_tag = AESGCM(key).encrypt(nonce, data, header)  # header = AAD
    return header + ciphertext_and_tag


def decrypt_bytes(blob: bytes, password: str) -> bytes:
    """Verify and decrypt data produced by encrypt_bytes()."""
    if not password:
        raise InvalidInputError("Password must not be empty.")
    if len(blob) < HEADER_SIZE + TAG_SIZE:
        raise DecryptionError("File is too short to be a valid encrypted file.")

    header = blob[:HEADER_SIZE]
    magic, version, iterations, salt, nonce = struct.unpack(_HEADER_FORMAT, header)

    if magic != MAGIC:
        raise DecryptionError("This is not a file encrypted by AES File Encryption Tool.")
    if version != FORMAT_VERSION:
        raise DecryptionError(f"Unsupported file format version: {version}.")
    if not MIN_ITERATIONS <= iterations <= MAX_ITERATIONS:
        raise DecryptionError("File header is corrupted (invalid iteration count).")

    key = derive_key(password, salt, iterations)
    try:
        return AESGCM(key).decrypt(nonce, blob[HEADER_SIZE:], header)
    except InvalidTag:
        # GCM cannot tell *why* the tag failed, and we deliberately do not
        # guess: both cases are reported with one safe message.
        raise DecryptionError(
            "Decryption failed: wrong password, or the file has been modified/corrupted."
        ) from None


# ---------------------------------------------------------------------------
# File-level API (used by the GUI)
# ---------------------------------------------------------------------------
def default_encrypted_name(in_path: str | os.PathLike) -> Path:
    """report.txt -> report.txt.enc"""
    p = Path(in_path)
    return p.with_name(p.name + ENCRYPTED_EXTENSION)


def default_decrypted_name(in_path: str | os.PathLike) -> Path:
    """report.txt.enc -> report.txt ; other names get a '.decrypted' suffix."""
    p = Path(in_path)
    if p.name.lower().endswith(ENCRYPTED_EXTENSION) and len(p.name) > len(ENCRYPTED_EXTENSION):
        return p.with_name(p.name[: -len(ENCRYPTED_EXTENSION)])
    return p.with_name(p.name + ".decrypted")


def _atomic_write(out_path: Path, data: bytes) -> None:
    """Write to a temp file first, then rename: no half-written output on errors."""
    fd, tmp_name = tempfile.mkstemp(dir=out_path.parent, prefix=".tmp_aesf_")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(tmp_name, out_path)
    except BaseException:
        if os.path.exists(tmp_name):
            os.remove(tmp_name)
        raise


def encrypt_file(
    in_path: str | os.PathLike,
    password: str,
    out_path: str | os.PathLike | None = None,
    overwrite: bool = False,
    iterations: int = DEFAULT_ITERATIONS,
) -> Path:
    """Encrypt a file. Returns the path of the encrypted output file."""
    validate_password(password)
    src = Path(in_path)
    _check_input_file(src)
    dst = Path(out_path) if out_path else default_encrypted_name(src)
    _check_output_file(src, dst, overwrite)

    data = src.read_bytes()
    _atomic_write(dst, encrypt_bytes(data, password, iterations))
    return dst


def decrypt_file(
    in_path: str | os.PathLike,
    password: str,
    out_path: str | os.PathLike | None = None,
    overwrite: bool = False,
) -> Path:
    """Decrypt a file. Nothing is written if the password is wrong or the file was modified."""
    if not password:
        raise InvalidInputError("Password must not be empty.")
    src = Path(in_path)
    _check_input_file(src)
    dst = Path(out_path) if out_path else default_decrypted_name(src)
    _check_output_file(src, dst, overwrite)

    plaintext = decrypt_bytes(src.read_bytes(), password)   # raises before writing
    _atomic_write(dst, plaintext)
    return dst
