import json
import os
import re
from datetime import datetime
from functools import wraps
from pathlib import Path
from flask import Flask, flash, redirect, render_template, session, url_for
from flask_wtf import FlaskForm
from werkzeug.security import check_password_hash, generate_password_hash
from wtforms import PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired, Length

app = Flask(__name__)
app.config["SECRET_KEY"] = "dev-secret-key-lab7-change-me"

BASE_DIR = Path(__file__).resolve().parent
USERS_FILE = BASE_DIR / "users.json"

DEFAULT_ADMIN_USERNAME = "admin"
DEFAULT_ADMIN_PASSWORD = "Admin123!"


def is_strong_password(password: str) -> tuple[bool, str]:
    if len(password) < 8:
        return False, "Пароль должен содержать не менее 8 символов."
    if not re.search(r"[A-ZА-ЯЁ]", password):
        return False, "Пароль должен содержать хотя бы одну заглавную букву."
    if not re.search(r"[a-zа-яё]", password):
        return False, "Пароль должен содержать хотя бы одну строчную букву."
    if not re.search(r"\d", password):
        return False, "Пароль должен содержать хотя бы одну цифру."
    if not re.search(r"[^\w\s]", password):
        return False, "Пароль должен содержать хотя бы один специальный символ."
    return True, ""


def load_users() -> list[dict]:
    if not USERS_FILE.exists():
        initial_users = [
            {
                "username": DEFAULT_ADMIN_USERNAME,
                "password_hash": generate_password_hash(DEFAULT_ADMIN_PASSWORD),
                "registered_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "last_login": None,
            }
        ]
        save_users(initial_users)
        return initial_users

    try:
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def save_users(users: list[dict]) -> None:
    tmp_file = USERS_FILE.with_suffix(".json.tmp")
    with open(tmp_file, "w", encoding="utf-8") as f:
        json.dump(users, f, ensure_ascii=False, indent=2)
    os.replace(tmp_file, USERS_FILE)


def find_user(users: list[dict], username: str) -> dict | None:
    target = username.strip().lower()
    for user in users:
        if user.get("username", "").strip().lower() == target:
            return user
    return None


def login_required(view_func):
    @wraps(view_func)
    def wrapped_view(*args, **kwargs):
        if "username" not in session:
            flash("Сначала выполните вход в систему.", "error")
            return redirect(url_for("login"))
        return view_func(*args, **kwargs)

    return wrapped_view


class LoginForm(FlaskForm):
    username = StringField(
        "Имя пользователя",
        validators=[DataRequired(message="Введите имя пользователя.")],
    )
    password = PasswordField(
        "Пароль",
        validators=[DataRequired(message="Введите пароль.")],
    )
    submit = SubmitField("Войти")


class RegisterUserForm(FlaskForm):
    username = StringField(
        "Имя пользователя нового аккаунта",
        validators=[
            DataRequired(message="Введите имя пользователя."),
            Length(min=3, max=32, message="Имя пользователя должно быть от 3 до 32 символов."),
        ],
    )
    password = PasswordField(
        "Пароль нового аккаунта",
        validators=[DataRequired(message="Введите пароль.")],
    )
    submit = SubmitField("Создать аккаунт")


@app.route("/", methods=["GET"])
def index():
    if "username" in session:
        return redirect(url_for("register"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        username_input = form.username.data.strip()
        password_input = form.password.data

        users = load_users()
        user = find_user(users, username_input)

        if user and check_password_hash(user["password_hash"], password_input):
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            user["last_login"] = now_str
            save_users(users)

            session["username"] = user["username"]
            flash(f"Вы вошли как {user['username']}.", "success")
            return redirect(url_for("register"))

        flash("Неверное имя пользователя или пароль.", "error")

    return render_template("login.html", form=form)


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    session.pop("username", None)
    flash("Вы вышли из аккаунта.", "success")
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
@login_required
def register():
    form = RegisterUserForm()
    users = load_users()

    if form.validate_on_submit():
        new_username = form.username.data.strip()
        new_password = form.password.data

        if find_user(users, new_username) is not None:
            flash(f"Пользователь «{new_username}» уже существует.", "error")
            return render_template("register.html", form=form, users=users)

        ok, reason = is_strong_password(new_password)
        if not ok:
            flash(f"Слабый пароль: {reason}", "error")
            return render_template("register.html", form=form, users=users)

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        new_user = {
            "username": new_username,
            "password_hash": generate_password_hash(new_password),
            "registered_at": now_str,
            "last_login": None,
        }
        users.append(new_user)
        save_users(users)

        flash(f"Учётная запись «{new_username}» успешно создана.", "success")
        return redirect(url_for("register"))

    return render_template("register.html", form=form, users=users)


if __name__ == "__main__":
    load_users()
    app.run(host="127.0.0.1", port=5000, debug=True)