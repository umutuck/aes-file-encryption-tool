// Builds the SENG421 project report (.docx) in the style of the HKU report template.
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell, WidthType,
  AlignmentType, HeadingLevel, BorderStyle, ShadingType, LevelFormat, TableOfContents,
  SequentialIdentifier, Footer, PageNumber, NumberFormat, TabStopType, VerticalAlign,
  TableLayoutType,
} = require("docx");

// Usage (from the aes_file_tool folder, once: npm install docx):
//   node docs/word_report/build_report_docx.js
// Then open the .docx in Word and press Ctrl+A, F9 to update the table of contents and lists.
const ROOT = process.argv[2] || path.resolve(__dirname, "..", "..");
const OUT = process.argv[3] || path.join(ROOT, "docs", "SENG421_Project_Report.docx");
const LOGO = process.argv[4] || path.join(__dirname, "hku_logo.jpg");
const PAGES = process.env.PAGES || "20";
const DOCS = path.join(ROOT, "docs");

const TW = 8504;                        // text width in DXA (A4, left 2268, right 1134)
const MEMBERS = ["Umut ÜCÜK", "Ahmet HÜSEYİN", "Şemsi BELLİ", "Gülendam ÇELİKKOL"];
const MEMBERS_TR = ["ÜCÜK UMUT", "HÜSEYİN AHMET", "BELLİ ŞEMSİ", "ÇELİKKOL GÜLENDAM"];
const TITLE = "AES FILE ENCRYPTION TOOL: A DESKTOP APPLICATION FOR PASSWORD-BASED ENCRYPTION OF SMALL LOCAL FILES";
const TITLE_TR = "AES DOSYA ŞİFRELEME ARACI: KÜÇÜK YEREL DOSYALARIN PAROLA TABANLI ŞİFRELENMESİ İÇİN BİR MASAÜSTÜ UYGULAMASI";

// ---------------------------------------------------------------- helpers
function runs(text, base = {}) {
  // **bold**, *italic*, `code`
  const out = [];
  const re = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g;
  let last = 0, m;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(new TextRun({ text: text.slice(last, m.index), ...base }));
    const t = m[0];
    if (t.startsWith("**")) out.push(new TextRun({ text: t.slice(2, -2), ...base, bold: true }));
    else if (t.startsWith("`")) out.push(new TextRun({ text: t.slice(1, -1), ...base, font: "Courier New", size: (base.size || 24) - 2 }));
    else out.push(new TextRun({ text: t.slice(1, -1), ...base, italics: true }));
    last = m.index + t.length;
  }
  if (last < text.length) out.push(new TextRun({ text: text.slice(last), ...base }));
  return out;
}

const BODY = { spacing: { line: 360, after: 120 }, alignment: AlignmentType.JUSTIFIED };
const P = (text, opts = {}) => new Paragraph({ ...BODY, ...opts, children: runs(text) });
const H1 = (text) => new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: true, children: [new TextRun(text)] });
const H2 = (text) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(text)] });
const C = (text, opts = {}) => new Paragraph({ alignment: AlignmentType.CENTER, ...opts, children: runs(text, opts.run || {}) });

function bullets(items) {
  return items.map((t) => new Paragraph({
    numbering: { reference: "bullets", level: 0 },
    spacing: { line: 360, after: 60 }, alignment: AlignmentType.JUSTIFIED, children: runs(t),
  }));
}
let numInstance = 0;
function numbered(items) {
  numInstance += 1;
  return items.map((t) => new Paragraph({
    numbering: { reference: "numbers", level: 0, instance: numInstance },
    spacing: { line: 360, after: 60 }, alignment: AlignmentType.JUSTIFIED, children: runs(t),
  }));
}
function code(lines) {
  return lines.map((l, i) => new Paragraph({
    spacing: { line: 240, before: i === 0 ? 60 : 0, after: i === lines.length - 1 ? 180 : 0 },
    indent: { left: 360 },
    shading: { type: ShadingType.CLEAR, color: "auto", fill: "F2F2F2" },
    children: [new TextRun({ text: l, font: "Courier New", size: 20 })],
  }));
}

function caption(kind, text) {
  return new Paragraph({
    style: kind === "Table" ? "TableCaption" : "FigureCaption",
    children: [new TextRun(`${kind} `), new SequentialIdentifier(kind), new TextRun(`. ${text}`)],
  });
}

