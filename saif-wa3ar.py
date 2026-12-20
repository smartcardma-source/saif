
import os
import sqlite3
import uuid
from pathlib import Path
from functools import wraps

from flask import (
    Flask, request, redirect, session,
    render_template_string, url_for, abort
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret")

SUPER_USER = os.environ.get("SUPERADMIN_USERNAME", "owner")
SUPER_PASS = os.environ.get("SUPERADMIN_PASSWORD", "ChangeMe123!")

BASE = Path(__file__).resolve().parent
UPLOADS = BASE / "static" / "uploads"
UPLOADS.mkdir(parents=True, exist_ok=True)
DB = BASE / "myspace.db"

app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

COLORS = ["yellow", "pink", "blue", "green", "purple", "orange"]
ALLOWED = {"png", "jpg", "jpeg", "webp", "gif"}


def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con


def columns(con, table):
    return {r["name"] for r in con.execute(
        f"PRAGMA table_info({table})"
    )}


def setup():
    with db() as con:
        con.execute("""
        CREATE TABLE IF NOT EXISTS admins(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            active INTEGER DEFAULT 1
        )""")

        con.execute("""
        CREATE TABLE IF NOT EXISTS notes(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            color TEXT DEFAULT 'yellow',
            image TEXT DEFAULT '',
            author_name TEXT DEFAULT 'Admin',
            kind TEXT DEFAULT 'note'
        )""")

        con.execute("""
        CREATE TABLE IF NOT EXISTS settings(
            name TEXT PRIMARY KEY,
            value TEXT
        )""")

        defaults = {
            "site_title": "MySpace ✦",
            "site_description": "Our little corner of the internet.",
            "background": "#171727",
            "background_image": ""
        }

        for key, value in defaults.items():
            con.execute(
                "INSERT OR IGNORE INTO settings VALUES (?,?)",
                (key, value)
            )

        # Upgrade an older MySpace database
        note_cols = columns(con, "notes")
        upgrades = {
            "image": "TEXT DEFAULT ''",
            "author_name": "TEXT DEFAULT 'Admin'",
            "kind": "TEXT DEFAULT 'note'"
        }
        for name, definition in upgrades.items():
            if name not in note_cols:
                con.execute(
                    f"ALTER TABLE notes ADD COLUMN {name} {definition}"
                )


setup()


def settings():
    with db() as con:
        rows = con.execute("SELECT * FROM settings").fetchall()
    return {r["name"]: r["value"] for r in rows}


def save_setting(key, value):
    with db() as con:
        con.execute(
            "INSERT OR REPLACE INTO settings VALUES (?,?)",
            (key, value)
        )


def remove_image(filename):
    if filename:
        path = UPLOADS / Path(filename).name
        if path.exists():
            path.unlink()


def upload(file):
    if not file or not file.filename:
        return ""

    safe = secure_filename(file.filename)
    ext = safe.rsplit(".", 1)[-1].lower() if "." in safe else ""

    if ext not in ALLOWED:
        raise ValueError("Only PNG, JPG, WEBP and GIF are allowed.")

    filename = uuid.uuid4().hex + "." + ext
    file.save(UPLOADS / filename)
    return filename


def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get("role"):
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return wrapper


def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if session.get("role") not in ("admin", "super"):
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return wrapper


def super_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if session.get("role") != "super":
            abort(403)
        return f(*args, **kwargs)
    return wrapper


STYLE = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
*{box-sizing:border-box}
body{
 margin:0;padding:24px 15px;min-height:100vh;
 color:white;font-family:Inter,Arial;
 background:BG;
 background-image:BG_IMAGE;
 background-position:center;background-size:cover;
 background-attachment:fixed
}
.container{max-width:1050px;margin:auto}
header{display:flex;justify-content:space-between;align-items:center;
 gap:15px;padding:15px 0 35px}
.logo{font-size:27px;font-weight:800}
.logo span{color:#c4b5fd}
.hero{text-align:center;padding:55px 15px;margin-bottom:35px;
 background:#111827aa;border-radius:25px;backdrop-filter:blur(10px);
 overflow-wrap:anywhere}
.hero h1{font-size:clamp(32px,7vw,65px);margin:0 0 15px}
.hero p{color:#ddd;line-height:1.7}
.notes{display:grid;grid-template-columns:repeat(auto-fit,minmax(225px,1fr));gap:23px}
.note{padding:22px;min-height:180px;color:#292929;
 border-radius:6px 6px 23px 6px;box-shadow:0 12px 30px #0003;
 transform:rotate(-1deg);overflow-wrap:anywhere}
.note:nth-child(even){transform:rotate(1deg)}
.note h2{font-size:21px;margin:0 0 12px}
.note p{white-space:pre-wrap;line-height:1.7}
.note img{width:100%;max-height:230px;object-fit:cover;border-radius:12px}
.yellow{background:#fde68a}.pink{background:#fbcfe8}
.blue{background:#bfdbfe}.green{background:#bbf7d0}
.purple{background:#ddd6fe}.orange{background:#fed7aa}
.author{font-size:12px;opacity:.7;margin-top:15px}
.sticker{font-size:35px;text-align:center}
.panel{background:#ffffff12;border:1px solid #ffffff25;
 border-radius:20px;padding:23px;margin:18px 0;backdrop-filter:blur(10px)}
input,textarea,select{width:100%;padding:13px;margin:8px 0 17px;
 border:1px solid #ffffff25;border-radius:11px;background:#202034;color:white}
input[type=file]{background:transparent}
input[type=color]{height:48px}
textarea{min-height:100px}
label{font-size:13px;color:#ddd}
.btn{display:inline-block;background:#8b5cf6;color:white;
 padding:12px 18px;border:0;border-radius:11px;text-decoration:none;
 cursor:pointer;font-weight:600}
.actions{display:flex;gap:15px;flex-wrap:wrap}
a{color:#c4b5fd}
footer{text-align:center;color:#aaa;padding:45px}
@media(max-width:500px){.hero{padding:40px 12px}}
</style>
"""


def render(content, **kwargs):
    s = settings()
    bg = s.get("background", "#171727")
    if not __import__("re").fullmatch(r"#[0-9a-fA-F]{6}", bg):
        bg = "#171727"

    image = s.get("background_image", "")
    bg_image = (
        f"url('{url_for('static', filename='uploads/' + image)}')"
        if image else "none"
    )

    css = STYLE.replace("BG_IMAGE", bg_image).replace("BG", bg)
    return render_template_string(css + content, settings=s, **kwargs)


@app.route("/")
def home():
    with db() as con:
        notes = con.execute(
            "SELECT * FROM notes ORDER BY id DESC"
        ).fetchall()

    return render("""
    <div class="container">
    <header>
      <div class="logo">{{ settings.site_title }}</div>
      <a class="btn" href="{{ url_for('login') }}">Login</a>
    </header>

    <section class="hero">
      <h1>{{ settings.site_title }}</h1>
      <p>{{ settings.site_description }}</p>
    </section>

    <section class="notes">
    {% for n in notes %}
      <article class="note {{ n.color }}">
        {% if n.kind == 'sticker' %}
          <div class="sticker">✦</div>
        {% endif %}
        <h2>{{ n.title }}</h2>
        <p>{{ n.content }}</p>
        {% if n.image %}
          <img src="{{ url_for('static', filename='uploads/' + n.image) }}">
        {% endif %}
        <div class="author">Posted by {{ n.author_name }}</div>
      </article>
    {% endfor %}
    </section>
    <footer>MySpace Community ✦</footer>
    </div>
    """, notes=notes)


@app.route("/login", methods=["GET", "POST"])
def login():
    error = ""

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if username == SUPER_USER and check_password_hash(
            generate_password_hash(SUPER_PASS), password
        ):
            session.clear()
            session["role"] = "super"
            session["username"] = SUPER_USER
            return redirect(url_for("super_panel"))

        with db() as con:
            user = con.execute(
                "SELECT * FROM admins WHERE username=? AND active=1",
                (username,)
            ).fetchone()

        if user and check_password_hash(user["password"], password):
            session.clear()
            session["role"] = "admin"
            session["username"] = user["username"]
            session["admin_id"] = user["id"]
            return redirect(url_for("admin_panel"))

        error = "Incorrect login details."

    return render("""
    <div class="container">
    <div class="panel">
      <h1>MySpace Login</h1>
      <p>{{ error }}</p>
      <form method="post">
        <label>Username</label>
        <input name="username" required>
        <label>Password</label>
        <input type="password" name="password" required>
        <button class="btn">Login</button>
      </form>
      <a href="/">Back to website</a>
    </div>
    </div>
    """, error=error)


@app.route("/admin")
@admin_required
def admin_panel():
    if session["role"] == "super":
        return redirect(url_for("super_panel"))

    return render("""
    <div class="container">
    <header>
      <div class="logo">Admin Panel</div>
      <a href="{{ url_for('logout') }}">Logout</a>
    </header>

    <div class="panel">
      <h2>Welcome, {{ session_name }} ✦</h2>
      <p>You can publish your own notes and stickers.</p>
      <form method="post" action="{{ url_for('publish') }}"
            enctype="multipart/form-data">

        <label>Title</label>
        <input name="title" maxlength="180" required>

        <label>Message</label>
        <textarea name="content" maxlength="5000" required></textarea>

        <label>Post type</label>
        <select name="kind">
          <option value="note">Sticky note</option>
          <option value="sticker">Sticker</option>
        </select>

        <label>Color</label>
        <select name="color">
          {% for c in colors %}
          <option value="{{ c }}">{{ c }}</option>
          {% endfor %}
        </select>

        <label>Image (optional)</label>
        <input type="file" name="image" accept=".jpg,.jpeg,.png,.webp,.gif">

        <button class="btn">Publish ✦</button>
      </form>
    </div>
    <a href="/">View website</a>
    </div>
    """, session_name=session["username"], colors=COLORS)


@app.route("/admin/publish", methods=["POST"])
@admin_required
def publish():
    if session["role"] != "admin":
        abort(403)

    title = request.form.get("title", "").strip()
    content = request.form.get("content", "").strip()
    color = request.form.get("color", "yellow")
    kind = request.form.get("kind", "note")

    if not title or not content or len(title) > 180 or len(content) > 5000:
        abort(400)

    if color not in COLORS or kind not in ("note", "sticker"):
        abort(400)

    try:
        image = upload(request.files.get("image"))
    except ValueError as e:
        return str(e), 400

    with db() as con:
        con.execute("""
        INSERT INTO notes(title,content,color,image,author_name,kind)
        VALUES(?,?,?,?,?,?)
        """, (
            title, content, color, image,
            session["username"], kind
        ))

    return redirect(url_for("admin_panel"))


@app.route("/super")
@super_required
def super_panel():
    with db() as con:
        admins = con.execute(
            "SELECT * FROM admins ORDER BY id DESC"
        ).fetchall()
        notes = con.execute(
            "SELECT * FROM notes ORDER BY id DESC"
        ).fetchall()

    return render("""
    <div class="container">
    <header>
      <div class="logo">Super Admin ✦</div>
      <a href="{{ url_for('logout') }}">Logout</a>
    </header>

    <div class="panel">
      <h2>Create Admin Account +</h2>
      <form method="post" action="{{ url_for('create_admin') }}">
        <label>Admin username</label>
        <input name="username" maxlength="40" required>
        <label>Password</label>
        <input name="password" type="password" minlength="8" required>
        <button class="btn">Create Admin</button>
      </form>
    </div>

    <h2>Manage Admins</h2>
    {% for a in admins %}
    <div class="panel">
      <h3>{{ a.username }}</h3>
      <p>Status: {{ 'Active' if a.active else 'Disabled' }}</p>
      <div class="actions">
        <form method="post" action="{{ url_for('toggle_admin', admin_id=a.id) }}">
          <button class="btn">
            {{ 'Disable' if a.active else 'Activate' }}
          </button>
        </form>
        <form method="post" action="{{ url_for('delete_admin', admin_id=a.id) }}"
              onsubmit="return confirm('Delete this admin?')">
          <button class="btn">Delete</button>
        </form>
      </div>
    </div>
    {% endfor %}

    <div class="panel">
      <h2>Website design</h2>
      <form method="post" action="{{ url_for('update_design') }}"
            enctype="multipart/form-data">
        <label>Website title</label>
        <input name="title" value="{{ settings.site_title }}" required>
        <label>Long description</label>
        <textarea name="description">{{ settings.site_description }}</textarea>
        <label>Background color</label>
        <input type="color" name="background" value="{{ settings.background }}">
        <label>Background image</label>
        <input type="file" name="background_image" accept="image/*">
        <button class="btn">Save Design</button>
      </form>
    </div>

    <h2>All Community Posts</h2>
    {% for n in notes %}
    <div class="panel">
      <h3>{{ n.title }}</h3>
      <p>{{ n.content }}</p>
      <p>By: {{ n.author_name }}</p>
      <form method="post" action="{{ url_for('delete_note', note_id=n.id) }}">
        <button class="btn">Delete Post</button>
      </form>
    </div>
    {% endfor %}
    <a href="/">View public website</a>
    </div>
    """, admins=admins, notes=notes)


@app.route("/super/create-admin", methods=["POST"])
@super_required
def create_admin():
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")

    if (
        not username or len(username) > 40
        or not username.replace("_", "").isalnum()
        or len(password) < 8
        or username == SUPER_USER
    ):
        return "Invalid username or password", 400

    try:
        with db() as con:
            con.execute(
                "INSERT INTO admins(username,password) VALUES(?,?)",
                (username, generate_password_hash(password))
            )
    except sqlite3.IntegrityError:
        return "Username already exists", 409

    return redirect(url_for("super_panel"))


@app.route("/super/toggle/<int:admin_id>", methods=["POST"])
@super_required
def toggle_admin(admin_id):
    with db() as con:
        con.execute("""
        UPDATE admins SET active =
        CASE WHEN active=1 THEN 0 ELSE 1 END
        WHERE id=?
        """, (admin_id,))
    return redirect(url_for("super_panel"))


@app.route("/super/delete-admin/<int:admin_id>", methods=["POST"])
@super_required
def delete_admin(admin_id):
    with db() as con:
        con.execute("DELETE FROM admins WHERE id=?", (admin_id,))
    return redirect(url_for("super_panel"))


@app.route("/super/design", methods=["POST"])
@super_required
def update_design():
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    background = request.form.get("background", "#171727")

    import re
    if (
        not title or len(title) > 180
        or len(description) > 2000
        or not re.fullmatch(r"#[0-9a-fA-F]{6}", background)
    ):
        return "Invalid design settings", 400

    save_setting("site_title", title)
    save_setting("site_description", description)
    save_setting("background", background)

    file = request.files.get("background_image")
    if file and file.filename:
        try:
            new_image = upload(file)
        except ValueError as e:
            return str(e), 400

        old = settings().get("background_image", "")
        save_setting("background_image", new_image)
        remove_image(old)

    return redirect(url_for("super_panel"))


@app.route("/super/delete-note/<int:note_id>", methods=["POST"])
@super_required
def delete_note(note_id):
    with db() as con:
        note = con.execute(
            "SELECT image FROM notes WHERE id=?", (note_id,)
        ).fetchone()

        if note:
            remove_image(note["image"])
            con.execute("DELETE FROM notes WHERE id=?", (note_id,))

    return redirect(url_for("super_panel"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


@app.route("/admin")
def admin_redirect():
    return redirect(url_for("admin_panel"))


@app.errorhandler(413)
def too_large(error):
    return "Maximum upload size is 5 MB.", 413


if __name__ == "__main__":
    app.run(debug=True)
