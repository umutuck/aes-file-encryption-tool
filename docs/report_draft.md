# AES File Encryption Tool

**Document:** Project Report
**Course:** SENG421 Info and Software Security
**Lecturer:** Dr Aisyah Binti Mat Jasin
**Project title:** No. 15, AES File Encryption Tool (Symmetric Key Cryptography)
**Group members:** ____________ / ____________ / ____________ / ____________
**Submission date:** ____________

---

## 1. Problem statement

Students and office users often keep small sensitive files on laptops and USB drives, such as assignment drafts, notes and scanned forms. If the device is lost or shared, anyone can open those files. Normal operating-system access control (Chapter: OS Security) does not help once the file is copied to another machine.

This project builds a simple desktop tool that **encrypts a file with a password**, so the copied file is unreadable without the password. The tool also **detects whether the encrypted file was modified**.

**Target user:** a non-expert user who wants to protect a few small local files (up to 50 MB) without learning cryptography.

## 2. Objectives (measurable)

1. Encrypt any small file (text or binary, 0 B to 50 MB) using AES-256 and a password-derived key.
2. Decrypt the file back to a **byte-for-byte identical** copy when the correct password is given.
3. Reject a wrong password **and** any modified encrypted file with a safe error message, without writing output.
4. Validate all user input (missing file, weak password, mismatched passwords, wrong file type, size limit).
5. Never display or store the password or the key.
6. Pass at least 5 documented test cases, including invalid-input, wrong-password and tampering tests. We have 16 automated and 10 manual tests.

## 3. Security concept and algorithm selection

### 3.1 Why symmetric cryptography (AES)?
The same person encrypts and decrypts the file, so one shared secret, the password, is enough. Public-key cryptography is not needed. AES is the current standard iterated block cipher (FIPS 197). It replaced DES, whose 56-bit key is too short (Chapter 6-1, 3.2). We use a **256-bit key** (AES-256, 14 rounds of ByteSub, ShiftRow, MixColumn and AddRoundKey).

### 3.2 Why GCM mode and not ECB?
AES encrypts one 128-bit block at a time, so a **mode of operation** is needed for a whole file (Chapter 6-1, 3.4, Block Cipher Modes).

- **ECB** encrypts every block independently. Identical plaintext blocks give identical ciphertext blocks, so patterns in the file leak. ECB also gives no integrity.
- **GCM (Galois/Counter Mode)** runs AES in counter mode. AES encrypts a counter and the output is XORed with the plaintext, just like a stream-cipher keystream (Chapter 6-1, section 2). GCM also computes a 16-byte **authentication tag** over the ciphertext and the header.

So GCM gives us two properties:

| Property | How it is achieved |
|---|---|
| **Confidentiality** | AES-256 in counter mode with a random 96-bit nonce |
| **Integrity** | 128-bit GCM authentication tag. Changing even 1 bit makes decryption fail |

### 3.3 Turning a password into a key: PBKDF2 + salt
A password is not a 256-bit key. Using a fast hash such as `SHA-256(password)` would allow very fast guessing (the forward search attack in Week 9). We therefore use **PBKDF2-HMAC-SHA256**:

- **600,000 iterations**, the OWASP recommendation. Every password guess now costs 600,000 hash computations.
- **Random 16-byte salt per file.** As in the Week 9 salted-password slides, the same password gives a different key for every file. Precomputed dictionaries become useless, and an attacker must start over for every file. The salt is not secret, so it is stored in the file header.

Password search space (Week 10): a password of length L over N possible characters has N^L possibilities. The GUI shows this estimate in bits (`L × log2(N)`) to encourage strong passwords. The minimum length is 8 characters.

### 3.4 Library
Python **`cryptography`** package (`AESGCM`, `PBKDF2HMAC`), with random values from `secrets.token_bytes` (a cryptographically secure RNG). AES and SHA-256 are **not** implemented from scratch, as required by the guideline.

## 4. System design

All diagrams are generated from `docs/diagrams/make_diagrams.py`. Run `python docs/diagrams/make_diagrams.py` to regenerate them after a design change.

### 4.1 Architecture
The application has two layers. The **presentation layer** (`app_gui.py`) only collects input and shows results. The **security layer** (`crypto_core.py`) holds all cryptography and can be tested without the GUI. The GUI never handles the AES key.

![System architecture](diagrams/architecture.png)

