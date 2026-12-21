# Test Cases: AES File Encryption Tool

All automated cases are in `tests/test_crypto_core.py`. Run them with `python -m unittest discover -s tests -v`.
Manual GUI tests (M-xx) should be done during the demo, with a screenshot of each one for the report.

Test password used: `Test#Pass2026`. This is test data only, not a real password.

## A. Automated tests

| ID | Category | Description | Input | Expected result | Actual result | Status |
|---|---|---|---|---|---|---|
| TC-01 | Normal operation | Encrypt then decrypt a text file | UTF-8 text file with Turkish characters | Decrypted file is identical to the original; `.enc` content differs from the original | As expected | PASS |
| TC-02 | Different inputs | Binary file round trip | 200 KB random bytes (`image.png`) | Identical after decrypt | As expected | PASS |
| TC-03 | Boundary | Empty file | 0-byte file | Encrypts to 53 bytes (37 header + 16 tag); decrypts to an empty file | As expected | PASS |
| TC-04 | **Wrong secret** | Decrypt with the wrong password | Password `WrongPassword1` | `DecryptionError`, **no output file created** | As expected | PASS |
| TC-05 | **Integrity / tampering** | Flip 1 bit of the ciphertext | Modified `.enc` | `DecryptionError` (GCM tag check fails) | As expected | PASS |
| TC-06 | **Integrity / tampering** | Change the salt in the header | Modified header byte | `DecryptionError` (header is authenticated as AAD) | As expected | PASS |
| TC-07 | Integrity | Truncated encrypted file | Last 5 bytes removed | `DecryptionError` | As expected | PASS |
| TC-08 | Security | Same file and same password encrypted twice | Same input twice | Two different ciphertexts (random salt + nonce); both decrypt correctly | As expected | PASS |
| TC-09 | Security | Password and plaintext not stored in the output | Marker text | Neither the password nor the plaintext bytes appear in the `.enc` file | As expected | PASS |
| TC-10 | **Invalid input** | Missing file | Non-existent path | `InvalidInputError: File not found` | As expected | PASS |
| TC-11 | **Invalid input** | Weak or empty password | `""`, `"short"`, leading or trailing spaces | `InvalidInputError` with a helpful message | As expected | PASS |
| TC-12 | **Invalid input** | Decrypt a normal (non-encrypted) file | Plain `.txt` | `DecryptionError: not a file encrypted by ...` | As expected | PASS |
| TC-13 | Normal | Default key-derivation strength | Default settings | Header stores 600,000 iterations; round trip works | As expected | PASS |
| TC-14 | Boundary | File larger than the size limit | File above the limit | `InvalidInputError: File is too large` | As expected | PASS |
| TC-15 | Safety | Existing output not overwritten | `a.txt.enc` already exists | Error; the existing file is unchanged | As expected | PASS |
| TC-16 | Normal | Default output names | `r.txt`, `r.txt.enc` | `r.txt.enc`, `r.txt` | As expected | PASS |

Run result (2026-12-20, Python 3.13, Windows 11): **Ran 16 tests, OK**.

## B. Manual GUI tests for the demo

| ID | Steps | Expected result | Actual result | Screenshot |
|---|---|---|---|---|
| M-01 | Select `sample_files/sample_note.txt`, password `Test#Pass2026` twice, Encrypt | Success dialog; `sample_note.txt.enc` created; password fields cleared | | |
| M-02 | Open the `.enc` file in Notepad | Unreadable binary content, starting with `AESF` | | |
| M-03 | Select the `.enc` file, correct password, Decrypt | Restored file identical to the original | | |
| M-04 | Decrypt with a wrong password | Error dialog "wrong password, or the file has been modified"; no file written | | |
| M-05 | Open the `.enc` in Notepad, change one character, save, then Decrypt with the correct password | Same error message: tampering detected | | |
| M-06 | Click Encrypt with no file selected | "Please select a file first." | | |
| M-07 | Type a 5-character password, then Encrypt | "Password must be at least 8 characters long." | | |
| M-08 | Type different passwords in the two fields | "Passwords do not match." | | |
| M-09 | Select a normal `.txt` file and Decrypt | "This file was not encrypted by this tool (unknown format)." | | |
| M-10 | Check the activity log after all tests | The password never appears in the log | | |
