"""Local Sprint 2 application with SQLite and on-device OCR."""

import argparse
import base64
import binascii
from contextlib import contextmanager
import csv
from datetime import date, datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import threading
from urllib.parse import urlsplit
import webbrowser

ROOT = Path(__file__).resolve().parent
MAX_IMAGE = 8 * 1024 * 1024
MAX_REQUEST = (MAX_IMAGE + 2) // 3 * 4 + 256_000
PROFILE_FIELDS = "id, name, age, diagnosis_type"
DOCUMENT_FIELDS = "id, patient_id, filename, upload_date, clinical_date, raw_content"
DOCUMENT_ROUTE = re.compile(r"/api/patients/(\d+)/documents(?:/(\d+)(/image)?)?")
PROFILE_ROUTE = re.compile(r"/api/patients/(\d+)")
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
}


class RequestError(Exception):
    def __init__(self, message, status=HTTPStatus.BAD_REQUEST):
        super().__init__(message)
        self.status = status


@contextmanager
def database(path):
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def initialize(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with database(path) as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS patient (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                age INTEGER NOT NULL CHECK (age BETWEEN 0 AND 130),
                diagnosis_type TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS medical_document (
                id INTEGER PRIMARY KEY,
                patient_id INTEGER NOT NULL REFERENCES patient(id),
                filename TEXT NOT NULL,
                upload_date TEXT NOT NULL,
                raw_content TEXT NOT NULL,
                image_type TEXT NOT NULL,
                image BLOB NOT NULL
            );
            CREATE INDEX IF NOT EXISTS document_owner
                ON medical_document(patient_id, id DESC);
        """)
        if "clinical_date" not in {r["name"] for r in db.execute("PRAGMA table_info(medical_document)")}:
            db.execute("ALTER TABLE medical_document ADD COLUMN clinical_date TEXT")


def clinical_date(payload):
    value = read_text(payload, "clinical_date", 10)
    if not value:
        return None
    try:
        if date.fromisoformat(value).isoformat() == value:
            return value
    except ValueError:
        pass
    raise RequestError("Geçerli bir rapor tarihi girin.")


TERMS = {
    "lezyon": "Raporda farklı görünen bir alan için kullanılan ifade.",
    "bulgu": "İnceleme sırasında gözlenen bir özellik.",
    "çap": "Bir alanın bir kenarından diğerine, merkezinden geçen uzaklık.",
    "ölçüm": "Bir büyüklüğün sayı ve birimle belirtilmesi.",
    "göğüs": "Vücudun boyun ile karın arasındaki bölümü.",
    "mm": "Milimetre, uzunluk birimi.",
    "cm": "Santimetre, uzunluk birimi.",
    "mr": "Manyetik rezonans görüntüleme.",
    "bt": "Bilgisayarlı tomografi.",
}


def explain(text):
    lines = []
    for line in text.splitlines():
        if not line.strip():
            continue
        words = set(re.findall(r"\w+", line.replace("İ", "i").lower()))
        notes = [f"{key} — {meaning}" for key, meaning in TERMS.items() if key in words]
        uncertain = not notes or len(words) == 1 or bool(re.search(r"[?�]|[.]{3}|_{2,}|belirsiz|okunamadı", line, re.I))
        lines.append(dict(source=line, notes=notes, review=uncertain))
    return lines


def patient_fields(payload):
    name = read_text(payload, "name", 100, required=True)
    diagnosis = read_text(payload, "diagnosis_type", 120)
    age = payload.get("age")
    if type(age) is not int or not 0 <= age <= 130:
        raise RequestError("Yaş, 0 ile 130 arasında bir tam sayı olmalı.")
    return name, age, diagnosis


def read_text(payload, key, limit, required=False):
    value = payload.get(key, "")
    if not isinstance(value, str) or len(value) > limit:
        raise RequestError("Girilen metin izin verilen uzunluğu aşıyor.")
    value = value.strip()
    if required and not value:
        raise RequestError("Zorunlu alanları doldurun.")
    return value


def read_image(payload):
    try:
        data = base64.b64decode(payload.get("image", ""), validate=True)
    except (ValueError, TypeError, binascii.Error):
        raise RequestError("Görsel açılamadı. Başka bir JPG veya PNG seçin.") from None
    if len(data) > MAX_IMAGE:
        raise RequestError("Görsel en fazla 8 MB olabilir.")
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return data, "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return data, "image/jpeg"
    raise RequestError("Görsel açılamadı. Başka bir JPG veya PNG seçin.")


def find_tesseract():
    binary = os.environ.get("ONKO_TESSERACT") or shutil.which("tesseract")
    if binary:
        return binary
    for variable in ("ProgramFiles", "ProgramFiles(x86)"):
        directory = os.environ.get(variable)
        if directory:
            candidate = Path(directory) / "Tesseract-OCR" / "tesseract.exe"
            if candidate.is_file():
                return str(candidate)
    return None


def ocr_configuration():
    binary = find_tesseract()
    if not binary:
        return None, ""
    try:
        result = subprocess.run(
            [binary, "--list-langs"], capture_output=True, text=True,
            encoding="utf-8", errors="replace", check=True, timeout=8,
        )
    except (OSError, subprocess.SubprocessError):
        return None, ""
    installed = set(result.stdout.splitlines())
    languages = "+".join(lang for lang in ("tur", "eng") if lang in installed)
    return (binary, languages) if languages else (None, "")


def windows_ocr_configuration():
    if os.name != "nt":
        return None, ""
    powershell = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    command = [str(powershell), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
               "-File", str(ROOT / "windows-ocr.ps1")]
    try:
        result = subprocess.run(command + ["-Probe"], capture_output=True, check=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None, ""
    language = result.stdout.decode("utf-8", errors="replace").strip()
    return (command, language) if language else (None, "")


def recognize(data, binary, languages, windows_command=None):
    retry = "Görsel okunamadı. Daha net ve düz bir fotoğrafla tekrar deneyin."
    if windows_command:
        try:
            result = subprocess.run(windows_command, input=data, capture_output=True, check=True, timeout=25)
        except (OSError, subprocess.SubprocessError):
            raise RequestError(retry) from None
        extracted = result.stdout.decode("utf-8", errors="replace").strip()
        if len(re.findall(r"[^\W_]{2,}", extracted)) < 2:
            raise RequestError(retry)
        return extracted
    if not binary:
        raise RequestError(
            "OCR için Windows tanıma dili veya Tesseract dil paketi gerekli. "
            "Kurulumdan sonra uygulamayı yeniden başlatın.",
            HTTPStatus.SERVICE_UNAVAILABLE,
        )
    try:
        result = subprocess.run(
            [binary, "stdin", "stdout", "-l", languages, "--psm", "6", "tsv"],
            input=data, capture_output=True, check=True, timeout=25,
        )
    except (subprocess.SubprocessError, OSError):
        raise RequestError(retry) from None

    lines = {}
    confidences = []
    tsv = result.stdout.decode("utf-8", errors="replace")
    for row in csv.DictReader(io.StringIO(tsv), delimiter="\t", quoting=csv.QUOTE_NONE):
        word = (row.get("text") or "").strip()
        if not word:
            continue
        line = tuple(row[key] for key in ("page_num", "block_num", "par_num", "line_num"))
        lines.setdefault(line, []).append(word)
        if any(character.isalnum() for character in word):
            confidences.append(float(row["conf"]))
    if sum(score >= 40 for score in confidences) < 2:
        raise RequestError(retry)
    return "\n".join(" ".join(words) for words in lines.values())


class App(BaseHTTPRequestHandler):
    def do_GET(self):
        self.dispatch("GET")

    def do_POST(self):
        self.dispatch("POST")

    def do_PUT(self):
        self.dispatch("PUT")

    def dispatch(self, method):
        path = urlsplit(self.path).path
        try:
            port = self.server.server_port
            if self.headers.get("Host") not in {f"127.0.0.1:{port}", f"localhost:{port}"}:
                raise RequestError("Bu uygulamaya yerel adresten erişin.", HTTPStatus.FORBIDDEN)
            if method == "GET" and path in STATIC_FILES:
                name, content_type = STATIC_FILES[path]
                self.send_content((ROOT / "static" / name).read_bytes(), content_type)
            elif method == "GET" and path == "/sample-report.png":
                self.send_content((ROOT / "samples" / "sample-report.png").read_bytes(), "image/png")
            elif method == "GET" and path == "/api/status":
                self.send_json({"ocr_languages": self.server.ocr_languages})
            elif method == "POST" and path == "/api/ocr":
                data, image_type = read_image(self.read_json())
                result = recognize(data, self.server.ocr_binary, self.server.ocr_languages,
                                   self.server.windows_ocr_command)
                self.send_json({"text": result, "image_type": image_type})
            else:
                self.handle_records(method, path)
        except RequestError as error:
            self.send_json({"error": str(error)}, error.status)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def read_json(self):
        if self.headers.get_content_type() != "application/json":
            raise RequestError("JSON isteği gerekli.")
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > MAX_REQUEST:
                raise RequestError("İstek boyutu geçersiz.", HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
            payload = json.loads(self.rfile.read(length))
        except (ValueError, UnicodeError):
            raise RequestError("İstek okunamadı.") from None
        if not isinstance(payload, dict):
            raise RequestError("İstek okunamadı.")
        return payload

    def handle_records(self, method, path):
        profile_match = PROFILE_ROUTE.fullmatch(path)
        document_match = DOCUMENT_ROUTE.fullmatch(path)
        if path == "/api/patients" and method == "GET":
            with database(self.server.db_path) as db:
                result = [dict(row) for row in db.execute(f"SELECT {PROFILE_FIELDS} FROM patient ORDER BY id")]
        elif path == "/api/patients" and method == "POST":
            name, age, diagnosis = patient_fields(self.read_json())
            with database(self.server.db_path) as db:
                row = db.execute(
                    "INSERT INTO patient (name, age, diagnosis_type) VALUES (?, ?, ?)",
                    (name, age, diagnosis),
                )
                result = {"id": row.lastrowid}
            return self.send_json(result, HTTPStatus.CREATED)
        elif profile_match and method == "PUT":
            patient_id = int(profile_match[1])
            with database(self.server.db_path) as db:
                self.require_patient(db, patient_id)
                name, age, diagnosis = patient_fields(self.read_json())
                db.execute(
                    "UPDATE patient SET name = ?, age = ?, diagnosis_type = ? WHERE id = ?",
                    (name, age, diagnosis, patient_id),
                )
                result = {"id": patient_id}
        elif document_match and method in {"GET", "POST"}:
            return self.handle_documents(method, document_match)
        else:
            raise RequestError("Sayfa bulunamadı.", HTTPStatus.NOT_FOUND)
        self.send_json(result)

    @staticmethod
    def require_patient(db, patient_id):
        if db.execute("SELECT 1 FROM patient WHERE id = ?", (patient_id,)).fetchone() is None:
            raise RequestError("Profil bulunamadı.", HTTPStatus.NOT_FOUND)

    def handle_documents(self, method, match):
        patient_id = int(match[1])
        document_id = int(match[2]) if match[2] else None
        image_requested = bool(match[3])
        if method == "POST" and document_id is not None:
            raise RequestError("İşlem desteklenmiyor.", HTTPStatus.METHOD_NOT_ALLOWED)
        with database(self.server.db_path) as db:
            self.require_patient(db, patient_id)
            if method == "POST":
                payload = self.read_json()
                image_data, image_type = read_image(payload)
                filename = read_text(payload, "filename", 255, required=True)
                content = read_text(payload, "text", 100_000, required=True)
                uploaded = datetime.now(timezone.utc).isoformat(timespec="seconds")
                row = db.execute(
                    """INSERT INTO medical_document
                       (patient_id, filename, upload_date, raw_content, image_type, image, clinical_date)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (patient_id, filename, uploaded, content, image_type, image_data, clinical_date(payload)),
                )
                result = {"id": row.lastrowid}
            elif document_id is None:
                rows = db.execute(
                    """SELECT id, filename, upload_date, clinical_date FROM medical_document
                       WHERE patient_id = ? ORDER BY clinical_date IS NULL, clinical_date, id""",
                    (patient_id,),
                )
                result = [dict(row) for row in rows]
            else:
                fields = "image, image_type" if image_requested else DOCUMENT_FIELDS
                row = db.execute(
                    f"SELECT {fields} FROM medical_document WHERE id = ? AND patient_id = ?",
                    (document_id, patient_id),
                ).fetchone()
                if row is None:
                    raise RequestError("Belge bu profilde bulunamadı.", HTTPStatus.NOT_FOUND)
                if image_requested:
                    return self.send_content(row["image"], row["image_type"])
                result = dict(row)
                result["explanation"] = explain(row["raw_content"])
        self.send_json(result, HTTPStatus.CREATED if method == "POST" else HTTPStatus.OK)

    def send_json(self, value, status=HTTPStatus.OK):
        self.send_content(json.dumps(value, ensure_ascii=False).encode("utf-8"),
                          "application/json; charset=utf-8", status)

    def send_content(self, content, mime_type, status=HTTPStatus.OK):
        self.send_response(status)
        self.send_header("Content-Type", mime_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(content)


def main():
    parser = argparse.ArgumentParser(description="Onko-Takip Sprint 2")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--db", type=Path, default=ROOT / "data" / "onko-takip.sqlite3")
    parser.add_argument("--open", action="store_true", help="Open the browser at startup")
    args = parser.parse_args()
    initialize(args.db)
    with ThreadingHTTPServer(("127.0.0.1", args.port), App) as server:
        server.db_path = args.db
        server.ocr_binary, server.ocr_languages = ocr_configuration()
        server.windows_ocr_command = None
        if not server.ocr_binary:
            server.windows_ocr_command, server.ocr_languages = windows_ocr_configuration()
        url = f"http://127.0.0.1:{server.server_port}"
        print(f"Onko-Takip: {url}", flush=True)
        engine = "Tesseract" if server.ocr_binary else "Windows OCR"
        description = f"{engine} ({server.ocr_languages})" if server.ocr_languages else "Dil paketi bulunamadı"
        print(f"OCR: {description}", flush=True)
        if args.open:
            threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()