### 4.2 UML class diagram
`AESFileApp` uses the functions of the `crypto_core` module. All errors share one base class, `CryptoToolError`, so the GUI can catch them in one place and show the message safely.

![UML class diagram](diagrams/uml_class.png)

### 4.3 Encryption flowchart
All input is validated **before** any cryptographic work is done. A new random salt and nonce are generated for every encryption.

![Encryption flowchart](diagrams/flowchart_encrypt.png)

### 4.4 Decryption flowchart
The authentication tag is verified **before** anything is written. A wrong password and a modified file give the same message, so an attacker learns nothing about which one happened.

![Decryption flowchart](diagrams/flowchart_decrypt.png)

### 4.5 Encrypted file format
The salt and nonce are not secret, so they are stored in the file header. The header is passed to GCM as associated data (AAD), so changing it is also detected.

![Encrypted file format](diagrams/file_format.png)

### 4.6 Input / output design
| Input | Validation | Output |
|---|---|---|
| File path | Must exist, be a regular file, and be at most 50 MB | `<file>.enc` (encrypt) or the original file (decrypt) |
| Password | At least 8 characters, no leading or trailing spaces | Never shown, logged or stored. Fields are cleared after use |
| Confirm password (encrypt only) | Must match the password | None |
| Output location | Must differ from the input. Overwriting is confirmed by the save dialog | Atomic write (temp file + rename) |

### 4.7 User interface
The interface has a mode switch (Encrypt / Decrypt), a file card that recognises encrypted files, masked password fields with a strength meter, one main action button and an activity log.

| Encrypt mode | Decrypt mode |
|---|---|
| ![Encrypt mode](screenshots/interface_encrypt.png) | ![Decrypt mode](screenshots/interface_decrypt.png) |

## 5. Implementation highlights

- **Secure randomness:** `secrets.token_bytes()` for the salt and nonce. A new salt and nonce are made for every encryption, so a nonce is never reused with the same key.
- **Header authentication:** the header is passed as GCM *associated data*. An attacker cannot change the salt, nonce or iteration count without detection (test TC-06).
- **Safe error handling:** wrong password and tampering produce the same message. The tool does not tell an attacker which one happened.
- **No partial output:** decryption checks the tag *before* writing anything, and files are written atomically (temp file + rename).
- **No secrets in the UI:** passwords are masked, never logged, and cleared after each operation. No passwords or keys are hard-coded.
- **Responsive GUI:** PBKDF2 is slow on purpose, so the work runs in a background thread with a progress bar.

## 6. Testing and results
See `docs/test_cases.md` for the full table. Summary:

| Category | Test IDs | Result |
|---|---|---|
| Normal operation | TC-01, TC-13, TC-16 | PASS |
| Different inputs / boundary | TC-02, TC-03, TC-14 | PASS |
| Wrong secret | TC-04 | PASS |
| Integrity / tampering | TC-05, TC-06, TC-07 | PASS |
| Security properties | TC-08, TC-09, TC-15 | PASS |
| Invalid input | TC-10, TC-11, TC-12 | PASS |

16 out of 16 automated tests passed. Add the manual GUI test screenshots here.

## 7. Limitations
- This is a **prototype**. It is not production-ready and has not been audited.
- The whole file is loaded into memory, which is why there is a 50 MB limit.
- Security depends on the password. A weak password can still be guessed offline. PBKDF2 only slows guessing down.
- Python cannot reliably wipe the password or key from memory after use.
- The original plaintext file is **not** deleted after encryption. The user must delete it, and normal deletion is not secure erasure.
- If the password is forgotten, the file cannot be recovered. There is no backdoor.
- Memory-hard KDFs such as Argon2id or scrypt are stronger against GPU guessing. PBKDF2 was chosen because it is in the course slides and is widely supported.

## 8. References
1. NIST FIPS 197, *Advanced Encryption Standard (AES)*, 2001 (updated 2023).
2. NIST SP 800-38D, *Recommendation for Block Cipher Modes of Operation: Galois/Counter Mode (GCM) and GMAC*, 2007.
3. NIST SP 800-132, *Recommendation for Password-Based Key Derivation*, 2010.
4. OWASP, *Password Storage Cheat Sheet*.
5. Python Cryptographic Authority, *cryptography documentation*, https://cryptography.io/
6. SENG421 lecture slides: Chapter 6-1 *Symmetric Key Cryptography*; 7.3.4 *Password Verification*; *Authentication: password search space*.


> Edit this statement so it matches how your group actually worked before submitting.
