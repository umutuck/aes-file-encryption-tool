# AES File Encryption Tool

Project No. 15, Symmetric Key Cryptography (SENG421 Info and Software Security).

A small desktop application that **encrypts and decrypts small local files** with a password.
It uses **AES-256 in GCM mode**. The key is derived from the password with **PBKDF2-HMAC-SHA256** and a random salt.

> This is a learning prototype. It is not production-ready, and it is not a guarantee of full security.

---

## 1. Requirements

- Python 3.10 or newer (tested on Python 3.13, Windows 11)
- The `cryptography` package
- `tkinter`, which ships with the standard Python installer on Windows

## 2. Installation

```powershell
git clone https://github.com/umutuck/aes-file-encryption-tool.git
cd aes-file-encryption-tool
python -m pip install -r requirements.txt
```

All commands below are run inside the `aes-file-encryption-tool` folder.

## 3. Running the application

```powershell
python app_gui.py
```

## 4. Running the automated tests

```powershell
python -m unittest discover -s tests -v
```

Expected result: `Ran 16 tests ... OK`.

---

## 5. User guide

The switch at the top of the window selects **Encrypt** or **Decrypt** mode. When you choose a file, the mode is selected automatically: files encrypted by this tool open in Decrypt mode, all other files in Encrypt mode.

### Encrypt a file
1. Click **Choose file** and select the file (maximum 50 MB). The `sample_files/` folder has a test file.
2. Type a password of at least 8 characters in **Password**. The strength bar shows an estimate (Weak, Medium or Strong). Click **Show** / **Hide** to check what you typed.
3. Type the same password again in **Confirm password**.
4. Click **Encrypt file** and choose where to save. The default name is `<file>.enc`.
5. When it finishes, a green success message and an entry in the **Activity** log appear. The password fields are cleared automatically.

### Decrypt a file
1. Click **Choose file** and select a `.enc` file. The window switches to Decrypt mode.
2. Type the password. Confirm password is not needed for decryption.
3. Click **Decrypt file** and choose where to save the restored file.

### Error messages
| Situation | Message shown |
|---|---|
| No file selected | "Please select a file first." |
| Password shorter than 8 characters | "Password must be at least 8 characters long." |
| Passwords do not match | "Passwords do not match." |
| Wrong password **or** modified file | "Decryption failed: wrong password, or the file has been modified/corrupted." |
| Not a `.enc` file made by this tool | "This file was not encrypted by this tool (unknown format)." |
| File over 50 MB | "File is too large ... Maximum allowed size is 50 MB." |

If decryption fails, **no output file is written**.

---

## 6. Project structure

```
aes-file-encryption-tool/
├── app_gui.py              # Tkinter interface (input, buttons, log)
├── crypto_core.py          # Security logic: PBKDF2 key derivation, AES-GCM, file format
├── requirements.txt
├── sample_files/           # Test data created by the group
├── tests/
│   └── test_crypto_core.py # 16 automated test cases (TC-01 ... TC-16)
└── docs/
    ├── diagrams/           # Architecture, UML, flowcharts, file format (+ make_diagrams.py)
    ├── screenshots/        # Interface screenshots
    ├── SENG421_Project_Report.docx  # Final report (Word) + .pdf export
    ├── word_report/        # Script that generated the Word report (node + docx)
    ├── report_draft.md     # Project report source (edit this)
    ├── report.pdf          # Generated report: python docs/build_report.py
    ├── build_report.py     # Markdown -> PDF (uses Edge/Chrome, no extra packages)
    ├── test_cases.md       # Test table: expected vs actual
    └── contribution_log.md # Task allocation and contribution log template
```

## 7. How it works (short)

```
password ──► PBKDF2-HMAC-SHA256 (600,000 iterations, random 16-byte salt) ──► 256-bit AES key
file bytes ──► AES-256-GCM (random 12-byte nonce) ──► ciphertext + 16-byte authentication tag

.enc file = [ "AESF" | version | iterations | salt | nonce ] + ciphertext + tag
             └──────────── header (also authenticated) ─────┘
```

## 8. References
- Python `cryptography` documentation, AESGCM and PBKDF2HMAC: https://cryptography.io/
- NIST SP 800-38D, Recommendation for Block Cipher Modes of Operation: GCM
- NIST FIPS 197, Advanced Encryption Standard (AES)
- OWASP Password Storage Cheat Sheet (PBKDF2 iteration count)
- SENG421 lecture slides: Chapter 6-1 Symmetric Key Cryptography; 7.3.4 Password Verification