const border = { style: BorderStyle.SINGLE, size: 4, color: "808080" };
const borders = { top: border, bottom: border, left: border, right: border };
function cell(text, width, header = false) {
  return new TableCell({
    width: { size: width, type: WidthType.DXA }, borders,
    shading: header ? { type: ShadingType.CLEAR, color: "auto", fill: "D9D9D9" } : undefined,
    margins: { top: 60, bottom: 60, left: 100, right: 100 },
    verticalAlign: VerticalAlign.CENTER,
    children: String(text).split("\n").map((line) => new Paragraph({
      spacing: { line: 240, after: 0 }, keepNext: header,
      children: runs(line, { size: 20, ...(header ? { bold: true } : {}) }),
    })),
  });
}
function table(headers, rows, widths) {
  const sum = widths.reduce((a, b) => a + b, 0);
  if (sum !== TW) throw new Error(`table widths ${sum} != ${TW}: ${headers}`);
  return new Table({
    width: { size: TW, type: WidthType.DXA }, columnWidths: widths, alignment: AlignmentType.CENTER,
    layout: TableLayoutType.FIXED,
    rows: [
      new TableRow({ tableHeader: true, children: headers.map((h, i) => cell(h, widths[i], true)) }),
      ...rows.map((r) => new TableRow({ cantSplit: true, children: r.map((c, i) => cell(c, widths[i])) })),
    ],
  });
}

function image(file, width, height) {
  return new ImageRun({ type: path.extname(file).slice(1).replace("jpg", "jpg"), data: fs.readFileSync(file), transformation: { width, height } });
}
function figure(file, maxW, maxH, text) {
  const { w, h } = pngSize(file);
  let width = maxW, height = Math.round((h * maxW) / w);
  if (height > maxH) { height = maxH; width = Math.round((w * maxH) / h); }
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 120, after: 60 }, children: [image(file, width, height)] }),
    caption("Figure", text),
  ];
}
function pngSize(file) {
  const b = fs.readFileSync(file);
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) };
}
const spaced = (arr) => arr.flatMap((x) => (x instanceof Table ? [x, new Paragraph({ spacing: { after: 120 }, children: [] })] : [x]));
const footer = () => new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ children: [PageNumber.CURRENT] })] })] });
const listTitle = (text, pageBreak = true) => new Paragraph({
  alignment: AlignmentType.CENTER, pageBreakBefore: pageBreak, spacing: { before: pageBreak ? 0 : 720, after: 360 },
  children: [new TextRun({ text, bold: true, size: 28 })],
});
const D = (p) => path.join(DOCS, p);

// ---------------------------------------------------------------- cover (section 1)
const cover = [
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 240, after: 240 }, children: [image(LOGO, 170, 161)] }),
  ...["HASAN KALYONCU UNIVERSITY", "FACULTY OF ENGINEERING", "SOFTWARE ENGINEERING DEPARTMENT"].map((t) =>
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 60 }, children: [new TextRun({ text: t, bold: true, size: 28 })] })),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 1300, line: 360 }, children: [new TextRun({ text: TITLE, bold: true, size: 28 })] }),
  ...["COURSE PROJECT REPORT", "IN", "SENG421 INFO AND SOFTWARE SECURITY", "BY", ...MEMBERS].map((t, i) =>
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: i === 0 ? 1300 : 0, after: 120 }, children: [new TextRun({ text: t, bold: true })] })),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 1000 }, children: [new TextRun({ text: "DECEMBER 2026", bold: true })] }),
];

