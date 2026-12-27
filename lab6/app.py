import hashlib
import json
import mimetypes
import os
import uuid
from datetime import datetime
from pathlib import Path
from flask import Flask, flash, redirect, render_template, request, url_for
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = "dev-secret-key-change-in-production"

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_ROOT = BASE_DIR / "upload"
METADATA_FILE = BASE_DIR / "metadata.json"

# Запрещённые расширения (в нижнем регистре, с точкой)
FORBIDDEN_EXTENSIONS = {
    ".exe", ".sh", ".php", ".js", ".bat", ".cmd", ".ps1",
    ".py", ".pl", ".rb", ".cgi", ".jar", ".msi", ".dll", ".so"
}

UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)


def load_records() -> list[dict]:
    if not METADATA_FILE.exists():
        return []
    try:
        with open(METADATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def save_records(records: list[dict]) -> None:
    tmp_file = METADATA_FILE.with_suffix(".json.tmp")
    with open(tmp_file, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
    os.replace(tmp_file, METADATA_FILE)


def compute_md5(file_storage) -> str:
    hasher = hashlib.md5()
    file_storage.stream.seek(0)
    for chunk in iter(lambda: file_storage.stream.read(8192), b""):
        hasher.update(chunk)
    file_storage.stream.seek(0)
    return hasher.hexdigest()


def is_extension_allowed(filename: str) -> tuple[bool, str]:
    ext = Path(filename).suffix.lower()
    if not ext:
        return False, "Не удалось определить расширение файла."
    if ext in FORBIDDEN_EXTENSIONS:
        return False, f"Загрузка файлов с расширением {ext} запрещена."
    guessed_type, _ = mimetypes.guess_type(filename)
    if guessed_type is None:
        return False, f"Неподдерживаемый или неизвестный MIME-тип для расширения {ext}."
    return True, ext


@app.route("/", methods=["GET", "POST"])
def index():
    records = load_records()

    if request.method == "POST":
        if "file" not in request.files:
            flash("Файл не передан в запросе.", "error")
            return redirect(url_for("index"))

        uploaded_file = request.files["file"]
        if not uploaded_file or uploaded_file.filename == "":
            flash("Выберите файл перед отправкой.", "error")
            return redirect(url_for("index"))

        original_name = uploaded_file.filename
        safe_name = secure_filename(original_name) or original_name

        allowed, ext_or_reason = is_extension_allowed(original_name)
        if not allowed:
            flash(ext_or_reason, "error")
            return redirect(url_for("index"))

        ext = ext_or_reason
        file_md5 = compute_md5(uploaded_file)

        # Проверка дубликатов по MD5 (включая записи после перезапуска из metadata.json)
        if any(item.get("md5") == file_md5 for item in records):
            flash(f"Файл «{original_name}» уже загружен (совпадение MD5-хэша).", "error")
            return redirect(url_for("index"))

        # Генерация UUID и пути вида /upload/99/6d/996d8d977a8e1a808bc26db9207615ef.jpg
        file_uuid = uuid.uuid4().hex
        sub_1 = file_uuid[0:2]
        sub_2 = file_uuid[2:4]
        stored_filename = f"{file_uuid}{ext}"

        target_dir = UPLOAD_ROOT / sub_1 / sub_2
        target_dir.mkdir(parents=True, exist_ok=True)
        target_path = target_dir / stored_filename

        uploaded_file.save(target_path)

        # Путь в формате, указанном в условии: /upload/xx/yy/uuid.ext
        server_rel_path = f"/upload/{sub_1}/{sub_2}/{stored_filename}"
        upload_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        record = {
            "original_name": original_name,
            "safe_name": safe_name,
            "uuid": file_uuid,
            "extension": ext,
            "md5": file_md5,
            "server_path": server_rel_path,
            "uploaded_at": upload_date,
        }
        records.append(record)
        save_records(records)

        flash(f"Файл «{original_name}» успешно загружен.", "success")
        return redirect(url_for("index"))

    return render_template("index.html", files=records)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)