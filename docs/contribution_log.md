# Task Allocation and Individual Contribution Log

Group size: ___ (3 or 4 members). Fill in the names and update the log every week.

## 1. Module allocation

| Member | Main module | Files | Tests owned | Presentation role |
|---|---|---|---|---|
| Member 1: ____________ | Core security function: key derivation (PBKDF2), AES-GCM encryption/decryption, file format | `crypto_core.py` (`derive_key`, `encrypt_bytes`, `decrypt_bytes`) | TC-04, TC-05, TC-06, TC-08, TC-13 | Explains AES, GCM, salt, nonce, PBKDF2 |
| Member 2: ____________ | User interface (tkinter) | `app_gui.py` | M-01 to M-10 (manual GUI tests) | Live demo of the normal flow |
| Member 3: ____________ | File handling and input validation | `crypto_core.py` (`encrypt_file`, `decrypt_file`, `validate_password`, `_check_*`, `_atomic_write`) | TC-03, TC-07, TC-10, TC-11, TC-12, TC-14, TC-15 | Demo of invalid-input and tampered-file cases |
| Member 4: ____________ *(if 4 members)* | Testing and documentation | `tests/`, `README.md`, `docs/` | TC-01, TC-02, TC-09, TC-16; test report | Presents test results and limitations |

> With **3 members**, Member 3 also takes testing, and all members share the documentation.

## 2. Weekly progress log

| Week | Date | Member | Work done | Evidence (commit / file / screenshot) |
|---|---|---|---|---|
| 1 | | All | Topic selected (No. 15), problem statement, objectives, interface sketch, library choice | Week 1 proposal |
| 2 | | Member 1 | Core AES-GCM + PBKDF2 implemented and tested with sample data | `crypto_core.py` v1 |
| 3 | | Member 2 | GUI completed | `app_gui.py`, screenshots |
| 3 | | Member 3 | Validation, file handling, error messages | |
| 4 | | Member 4 | Automated tests, test table, README, report | `tests/`, `docs/` |
| 4 | | All | Demo rehearsal, final report | Demo video |

## 3. Version history (git)

The guideline asks for commit or progress evidence for each member. Suggested workflow:

1. One member creates a **private** GitHub repository, pushes this folder and adds the others as collaborators.
2. Each member sets their own name before committing: `git config user.name "Your Name"`.
3. Each member commits **their own module's changes** with clear messages, for example `gui: add password strength meter` or `tests: add tampered header case`.
4. At the end, export the history for the report: `git log --pretty=format:"%h %ad %an %s" --date=short > docs/git_log.txt`.