// ---------------------------------------------------------------- front matter (section 2)
const front = [
  new Paragraph({ ...BODY, spacing: { before: 3400, line: 360, after: 120 }, children: [new TextRun(
    "I hereby declare that all information in this document has been obtained and presented in accordance with academic rules and ethical conduct. I also declare that, as required by these rules and conduct, I have fully cited and referenced all material and results that are not original to this work.")] }),
  ...MEMBERS.map((n, i) => new Paragraph({ alignment: AlignmentType.RIGHT, spacing: { before: i === 0 ? 720 : 0, after: 120 }, children: [new TextRun({ text: n, bold: true })] })),

  // ABSTRACT
  H1("ABSTRACT"),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 240 }, indent: { left: 360, right: 360 }, children: [new TextRun({ text: TITLE, bold: true })] }),
  ...MEMBERS.map((n) => new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 60 }, children: [new TextRun({ text: n, bold: true })] })),
  C("Course Project in SENG421 Info and Software Security"),
  C("Lecturer: Dr Aisyah Binti Mat Jasin"),
  C(`December 2026, ${PAGES} pages`, { spacing: { after: 360 } }),
  P("Small sensitive files, such as notes, assignment drafts and scanned forms, are often kept on laptops and USB drives that can easily be lost or shared. The access control of the operating system does not protect a file once it is copied to another device. This project presents the AES File Encryption Tool, a small desktop application that encrypts and decrypts local files of up to 50 MB with a password, so that a lost or copied file cannot be read without the password and any change to the encrypted file is detected."),
  P("The application was developed in Python with the standard cryptography library and a tkinter interface. Files are encrypted with AES-256 in Galois/Counter Mode (GCM), which provides confidentiality and integrity together. The key is derived from the password with PBKDF2-HMAC-SHA256, using a new random 16-byte salt and 600,000 iterations, and a new random nonce is used for every encryption. The salt, the nonce and the iteration count are stored in a small file header, which is also authenticated by GCM. The interface validates all inputs, shows the estimated password strength, never displays or logs the password, and clears the password fields after every operation."),
  P("The security layer was tested with 16 automated test cases covering normal operation, boundary cases, wrong passwords, three kinds of tampering and invalid inputs. All tests passed: the original files were restored byte for byte, and every wrong password and every modification was detected without writing any output. The prototype is a learning project and is not claimed to be production-ready; its main limitations are the 50 MB size limit and its dependence on the strength of the user’s password."),
  new Paragraph({ spacing: { before: 240 }, children: [new TextRun({ text: "Key Words: ", bold: true }), new TextRun("AES, Galois/Counter Mode, PBKDF2, password-based encryption, file encryption, symmetric key cryptography")] }),

  // ÖZET
  H1("ÖZET"),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 240 }, indent: { left: 360, right: 360 }, children: [new TextRun({ text: TITLE_TR, bold: true })] }),
  ...MEMBERS_TR.map((n) => C(n)),
  C("Ders Projesi, SENG421 Bilgi ve Yazılım Güvenliği"),
  C("Ders Sorumlusu: Dr. Aisyah Binti Mat Jasin"),
  C(`Aralık 2026, ${PAGES} sayfa`, { spacing: { after: 360 } }),
  P("Notlar, ödev taslakları ve taranmış formlar gibi küçük ama hassas dosyalar, kolayca kaybolabilen veya başkalarıyla paylaşılan dizüstü bilgisayarlarda ve USB belleklerde saklanır. İşletim sisteminin erişim denetimi, dosya başka bir cihaza kopyalandıktan sonra onu korumaz. Bu projede, 50 MB’a kadar olan yerel dosyaları parolayla şifreleyen ve çözen küçük bir masaüstü uygulaması olan AES Dosya Şifreleme Aracı (AES File Encryption Tool) sunulmaktadır. Böylece kaybolan veya kopyalanan bir dosya parola olmadan okunamaz ve şifreli dosyada yapılan her değişiklik fark edilir."),
  P("Uygulama Python ile, standart cryptography kütüphanesi ve tkinter arayüzü kullanılarak geliştirilmiştir. Dosyalar, gizlilik ve bütünlüğü birlikte sağlayan Galois/Counter Mode (GCM) kipinde AES-256 ile şifrelenir. Anahtar, her dosya için yeni üretilen 16 baytlık rastgele bir tuz (salt) ve 600.000 tekrar ile PBKDF2-HMAC-SHA256 kullanılarak paroladan türetilir; her şifrelemede yeni bir rastgele nonce kullanılır. Tuz, nonce ve tekrar sayısı, GCM tarafından da doğrulanan küçük bir dosya başlığında saklanır. Arayüz tüm girdileri doğrular, parolanın tahmini gücünü gösterir, parolayı hiçbir zaman göstermez veya kaydetmez ve her işlemden sonra parola alanlarını temizler."),
  P("Güvenlik katmanı; normal kullanım, sınır durumları, yanlış parola, üç farklı değiştirme (tampering) durumu ve geçersiz girdileri kapsayan 16 otomatik test ile sınanmıştır. Tüm testler başarılı olmuştur: özgün dosyalar bayt bayt geri elde edilmiş, her yanlış parola ve her değişiklik herhangi bir çıktı yazılmadan tespit edilmiştir. Prototip bir öğrenme projesidir ve üretim ortamına hazır olduğu iddia edilmemektedir; başlıca sınırlamaları 50 MB boyut sınırı ve güvenliğin kullanıcının parolasının gücüne bağlı olmasıdır."),
  new Paragraph({ spacing: { before: 240 }, children: [new TextRun({ text: "Anahtar Kelimeler: ", bold: true }), new TextRun("AES, Galois/Counter Mode, PBKDF2, parola tabanlı şifreleme, dosya şifreleme, simetrik anahtarlı kriptografi")] }),

  // ACKNOWLEDGEMENTS
  H1("ACKNOWLEDGEMENTS"),
  P("The authors wish to express their deepest gratitude to their lecturer, Dr Aisyah Binti Mat Jasin, for the guidance, advice and clear explanations of symmetric key cryptography and password security throughout the course, which formed the basis of this project."),

  // TOC and lists
  listTitle("TABLE OF CONTENTS"),
  new TableOfContents("Table of Contents", { hyperlink: true, headingStyleRange: "1-2" }),
  listTitle("LIST OF TABLES"),
  new TableOfContents("List of Tables", { hyperlink: true, captionLabelIncludingNumbers: "Table" }),
  listTitle("LIST OF FIGURES", false),
  new TableOfContents("List of Figures", { hyperlink: true, captionLabelIncludingNumbers: "Figure" }),
  listTitle("LIST OF SYMBOLS/ABBREVIATIONS"),
  ...[
    ["AAD", "Additional Authenticated Data (associated data in GCM)"],
    ["AES", "Advanced Encryption Standard"],
    ["CBC", "Cipher Block Chaining (mode of operation)"],
    ["CTR", "Counter (mode of operation)"],
    ["DES", "Data Encryption Standard"],
    ["ECB", "Electronic Codebook (mode of operation)"],
    ["GCM", "Galois/Counter Mode (mode of operation)"],
    ["HMAC", "Hash-based Message Authentication Code"],
    ["MAC", "Message Authentication Code"],
    ["NIST", "National Institute of Standards and Technology"],
    ["OWASP", "Open Worldwide Application Security Project"],
    ["PBKDF2", "Password-Based Key Derivation Function 2"],
    ["SHA", "Secure Hash Algorithm"],
    ["UML", "Unified Modeling Language"],
  ].map(([a, b]) => new Paragraph({
    tabStops: [{ type: TabStopType.LEFT, position: 1700 }], spacing: { after: 100 },
    children: [new TextRun({ text: a, bold: true }), new TextRun(`\t${b}`)],
  })),
];

