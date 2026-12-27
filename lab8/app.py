import json
from datetime import datetime
from functools import wraps
from pathlib import Path
from flask import (
    Flask,
    Response,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.config["SECRET_KEY"] = "dev-secret-key-lab8-change-me"

BASE_DIR = Path(__file__).resolve().parent
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{BASE_DIR / 'blog.db'}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)

post_tags = db.Table(
    "post_tags",
    db.Column("post_id", db.Integer, db.ForeignKey("post.id"), primary_key=True),
    db.Column("tag_id", db.Integer, db.ForeignKey("tag.id"), primary_key=True),
)


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    posts = db.relationship("Post", backref="author", lazy=True)


class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    posts = db.relationship("Post", backref="category", lazy=True)


class Tag(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)


class Post(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    is_private = db.Column(db.Boolean, default=False, nullable=False)

    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey("category.id"), nullable=True)
    tags = db.relationship("Tag", secondary=post_tags, backref="posts")


def login_required(view_func):
    @wraps(view_func)
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session:
            flash("Требуется авторизация.", "error")
            return redirect(url_for("login"))
        return view_func(*args, **kwargs)

    return wrapped_view


def get_current_user() -> User | None:
    user_id = session.get("user_id")
    if user_id is None:
        return None
    return db.session.get(User, user_id)


def seed_initial_data() -> None:
    db.create_all()
    if not User.query.filter_by(username="admin").first():
        admin = User(
            username="admin",
            password_hash=generate_password_hash("Admin123!"),
        )
        db.session.add(admin)

    if not Category.query.filter_by(name="Общее").first():
        db.session.add(Category(name="Общее"))

    if not Tag.query.filter_by(name="новости").first():
        db.session.add(Tag(name="новости"))

    db.session.commit()


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = User.query.filter_by(username=username).first()

        if user and check_password_hash(user.password_hash, password):
            session["user_id"] = user.id
            session["username"] = user.username
            flash(f"Вы вошли как {user.username}.", "success")
            return redirect(url_for("index"))

        flash("Неверный логин или пароль.", "error")

    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    flash("Вы вышли из аккаунта.", "success")
    return redirect(url_for("index"))


@app.route("/", methods=["GET"])
def index():
    current_user = get_current_user()
    is_auth = current_user is not None

    category_id = request.args.get("category_id", type=int)
    author_id = request.args.get("author_id", type=int)
    tag_id = request.args.get("tag_id", type=int)

    query = Post.query
    if not is_auth:
        query = query.filter(Post.is_private.is_(False))

    if category_id:
        query = query.filter(Post.category_id == category_id)
    if author_id:
        query = query.filter(Post.user_id == author_id)
    if tag_id:
        query = query.filter(Post.tags.any(Tag.id == tag_id))

    posts = query.order_by(Post.created_at.desc()).all()
    categories = Category.query.order_by(Category.name).all()
    authors = User.query.order_by(User.username).all()
    tags = Tag.query.order_by(Tag.name).all()

    return render_template(
        "index.html",
        posts=posts,
        categories=categories,
        authors=authors,
        tags=tags,
        selected_category=category_id,
        selected_author=author_id,
        selected_tag=tag_id,
        is_auth=is_auth,
    )


@app.route("/manage", methods=["GET"])
@login_required
def manage():
    posts = Post.query.order_by(Post.created_at.desc()).all()
    categories = Category.query.order_by(Category.name).all()
    tags = Tag.query.order_by(Tag.name).all()
    return render_template("manage.html", posts=posts, categories=categories, tags=tags)


# --- CRUD Категорий ---
@app.route("/categories/create", methods=["POST"])
@login_required
def create_category():
    name = request.form.get("name", "").strip()
    if not name:
        flash("Название категории не может быть пустым.", "error")
    elif Category.query.filter_by(name=name).first():
        flash("Такая категория уже существует.", "error")
    else:
        db.session.add(Category(name=name))
        db.session.commit()
        flash("Категория добавлена.", "success")
    return redirect(url_for("manage"))


@app.route("/categories/<int:category_id>/update", methods=["POST"])
@login_required
def update_category(category_id: int):
    category = db.session.get(Category, category_id)
    name = request.form.get("name", "").strip()
    if category and name:
        category.name = name
        db.session.commit()
        flash("Категория обновлена.", "success")
    return redirect(url_for("manage"))


@app.route("/categories/<int:category_id>/delete", methods=["POST"])
@login_required
def delete_category(category_id: int):
    category = db.session.get(Category, category_id)
    if category:
        for post in category.posts:
            post.category_id = None
        db.session.delete(category)
        db.session.commit()
        flash("Категория удалена.", "success")
    return redirect(url_for("manage"))


# --- CRUD Тегов ---
@app.route("/tags/create", methods=["POST"])
@login_required
def create_tag():
    name = request.form.get("name", "").strip().lower()
    if not name:
        flash("Название тега не может быть пустым.", "error")
    elif Tag.query.filter_by(name=name).first():
        flash("Такой тег уже существует.", "error")
    else:
        db.session.add(Tag(name=name))
        db.session.commit()
        flash("Тег добавлен.", "success")
    return redirect(url_for("manage"))


@app.route("/tags/<int:tag_id>/update", methods=["POST"])
@login_required
def update_tag(tag_id: int):
    tag = db.session.get(Tag, tag_id)
    name = request.form.get("name", "").strip().lower()
    if tag and name:
        tag.name = name
        db.session.commit()
        flash("Тег обновлён.", "success")
    return redirect(url_for("manage"))


