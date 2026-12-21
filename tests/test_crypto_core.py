"""
Automated tests for crypto_core.py (Python standard library `unittest`).

Run from the aes_file_tool folder:
    python -m unittest -v

Most tests use a low PBKDF2 iteration count (FAST) so the suite runs quickly;
TC-13 checks the real default iteration count once.
The test IDs (TC-xx) match docs/test_cases.md.
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import crypto_core as cc  # noqa: E402

FAST = 1_000
PASSWORD = "Test#Pass2026"


class CryptoCoreTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def make_file(self, name: str, data: bytes) -> Path:
        p = self.dir / name
        p.write_bytes(data)
        return p

    # ---- Normal operation ------------------------------------------------
    def test_tc01_text_file_roundtrip(self):
        """TC-01 Normal: encrypt then decrypt a text file, original is recovered."""
        original = "Hello AES! Merhaba \u00e7\u015f\u011f\u00fc\u00f6\u0131\n".encode("utf-8") * 50
        src = self.make_file("note.txt", original)
        enc = cc.encrypt_file(src, PASSWORD, iterations=FAST)
        self.assertEqual(enc.name, "note.txt.enc")
        self.assertNotEqual(enc.read_bytes()[cc.HEADER_SIZE:], original)
        dec = cc.decrypt_file(enc, PASSWORD, self.dir / "note_out.txt")
        self.assertEqual(dec.read_bytes(), original)

    def test_tc02_binary_file_roundtrip(self):
        """TC-02 Different input: binary file (e.g. image bytes)."""
        original = os.urandom(200_000)
        src = self.make_file("image.png", original)
        enc = cc.encrypt_file(src, PASSWORD, iterations=FAST)
        dec = cc.decrypt_file(enc, PASSWORD, self.dir / "image_out.png")
        self.assertEqual(dec.read_bytes(), original)

    def test_tc03_empty_file_roundtrip(self):
        """TC-03 Boundary: empty (0-byte) file."""
        src = self.make_file("empty.txt", b"")
        enc = cc.encrypt_file(src, PASSWORD, iterations=FAST)
        self.assertEqual(enc.stat().st_size, cc.HEADER_SIZE + cc.TAG_SIZE)
        dec = cc.decrypt_file(enc, PASSWORD, self.dir / "empty_out.txt")
        self.assertEqual(dec.read_bytes(), b"")

    # ---- Security tests --------------------------------------------------
    def test_tc04_wrong_password(self):
        """TC-04 Wrong secret: decryption fails safely and writes no output."""
        src = self.make_file("secret.txt", b"top secret")
        enc = cc.encrypt_file(src, PASSWORD, iterations=FAST)
        out = self.dir / "should_not_exist.txt"
        with self.assertRaises(cc.DecryptionError):
            cc.decrypt_file(enc, "WrongPassword1", out)
        self.assertFalse(out.exists())

    def test_tc05_tampered_ciphertext(self):
        """TC-05 Integrity: flipping one ciphertext bit is detected (GCM tag)."""
        src = self.make_file("data.txt", b"amount=100")
        enc = cc.encrypt_file(src, PASSWORD, iterations=FAST)
        blob = bytearray(enc.read_bytes())
        blob[cc.HEADER_SIZE] ^= 0x01
        enc.write_bytes(bytes(blob))
        with self.assertRaises(cc.DecryptionError):
            cc.decrypt_file(enc, PASSWORD, self.dir / "out.txt")

    def test_tc06_tampered_header(self):
        """TC-06 Integrity: changing the salt in the header is detected (AAD)."""
        src = self.make_file("data.txt", b"hello")
        enc = cc.encrypt_file(src, PASSWORD, iterations=FAST)
        blob = bytearray(enc.read_bytes())
        blob[10] ^= 0xFF  # inside the salt field
        enc.write_bytes(bytes(blob))
        with self.assertRaises(cc.DecryptionError):
            cc.decrypt_file(enc, PASSWORD, self.dir / "out.txt")

    def test_tc07_truncated_file(self):
        """TC-07 Integrity: a truncated encrypted file is rejected."""
        src = self.make_file("data.txt", b"some content here")
        enc = cc.encrypt_file(src, PASSWORD, iterations=FAST)
        enc.write_bytes(enc.read_bytes()[:-5])
        with self.assertRaises(cc.DecryptionError):
            cc.decrypt_file(enc, PASSWORD, self.dir / "out.txt")

    def test_tc08_same_input_different_ciphertext(self):
        """TC-08 Security: random salt + nonce -> same file/password gives different output."""
        data = b"identical content"
        a = cc.encrypt_bytes(data, PASSWORD, FAST)
        b = cc.encrypt_bytes(data, PASSWORD, FAST)
        self.assertNotEqual(a, b)
        self.assertEqual(cc.decrypt_bytes(a, PASSWORD), cc.decrypt_bytes(b, PASSWORD))

    def test_tc09_password_not_stored_in_file(self):
        """TC-09 Security: neither the password nor the plaintext appears in the output."""
        plaintext = b"CONFIDENTIAL-MARKER-12345"
        blob = cc.encrypt_bytes(plaintext, PASSWORD, FAST)
        self.assertNotIn(PASSWORD.encode(), blob)
        self.assertNotIn(plaintext, blob)

    # ---- Invalid input ---------------------------------------------------
    def test_tc10_missing_file(self):
        """TC-10 Invalid input: file does not exist."""
        with self.assertRaises(cc.InvalidInputError):
            cc.encrypt_file(self.dir / "nope.txt", PASSWORD, iterations=FAST)

    def test_tc11_weak_or_empty_password(self):
        """TC-11 Invalid input: empty / too short / space-padded password."""
        src = self.make_file("a.txt", b"x")
        for bad in ["", "short", " Password123", "Password123 "]:
            with self.subTest(password=repr(bad)):
                with self.assertRaises(cc.InvalidInputError):
                    cc.encrypt_file(src, bad, iterations=FAST)

    def test_tc12_not_an_encrypted_file(self):
        """TC-12 Invalid input: decrypting a normal (non-encrypted) file."""
        src = self.make_file("plain.txt", b"this is just a normal text file, not encrypted")
        self.assertFalse(cc.is_encrypted_file(src))
        with self.assertRaises(cc.DecryptionError):
            cc.decrypt_file(src, PASSWORD, self.dir / "out.txt")

    def test_tc13_default_iterations(self):
        """TC-13 Normal: default 600,000 PBKDF2 iterations are stored and used."""
        blob = cc.encrypt_bytes(b"abc", PASSWORD)
        self.assertEqual(int.from_bytes(blob[5:9], "big"), cc.DEFAULT_ITERATIONS)
        self.assertEqual(cc.decrypt_bytes(blob, PASSWORD), b"abc")

    def test_tc14_file_too_large(self):
        """TC-14 Boundary: files above the size limit are refused."""
        src = self.make_file("big.bin", b"0" * 2048)
        old = cc.MAX_FILE_SIZE
        cc.MAX_FILE_SIZE = 1024
        try:
            with self.assertRaises(cc.InvalidInputError):
                cc.encrypt_file(src, PASSWORD, iterations=FAST)
        finally:
            cc.MAX_FILE_SIZE = old

    def test_tc15_existing_output_not_overwritten(self):
        """TC-15 Safety: an existing output file is not silently overwritten."""
        src = self.make_file("a.txt", b"new data")
        existing = self.make_file("a.txt.enc", b"important old data")
        with self.assertRaises(cc.InvalidInputError):
            cc.encrypt_file(src, PASSWORD, iterations=FAST)
        self.assertEqual(existing.read_bytes(), b"important old data")

    def test_tc16_output_names(self):
        """TC-16 Default output names."""
        self.assertEqual(cc.default_encrypted_name("r.txt").name, "r.txt.enc")
        self.assertEqual(cc.default_decrypted_name("r.txt.enc").name, "r.txt")
        self.assertEqual(cc.default_decrypted_name("r.bin").name, "r.bin.decrypted")


if __name__ == "__main__":
    unittest.main(verbosity=2)