// ---------------------------------------------------------------- main body (section 3)
const testRows = [
  ["TC-01", "Encrypt and decrypt a text file", "Identical to the original", "Pass"],
  ["TC-02", "Binary file of 200 KB", "Identical to the original", "Pass"],
  ["TC-03", "Empty (0-byte) file", "53-byte output; decrypts to an empty file", "Pass"],
  ["TC-04", "Decrypt with a wrong password", "DecryptionError; no output file", "Pass"],
  ["TC-05", "Flip one bit of the ciphertext", "DecryptionError (tag check fails)", "Pass"],
  ["TC-06", "Change one byte of the salt", "DecryptionError (header is authenticated)", "Pass"],
  ["TC-07", "Remove the last 5 bytes", "DecryptionError", "Pass"],
  ["TC-08", "Encrypt the same file twice", "Two different outputs; both decrypt", "Pass"],
  ["TC-09", "Search the output for secrets", "No password or plaintext in the output", "Pass"],
  ["TC-10", "Input file does not exist", "InvalidInputError", "Pass"],
  ["TC-11", "Empty or too short password", "InvalidInputError", "Pass"],
  ["TC-12", "Decrypt a normal (not encrypted) file", "DecryptionError: unknown format", "Pass"],
  ["TC-13", "Default key derivation setting", "600,000 iterations stored; round trip works", "Pass"],
  ["TC-14", "File larger than 50 MB", "InvalidInputError: file is too large", "Pass"],
  ["TC-15", "Output file already exists", "Error; existing file unchanged", "Pass"],
  ["TC-16", "Default output file names", "report.txt → report.txt.enc → report.txt", "Pass"],
];