@app.route("/tags/<int:tag_id>/delete", methods=["POST"])
@login_required
def delete_tag(tag_id: int):
    tag = db.session.get(Tag, tag_id)
    if tag:
        db.session.delete(tag)
        db.session.commit()
        flash("Тег удалён.", "success")
    return redirect(url_for("manage"))


# --- CRUD Постов ---
@app.route("/posts/create", methods=["POST"])
@login_required
def create_post():
    user = get_current_user()
    title = request.form.get("title", "").strip()
    content = request.form.get("content", "").strip()
    category_id = request.form.get("category_id", type=int)
    is_private = bool(request.form.get("is_private"))
    tag_ids = [int(tid) for tid in request.form.getlist("tag_ids")]

    if not title or not content:
        flash("Заполните заголовок и текст поста.", "error")
        return redirect(url_for("manage"))

    selected_tags = Tag.query.filter(Tag.id.in_(tag_ids)).all() if tag_ids else []
    post = Post(
        title=title,
        content=content,
        user_id=user.id,
        category_id=category_id if category_id else None,
        is_private=is_private,
        tags=selected_tags,
    )
    db.session.add(post)
    db.session.commit()
    flash("Пост создан.", "success")
    return redirect(url_for("manage"))


@app.route("/posts/<int:post_id>/update", methods=["POST"])
@login_required
def update_post(post_id: int):
    post = db.session.get(Post, post_id)
    if not post:
        flash("Пост не найден.", "error")
        return redirect(url_for("manage"))

    title = request.form.get("title", "").strip()
    content = request.form.get("content", "").strip()
    category_id = request.form.get("category_id", type=int)
    is_private = bool(request.form.get("is_private"))
    tag_ids = [int(tid) for tid in request.form.getlist("tag_ids")]

    if title:
        post.title = title
    if content:
        post.content = content
    post.category_id = category_id if category_id else None
    post.is_private = is_private
    post.tags = Tag.query.filter(Tag.id.in_(tag_ids)).all() if tag_ids else []

    db.session.commit()
    flash("Пост обновлён.", "success")
    return redirect(url_for("manage"))


@app.route("/posts/<int:post_id>/delete", methods=["POST"])
@login_required
def delete_post(post_id: int):
    post = db.session.get(Post, post_id)
    if post:
        db.session.delete(post)
        db.session.commit()
        flash("Пост удалён.", "success")
    return redirect(url_for("manage"))


# --- Дамп и импорт записей ---
@app.route("/dump/export", methods=["GET"])
@login_required
def export_dump():
    posts = Post.query.order_by(Post.id).all()
    payload = [
        {
            "title": p.title,
            "content": p.content,
            "author": p.author.username if p.author else "admin",
            "category": p.category.name if p.category else None,
            "tags": [t.name for t in p.tags],
            "is_private": p.is_private,
            "created_at": p.created_at.isoformat(),
        }
        for p in posts
    ]
    raw_json = json.dumps(payload, ensure_ascii=False, indent=2)
    return Response(
        raw_json,
        mimetype="application/json; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=posts_dump.json"},
    )


@app.route("/dump/import", methods=["POST"])
@login_required
def import_dump():
    dump_file = request.files.get("dump_file")
    if not dump_file or dump_file.filename == "":
        flash("Выберите JSON-файл дампа.", "error")
        return redirect(url_for("manage"))

    try:
        items = json.load(dump_file)
    except json.JSONDecodeError:
        flash("Некорректный JSON-файл.", "error")
        return redirect(url_for("manage"))

    if not isinstance(items, list):
        flash("Дамп должен содержать список записей.", "error")
        return redirect(url_for("manage"))

    current_user = get_current_user()
    imported_count = 0

    for item in items:
        if not isinstance(item, dict) or not item.get("title") or not item.get("content"):
            continue

        author_name = (item.get("author") or current_user.username).strip()
        author = User.query.filter_by(username=author_name).first()
        if not author:
            author = User(
                username=author_name,
                password_hash=generate_password_hash("ImportedUser123!"),
            )
            db.session.add(author)
            db.session.flush()

        category_name = (item.get("category") or "").strip()
        category = None
        if category_name:
            category = Category.query.filter_by(name=category_name).first()
            if not category:
                category = Category(name=category_name)
                db.session.add(category)
                db.session.flush()

        tag_objs = []
        for raw_tag in item.get("tags", []):
            tag_name = str(raw_tag).strip().lower()
            if not tag_name:
                continue
            tag = Tag.query.filter_by(name=tag_name).first()
            if not tag:
                tag = Tag(name=tag_name)
                db.session.add(tag)
                db.session.flush()
            tag_objs.append(tag)

        created_dt = datetime.utcnow()
        if item.get("created_at"):
            try:
                created_dt = datetime.fromisoformat(str(item["created_at"]))
            except ValueError:
                pass

        post = Post(
            title=str(item["title"]).strip(),
            content=str(item["content"]).strip(),
            user_id=author.id,
            category_id=category.id if category else None,
            is_private=bool(item.get("is_private", False)),
            created_at=created_dt,
            tags=tag_objs,
        )
        db.session.add(post)
        imported_count += 1

    db.session.commit()
    flash(f"Импортировано записей: {imported_count}.", "success")
    return redirect(url_for("manage"))


if __name__ == "__main__":
    with app.app_context():
        seed_initial_data()
    app.run(host="127.0.0.1", port=5000, debug=True)