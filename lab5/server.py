from datetime import datetime, timedelta, timezone
from flask import Flask, jsonify, request

app = Flask(__name__)

tasks = []
next_id = 1

MAX_TITLE_LEN = 200
DEFAULT_PER_PAGE = 10
MAX_PER_PAGE = 100


def now_iso():
    """Текущее время в ISO 8601 UTC."""
    return datetime.now(timezone.utc).isoformat()


def normalize(title):
    """Нормализация title для сравнения: убрать пробелы и перевести в нижний регистр."""
    return " ".join(title.split()).lower()


def err(message, code):
    """JSON-ответ об ошибке: {"error": message} с заданным кодом."""
    return jsonify({"error": message}), code


def find_task(task_id):
    """Найти задачу по id или вернуть None."""
    for task in tasks:
        if task["id"] == task_id:
            return task
    return None


def title_exists(title, exclude_id=None):
    """Есть ли уже задача с таким title (с нормализацией)?"""
    target = normalize(title)
    for task in tasks:
        if exclude_id is not None and task["id"] == exclude_id:
            continue
        if normalize(task["title"]) == target:
            return True
    return False


def validate_title(data, exclude_id=None):
    """Валидация title. Возвращает (title, None) или (None, error_response)."""
    if not isinstance(data, dict) or "title" not in data:
        return None, err("Поле title обязательно.", 400)

    raw_title = data["title"]
    if not isinstance(raw_title, str):
        return None, err("Поле title должно быть строкой.", 422)

    cleaned = raw_title.strip()
    if not cleaned:
        return None, err("Поле title не может быть пустым.", 422)
    if len(cleaned) > MAX_TITLE_LEN:
        return None, err(f"Длина title не должна превышать {MAX_TITLE_LEN} символов.", 422)

    if title_exists(cleaned, exclude_id=exclude_id):
        return None, err("Задача с таким названием уже существует.", 409)

    return cleaned, None


def _parse_json_object():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None, err("Тело запроса должно быть JSON-объектом.", 400)
    return data, None


def _parse_positive_int(raw_value, default, min_val=1, max_val=None):
    if raw_value is None:
        return default, None
    if isinstance(raw_value, bool):
        return None, err("Некорректный числовой параметр.", 400)
    try:
        value = int(raw_value)
    except (TypeError, ValueError):
        return None, err("Некорректный числовой параметр.", 400)
    if str(raw_value).strip() != str(value) and not (
        isinstance(raw_value, str) and raw_value.strip().isdigit()
    ):
        return None, err("Некорректный числовой параметр.", 400)
    if value < min_val:
        return None, err(f"Параметр должен быть не меньше {min_val}.", 400)
    if max_val is not None and value > max_val:
        return None, err(f"Параметр должен быть не больше {max_val}.", 400)
    return value, None


def seed():
    """Заполнить хранилище демонстрационными задачами при старте."""
    global tasks, next_id
    base_time = datetime.now(timezone.utc)
    demo_items = [
        ("Купить молоко", True, 5),
        ("Выучить REST", False, 4),
        ("Сдать лабораторную", True, 3),
        ("Проверить почту", False, 2),
        ("Позвонить маме", False, 1),
    ]
    tasks = []
    for idx, (title, done, hours_ago) in enumerate(demo_items, start=1):
        created_at = (base_time - timedelta(hours=hours_ago)).isoformat()
        tasks.append(
            {
                "id": idx,
                "title": title,
                "done": done,
                "created_at": created_at,
            }
        )
    next_id = len(tasks) + 1


# Вызов seed() при старте приложения
seed()


# ---------------------------------------------------------------------------
# Вьюхи
# ---------------------------------------------------------------------------