const NB = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
function figureRow(items, width, height) {
  return new Table({
    width: { size: TW, type: WidthType.DXA }, columnWidths: [TW / 2, TW / 2], alignment: AlignmentType.CENTER,
    borders: { top: NB, bottom: NB, left: NB, right: NB, insideHorizontal: NB, insideVertical: NB },
    rows: [new TableRow({ cantSplit: true, children: items.map(([f, t]) => {
      const { w, h } = pngSize(D(f));
      let ww = width, hh = Math.round((h * width) / w);
      if (hh > height) { hh = height; ww = Math.round((w * height) / h); }
      return new TableCell({
        width: { size: TW / 2, type: WidthType.DXA }, borders: { top: NB, bottom: NB, left: NB, right: NB },
        verticalAlign: VerticalAlign.BOTTOM,
        children: [
          new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 120, after: 60 }, children: [image(D(f), ww, hh)] }),
          caption("Figure", t),
        ],
      });
    }) })],
  });
}

const body = [
  // 1
  new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun("1. INTRODUCTION")] }),
  H2("1.1. Background"),
  P("People often keep small sensitive files, such as assignment drafts, personal notes and scanned forms, on laptops and USB flash drives. These devices are easy to lose and are often shared. The access control of the operating system protects a file only while it stays on the same computer; once the file is copied, anyone who has it can open it."),
  P("Encryption solves this problem: a copy of an encrypted file is useless without the key. The Advanced Encryption Standard (AES) is the standard symmetric block cipher for this purpose [1]. However, people remember passwords, not random 256-bit keys. A safe tool must therefore turn a password into a strong key and use AES in a way that also detects changes to the encrypted file."),
  H2("1.2. Aim and Scope of the Project"),
  P("The aim of this project is to develop a small desktop application that encrypts and decrypts local files with a password. It corresponds to title No. 15, “AES File Encryption Tool”, in the course project guideline. The objectives of the project are:"),
  ...bullets([
    "to encrypt any small file (0 bytes to 50 MB) with AES-256 and a key derived from a password;",
    "to restore the original file byte for byte with the correct password;",
    "to reject a wrong password and any modified file without writing any output;",
    "to validate all inputs and never display, log or store the password or the key;",
    "to test the application with documented test cases, including wrong password and tampering tests.",
  ]),
  P("The application runs locally on a single computer and does not use a server, a database or a network connection. Chapter 2 defines the problem and the requirements, Chapter 3 explains the selected algorithms, Chapter 4 presents the design, Chapter 5 the implementation and Chapter 6 the tests. Chapter 7 concludes the report."),

  // 2
  H1("2. STATEMENT OF PROBLEM"),
  H2("2.1. Problem Definition"),
  P("A user who wants to protect a file often uses a general-purpose archive program, which may use weak or old encryption depending on its settings, or writes an own program. Small mistakes, such as using ECB mode, reusing a nonce or using the password directly as the key, make the encryption weak even when AES itself is used. The problem addressed in this project is therefore: **How can a non-expert user protect a small local file with a password, so that the file stays confidential when it is copied or lost, and any change to it is detected?**"),
  H2("2.2. Requirements"),
  P("The requirements of the system are listed in Table 1."),
  caption("Table", "Functional (FR) and non-functional (NFR) requirements"),
  table(["ID", "Requirement"], [
    ["FR1", "The user shall encrypt a local file of up to 50 MB with a password that is entered twice; the output is saved as <file>.enc."],
    ["FR2", "The user shall decrypt an encrypted file with the correct password and restore the original file."],
    ["FR3", "The application shall detect a wrong password or a modified file and shall not write any output in this case."],
    ["FR4", "The application shall show the estimated strength of the password."],
    ["NFR1", "Security: AES-256-GCM and PBKDF2-HMAC-SHA256 (600,000 iterations) from a standard library."],
    ["NFR2", "Privacy: the password and the key are never shown, logged or written to disk."],
    ["NFR3", "Usability and reliability: clear error messages; no half-written output files."],
  ], [1000, 7504]),
  H2("2.3. Constraints"),
  P("The course guideline requires one main security mechanism, standard libraries instead of own implementations of AES, and test data created by the group only. The prototype is not presented as production-ready."),

  // 3
  H1("3. CRYPTOGRAPHIC BACKGROUND AND ALGORITHM SELECTION"),
  H2("3.1. Choice of the Block Cipher"),
  P("In symmetric key cryptography the same key is used for encryption and decryption [2], [4]. Since the same person encrypts and decrypts the file, no key has to be exchanged, and a symmetric cipher is sufficient and fast. DES uses a 56-bit key, which is too short today, and Triple DES is slow and uses a 64-bit block [2]. AES, standardised by NIST in 2001 [1], has a 128-bit block and a key of 128, 192 or 256 bits; each round consists of the ByteSub, ShiftRow, MixColumn and AddRoundKey operations. AES-256 (14 rounds) was selected because it is the current standard and gives a large security margin."),
  H2("3.2. Block Cipher Modes of Operation"),
  P("A block cipher encrypts one block at a time, so a mode of operation is needed to encrypt a whole file. The modes considered are compared in Table 2."),
  caption("Table", "Comparison of block cipher modes of operation"),
  table(["Mode", "Hides patterns", "Detects changes", "Evaluation for this project"], [
    ["ECB", "No", "No", "Not suitable: identical plaintext blocks give identical ciphertext blocks"],
    ["CBC", "Yes", "No", "Needs a separate MAC for integrity"],
    ["CTR", "Yes", "No", "Needs a separate MAC for integrity"],
    ["GCM", "Yes", "Yes", "Selected: confidentiality and integrity in one standard step"],
  ], [1000, 1500, 1500, 4504]),
  P("GCM (Galois/Counter Mode) encrypts the data in counter mode and produces a 128-bit authentication tag [3]. During decryption the tag is checked first; if even one bit of the ciphertext or of the associated data (here, the file header) has been changed, no plaintext is returned. The one rule of GCM is that a nonce must never be reused with the same key, so a new random nonce is generated for every encryption.", { spacing: { before: 240, line: 360, after: 120 } }),
  H2("3.3. Password-Based Key Derivation"),
  P("Using a fast hash of the password as the key would let an attacker who has the encrypted file test a very large number of password guesses per second (a forward search attack) [4]. Two techniques from the password verification topic of the course are therefore used:"),
  ...bullets([
    "**A random salt.** A new 16-byte salt is generated for every file, so the same password gives a different key for every file and precomputed dictionaries are useless. The salt is not secret and is stored in the file.",
    "**A slow key derivation function.** PBKDF2-HMAC-SHA256 [5] repeats HMAC-SHA256 600,000 times, as recommended by OWASP [6]. On the test laptop this takes about 0.11 seconds per key, which the user does not notice but which makes every guess expensive.",
  ]),
  P("For a password of length L over N possible characters, the search space is N^L [4]. The application shows this value in bits (L × log2 N) as a strength estimate and requires at least eight characters."),
  H2("3.4. Selected Library and Tools"),
  P("The Python cryptography package [7] (version 50.0.2) was selected because it is recommended in the course guideline, it is well documented and it provides both AESGCM and PBKDF2HMAC. Random values come from the secrets module, which uses the secure random number generator of the operating system [8]. The application is written in Python 3.13 with the standard tkinter library for the interface and unittest for testing; the diagrams were made with matplotlib and the code was managed with Git. All tools are free."),

  // 4
  H1("4. SYSTEM DESIGN"),
  H2("4.1. Architecture and Class Design"),
  P("The application is organized in two layers (Figure 1). The presentation layer (`app_gui.py`) collects the file and the password and shows the results. The security layer (`crypto_core.py`) contains all cryptographic operations, input validation and file handling. The interface never handles the AES key, and the security layer can be tested on its own."),
  ...figure(D("diagrams/architecture.png"), 520, 280, "Layered architecture of the application"),
  P("The class diagram is shown in Figure 2. AESFileApp is the main window and calls the functions of the crypto_core module. All errors of the security layer are subclasses of CryptoToolError: InvalidInputError for wrong input and DecryptionError for a wrong password or a damaged file. The interface catches them in one place, and their messages never contain the password or the key."),
  ...figure(D("diagrams/uml_class.png"), 460, 290, "UML class diagram of the application"),
  H2("4.2. Encryption and Decryption Workflows"),
  P("The two workflows are shown in Figure 3 and Figure 4. All inputs are validated before any cryptographic work is done. During encryption a new salt and nonce are generated, the key is derived and the file is encrypted. During decryption the header is checked, the key is derived with the stored salt, and the tag is verified before anything is written. A wrong password and a modified file both make the tag check fail and are reported with the same message. Outputs are written atomically (to a temporary file that is then renamed), and the password fields are cleared after every operation."),
  figureRow([["diagrams/flowchart_encrypt.png", "Encryption workflow"], ["diagrams/flowchart_decrypt.png", "Decryption workflow"]], 270, 345),
  H2("4.3. Encrypted File Format"),
  P("Every encrypted file consists of a 37-byte header, the ciphertext (the same length as the original file) and a 16-byte tag (Figure 5). The header contains the identifier “AESF”, the format version, the PBKDF2 iteration count, the 16-byte salt and the 12-byte nonce; these values are not secret. The whole header is passed to GCM as associated data, so it cannot be changed without detection."),
  ...figure(D("diagrams/file_format.png"), 567, 200, "Format of the encrypted file"),

  // 5
  H1("5. IMPLEMENTATION"),
  H2("5.1. Key Derivation and Encryption"),
  P("Encryption is done by the `encrypt_bytes` function in `crypto_core.py`:"),
  ...numbered([
    "The password is validated.",
    "A 16-byte salt and a 12-byte nonce are generated with `secrets.token_bytes`.",
    "A 32-byte key is derived with PBKDF2-HMAC-SHA256 and 600,000 iterations.",
    "The header is built from the magic bytes, version, iteration count, salt and nonce.",
    "`AESGCM(key).encrypt(nonce, data, header)` encrypts the data and computes the tag.",
    "The header, the ciphertext and the tag are joined and returned.",
  ]),
  P("`decrypt_bytes` checks the header, derives the key with the stored salt and calls `AESGCM(key).decrypt`; an invalid tag raises InvalidTag, which is converted into a DecryptionError. `encrypt_file` and `decrypt_file` add the file checks."),
  H2("5.2. User Interface"),
  P("The interface (Figure 6 and Figure 7) has an Encrypt/Decrypt switch, a file card that shows the name and size of the selected file, masked password fields with a strength bar, one main button and an activity log. When a .enc file is selected, the application switches to decrypt mode automatically. Because PBKDF2 is slow on purpose, the operation runs in a background thread so that the window stays responsive."),
  figureRow([["screenshots/interface_encrypt.png", "Interface in encrypt mode"], ["screenshots/interface_decrypt.png", "Interface in decrypt mode"]], 215, 222),

  // 6
  H1("6. TESTING AND RESULTS"),
  H2("6.1. Test Environment and Method"),
  P("The tests were run on a laptop with an AMD Ryzen 7 7735HS processor, Windows 11 Pro, Python 3.13.0 and cryptography 50.0.2, using only test data created by the group (test password: Test#Pass2026). The security layer was tested with 16 automated unittest cases. To keep the run short, most tests use 1,000 PBKDF2 iterations; TC-13 checks the real default of 600,000. The interface is additionally tested by hand during the live demonstration."),
  H2("6.2. Results"),
  P("The results are listed in Table 3. All 16 tests passed in less than one second. The most important results for security are TC-04 (wrong password), TC-05 and TC-06 (tampering) and TC-08 (random salt and nonce)."),
  caption("Table", "Results of the automated test cases"),
  table(["ID", "Test", "Expected result", "Result"], testRows, [900, 3300, 3504, 800]),
  // 7
  H1("7. CONCLUSION AND FUTURE WORK"),
  P("In this project, a desktop application that encrypts and decrypts small local files with a password was developed. It uses AES-256 in GCM mode for confidentiality and integrity, and derives the key with PBKDF2-HMAC-SHA256, a random salt and 600,000 iterations, using the standard Python cryptography library. All objectives were met: the original file is restored byte for byte, wrong passwords and modified files are detected without writing any output, all inputs are validated, and the password is never shown or stored. All 16 automated tests passed. The project also showed that the security of such a tool depends on how AES is used: the mode, the uniqueness of the nonce and the key derivation are as important as the cipher itself."),
  P("The prototype has some limitations. The whole file is loaded into memory, so files are limited to 50 MB. Security depends on the password: a weak password can still be guessed offline, as PBKDF2 only makes guessing slower. Python cannot reliably erase the password or the key from memory, the original file is not deleted after encryption, and a forgotten password cannot be recovered."),

  P("In the future, the application can be improved by encrypting large files in chunks to remove the 50 MB limit, by using Argon2id instead of PBKDF2, by adding secure deletion of the original file, and by supporting several files or folders at once."),

  // References
  H1("REFERENCES"),
  ...[
    "[1] National Institute of Standards and Technology, “Advanced Encryption Standard (AES),” FIPS PUB 197, 2001 (updated 2023).",
    "[2] M. Stamp, Information Security: Principles and Practice, 2nd ed. Hoboken, NJ, USA: Wiley, 2011.",
    "[3] M. Dworkin, “Recommendation for Block Cipher Modes of Operation: Galois/Counter Mode (GCM) and GMAC,” NIST Special Publication 800-38D, 2007.",
    "[4] A. Binti Mat Jasin, SENG421 Info and Software Security lecture slides: Symmetric Key Cryptography; Password Verification; Authentication. Hasan Kalyoncu University, 2026.",
    "[5] M. S. Turan, E. Barker, W. Burr and L. Chen, “Recommendation for Password-Based Key Derivation, Part 1: Storage Applications,” NIST Special Publication 800-132, 2010.",
    "[6] OWASP Foundation, “Password Storage Cheat Sheet,” OWASP Cheat Sheet Series. [Online]. Available: https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html",
    "[7] Python Cryptographic Authority, “cryptography documentation.” [Online]. Available: https://cryptography.io/",
    "[8] Python Software Foundation, “secrets — Generate secure random numbers for managing secrets,” Python 3 documentation. [Online]. Available: https://docs.python.org/3/library/secrets.html",
  ].map((t) => new Paragraph({ spacing: { line: 360, after: 120 }, indent: { left: 480, hanging: 480 }, alignment: AlignmentType.LEFT, children: [new TextRun(t)] })),

  // Appendix
  H1("APPENDIX"),
  H2("APPENDIX A: CONTRIBUTION OF GROUP MEMBERS"),
  P("The work was divided into four modules (Table 4). Every member also took part in testing and in preparing the demonstration. Installation and usage instructions are given in the README.md file of the project."),
  caption("Table", "Contribution of the group members"),
  table(["Module", "Main files", "Responsible member"], [
    ["Core cryptography: key derivation, AES-GCM, file format", "crypto_core.py (derive_key, encrypt_bytes, decrypt_bytes)", ""],
    ["User interface", "app_gui.py", ""],
    ["File handling and input validation", "crypto_core.py (encrypt_file, decrypt_file, validate_password)", ""],
    ["Testing and documentation", "tests/, README.md, docs/", ""],
  ], [3000, 3404, 2100]),
];