@app.get("/tasks")
def list_tasks():
    """GET /tasks — список с фильтрами, сортировкой и пагинацией."""
    done_param = request.args.get("done")
    done_filter = None
    if done_param is not None:
        if done_param == "true":
            done_filter = True
        elif done_param == "false":
            done_filter = False
        else:
            return err("Параметр done должен быть true или false.", 400)

    q_param = request.args.get("q")
    q_norm = normalize(q_param) if q_param is not None else None

    sort_field = request.args.get("sort", "created_at")
    if sort_field not in {"id", "title", "created_at"}:
        return err("Недопустимое поле сортировки.", 400)

    order = request.args.get("order", "asc")
    if order not in {"asc", "desc"}:
        return err("Недопустимое направление сортировки.", 400)

    page, page_err = _parse_positive_int(request.args.get("page"), DEFAULT_PER_PAGE // 10 or 1, min_val=1)
    if page_err:
        return page_err

    per_page, per_page_err = _parse_positive_int(
        request.args.get("per_page"),
        DEFAULT_PER_PAGE,
        min_val=1,
        max_val=MAX_PER_PAGE,
    )
    if per_page_err:
        return per_page_err

    filtered = list(tasks)
    if done_filter is not None:
        filtered = [t for t in filtered if t["done"] is done_filter]
    if q_norm is not None:
        filtered = [t for t in filtered if q_norm in normalize(t["title"])]

    reverse = order == "desc"
    if sort_field == "id":
        filtered.sort(key=lambda t: t["id"], reverse=reverse)
    elif sort_field == "title":
        filtered.sort(key=lambda t: normalize(t["title"]), reverse=reverse)
    else:
        filtered.sort(key=lambda t: t["created_at"], reverse=reverse)

    total = len(filtered)
    pages = max(1, (total + per_page - 1) // per_page)
    start = (page - 1) * per_page
    end = start + per_page
    items = filtered[start:end]

    return (
        jsonify(
            {
                "items": items,
                "page": page,
                "per_page": per_page,
                "total": total,
                "pages": pages,
            }
        ),
        200,
    )


@app.get("/tasks/<int:task_id>")
def get_task(task_id):
    """GET /tasks/<id> — одна задача. 404, если нет."""
    task = find_task(task_id)
    if task is None:
        return err("задача не найдена", 404)
    return jsonify(task), 200


@app.post("/tasks")
def create_task():
    """POST /tasks — создать задачу."""
    global next_id

    data, data_err = _parse_json_object()
    if data_err:
        return data_err

    title, title_err = validate_title(data)
    if title_err:
        return title_err

    done = data.get("done", False)
    if not isinstance(done, bool):
        return err("Поле done должно быть булевым.", 400)

    task = {
        "id": next_id,
        "title": title,
        "done": done,
        "created_at": now_iso(),
    }
    tasks.append(task)
    next_id += 1
    return jsonify(task), 201


@app.put("/tasks/<int:task_id>")
def replace_task(task_id):
    """PUT /tasks/<id> — полная замена ресурса."""
    task = find_task(task_id)
    if task is None:
        return err("задача не найдена", 404)

    data, data_err = _parse_json_object()
    if data_err:
        return data_err

    title, title_err = validate_title(data, exclude_id=task_id)
    if title_err:
        return title_err

    done = data.get("done", False)
    if not isinstance(done, bool):
        return err("Поле done должно быть булевым.", 400)

    task["title"] = title
    task["done"] = done
    return jsonify(task), 200


@app.patch("/tasks/<int:task_id>")
def update_task(task_id):
    """PATCH /tasks/<id> — частичное обновление."""
    task = find_task(task_id)
    if task is None:
        return err("задача не найдена", 404)

    data, data_err = _parse_json_object()
    if data_err:
        return data_err

    if "title" in data:
        title, title_err = validate_title(data, exclude_id=task_id)
        if title_err:
            return title_err
        task["title"] = title

    if "done" in data:
        task["done"] = bool(data["done"])

    return jsonify(task), 200


@app.delete("/tasks/<int:task_id>")
def delete_task(task_id):
    """DELETE /tasks/<id> — удалить задачу. 204 или 404."""
    global tasks
    task = find_task(task_id)
    if task is None:
        return err("задача не найдена", 404)
    tasks = [t for t in tasks if t["id"] != task_id]
    return "", 204


@app.get("/")
def index():
    """GET / — описание сервиса."""
    return (
        jsonify(
            {
                "service": "tasks-api",
                "seed": len(tasks),
                "endpoints": [
                    "GET /",
                    "GET /tasks",
                    "GET /tasks/<id>",
                    "POST /tasks",
                    "PUT /tasks/<id>",
                    "PATCH /tasks/<id>",
                    "DELETE /tasks/<id>",
                ],
            }
        ),
        200,
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)