// ---------------------------------------------------------------- document
const margins = { top: 1418, right: 1134, bottom: 1418, left: 2268, header: 709, footer: 709 };
const doc = new Document({
  creator: MEMBERS.join(", "),
  title: "AES File Encryption Tool - SENG421 Project Report",
  styles: {
    default: {
      document: { run: { font: "Times New Roman", size: 24 } },
      heading1: { run: { font: "Times New Roman", size: 28, bold: true, color: "000000" }, paragraph: { spacing: { before: 0, after: 360 }, keepNext: true } },
      heading2: { run: { font: "Times New Roman", size: 24, bold: true, color: "000000" }, paragraph: { spacing: { before: 360, after: 120 }, keepNext: true } },
      heading3: { run: { font: "Times New Roman", size: 24, bold: true, italics: true, color: "000000" }, paragraph: { spacing: { before: 240, after: 120 }, keepNext: true } },
    },
    paragraphStyles: [
      { id: "TableCaption", name: "Table Caption", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { bold: true }, paragraph: { alignment: AlignmentType.CENTER, spacing: { before: 240, after: 120 }, keepNext: true } },
      { id: "FigureCaption", name: "Figure Caption", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { bold: true }, paragraph: { alignment: AlignmentType.CENTER, spacing: { before: 60, after: 240 } } },
    ],
  },
  numbering: {
    config: [
      { reference: "bullets", levels: [{ level: 0, format: LevelFormat.BULLET, text: "\u2022", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 720, hanging: 360 } } } }] },
      { reference: "numbers", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 720, hanging: 360 } } } }] },
    ],
  },
  sections: [
    { properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1417, right: 1417, bottom: 1417, left: 1417, header: 709, footer: 709 } } }, children: cover },
    { properties: { page: { size: { width: 11906, height: 16838 }, margin: margins, pageNumbers: { start: 2, formatType: NumberFormat.LOWER_ROMAN } } }, footers: { default: footer() }, children: spaced(front) },
    { properties: { page: { size: { width: 11906, height: 16838 }, margin: margins, pageNumbers: { start: 1, formatType: NumberFormat.DECIMAL } } }, footers: { default: footer() }, children: spaced(body) },
  ],
});

Packer.toBuffer(doc).then((buf) => { fs.writeFileSync(OUT, buf); console.log("wrote", OUT); });
