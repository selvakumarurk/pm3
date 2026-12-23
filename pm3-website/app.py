"""PM3 Constructions & Contractors – company website + admin dashboard (Flask)."""
import logging
import os
import re
import secrets
import smtplib
import sqlite3
import threading
import uuid
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from functools import wraps
from pathlib import Path
from urllib.parse import quote

import click
from flask import (Flask, Response, abort, flash, g, jsonify, redirect, render_template,
                   request, send_from_directory, session, url_for)
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from config import (BASE_DIR, BUDGET_RANGES, COMPANY, CONTACT_METHODS, ENQUIRY_STATUSES,
                    PROJECT_CATEGORIES, PROJECT_TYPES, Config)
from translations import (BUDGETS_TA, CATEGORIES_TA, METHODS_TA, PROJECT_TYPES_TA, ROW_TITLES_TA,
                          SUPPORTED_LANGS, localize_project, localize_service, tr)

try:                                   # Pillow validates + optimises uploaded photos
    from PIL import Image, ImageOps
except ImportError:                    # pragma: no cover
    Image = None

app = Flask(__name__)
app.config.from_object(Config)
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 60 * 60 * 24 * 7
if app.config["BEHIND_PROXY"]:
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = app.logger

IST = timezone(timedelta(hours=5, minutes=30))
CATEGORY_LABELS = dict(PROJECT_CATEGORIES)
Path(app.config["PROJECT_UPLOAD_DIR"]).mkdir(parents=True, exist_ok=True)
Path(app.config["QUOTE_DOC_DIR"]).mkdir(parents=True, exist_ok=True)


# ==========================================================================
# Database helpers
# ==========================================================================
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"], timeout=15)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def q(sql, args=()):
    return get_db().execute(sql, args).fetchall()


def q1(sql, args=()):
    return get_db().execute(sql, args).fetchone()


def run(sql, args=()):
    db = get_db()
    cur = db.execute(sql, args)
    db.commit()
    return cur


def now_utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


SERVICE_SEED = [
    ("wind-energy-works", "Wind Energy Works", "wind", 1,
     "Works connected with wind energy infrastructure, along with related installation and engineering works.",
     "PM3 takes up works connected with wind energy infrastructure. Share your requirements with us and our "
     "team will discuss the scope of work that can be taken up for your project.",
     "Wind energy infrastructure works\nRelated installation and engineering works"),
    ("civil-constructions", "Civil Constructions", "civil", 2,
     "Civil engineering works, building construction and infrastructure development.",
     "From buildings to infrastructure, PM3 handles civil construction works with a focus on quality "
     "workmanship, safe site practices and timely communication with the client.",
     "Civil engineering works\nBuilding construction\nInfrastructure development"),
    ("electrical-works", "Electrical Works", "electrical", 3,
     "Electrical installation, electrical infrastructure and related electrical services.",
     "PM3 undertakes electrical works for projects of different kinds. Tell us about your site and we "
     "will get back to you to discuss the requirements.",
     "Electrical installation\nElectrical infrastructure\nRelated electrical services"),
    ("em-services", "E&M Services", "em", 4,
     "Electrical and mechanical services, engineering maintenance and related works.",
     "Our E&M services cover electrical and mechanical works along with engineering maintenance and "
     "related works. Contact us to discuss what your project needs.",
     "Electrical and mechanical services\nEngineering maintenance\nRelated works"),
]

SAMPLE_PROJECTS = [
    ("Sample: Commercial Building Works", "Location to be added", "civil-constructions", 1, "Completed",
     "Placeholder card showing how a civil construction project will appear on the website."),
    ("Sample: Infrastructure Development", "Location to be added", "civil-constructions", 0, "Ongoing",
     "Placeholder card. Replace with a real PM3 infrastructure project from the admin dashboard."),
    ("Sample: Wind Energy Infrastructure Works", "Location to be added", "wind-energy-works", 1, "Completed",
     "Placeholder card showing how a wind energy project will appear on the website."),
    ("Sample: Wind Installation Support Works", "Location to be added", "wind-energy-works", 0, "Ongoing",
     "Placeholder card. Add real wind energy project details and photographs from the dashboard."),
    ("Sample: Electrical Installation Works", "Location to be added", "electrical-works", 1, "Completed",
     "Placeholder card showing how an electrical project will appear on the website."),
    ("Sample: E&M Maintenance Works", "Location to be added", "em-services", 0, "Completed",
     "Placeholder card showing how an E&M services project will appear on the website."),
]


def init_db():
    """Create tables and seed first-run data. Safe to call repeatedly / from many workers."""
    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(app.config["DATABASE"], timeout=30, isolation_level=None)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA journal_mode = WAL")
        db.execute("PRAGMA foreign_keys = ON")
        db.executescript((BASE_DIR / "database" / "schema.sql").read_text(encoding="utf-8"))
        db.execute("BEGIN IMMEDIATE")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version < 1:
            stamp = now_utc()
            for slug, title, icon, order, short, long_, points in SERVICE_SEED:
                db.execute("INSERT OR IGNORE INTO services (slug,title,icon,short_desc,long_desc,points,sort_order)"
                           " VALUES (?,?,?,?,?,?,?)", (slug, title, icon, short, long_, points, order))
            if app.config["SEED_SAMPLE_PROJECTS"]:
                for title, loc, cat, feat, status, desc in SAMPLE_PROJECTS:
                    db.execute("INSERT INTO projects (title,location,category,short_desc,details,status,"
                               "is_featured,is_sample,is_published,created_at) VALUES (?,?,?,?,?,?,?,1,1,?)",
                               (title, loc, cat, desc,
                                "SAMPLE CONTENT – not a real PM3 project. Use the admin dashboard to replace "
                                "this with actual project details and photographs.", status, feat, stamp))
            db.execute("PRAGMA user_version = 1")
        admin_exists = db.execute("SELECT 1 FROM admins LIMIT 1").fetchone()
        if not admin_exists:
            password = app.config["ADMIN_PASSWORD"] or secrets.token_urlsafe(9)
            db.execute("INSERT INTO admins (username,password_hash,full_name,created_at) VALUES (?,?,?,?)",
                       (app.config["ADMIN_USERNAME"], generate_password_hash(password),
                        COMPANY["founder"], now_utc()))
            if not app.config["ADMIN_PASSWORD"]:
                print("\n" + "=" * 62 +
                      f"\n  FIRST RUN – admin account created\n  Username : {app.config['ADMIN_USERNAME']}"
                      f"\n  Password : {password}\n  Save this now and change it in Dashboard > Settings."
                      "\n" + "=" * 62 + "\n", flush=True)
        db.execute("COMMIT")
    except Exception:
        try:
            db.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        raise
    finally:
        db.close()


# ==========================================================================
# Security: CSRF, rate-limiting, headers
# ==========================================================================
def csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_urlsafe(32)
    return session["_csrf"]


def wants_json():
    return request.headers.get("X-Requested-With") == "fetch"


def current_lang():
    lang = getattr(g, "lang", None)
    if lang in SUPPORTED_LANGS:
        return lang
    cookie_lang = request.cookies.get("pm3_lang", "en")
    return cookie_lang if cookie_lang in SUPPORTED_LANGS else "en"


@app.before_request
def detect_lang():
    q_lang = request.args.get("lang")
    if q_lang in SUPPORTED_LANGS:
        g.lang = q_lang
    else:
        cookie_lang = request.cookies.get("pm3_lang", "en")
        g.lang = cookie_lang if cookie_lang in SUPPORTED_LANGS else "en"


@app.before_request
def csrf_protect():
    if request.method == "POST":
        sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token") or ""
        if not sent or not secrets.compare_digest(sent, session.get("_csrf", "")):
            if wants_json():
                return jsonify(ok=False, message=tr("msg.csrf", current_lang())), 400
            abort(400)


_hits = defaultdict(deque)
_hits_lock = threading.Lock()


def rate_limited(key, limit, window_seconds, record=True):
    """True if `key` has already made `limit` hits in the window."""
    now = datetime.now().timestamp()
    with _hits_lock:
        dq = _hits[key]
        while dq and now - dq[0] > window_seconds:
            dq.popleft()
        if len(dq) >= limit:
            return True
        if record:
            dq.append(now)
        return False


def client_ip():
    return request.remote_addr or "unknown"


@app.after_request
def security_headers(resp):
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    resp.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    resp.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; img-src 'self' data:; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com; script-src 'self'; "
        "frame-src https://www.google.com https://maps.google.com; "
        "connect-src 'self'; form-action 'self' https://wa.me; base-uri 'self'; object-src 'none'")
    if app.config["SESSION_COOKIE_SECURE"]:
        resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    if request.path.startswith("/admin"):
        resp.headers["Cache-Control"] = "no-store"
    return resp


# ==========================================================================
# Validation + formatting helpers
# ==========================================================================
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")


def clean(value, maxlen=500):
    return re.sub(r"[ \t]+", " ", (value or "").replace("\x00", "")).strip()[:maxlen]


def clean_multiline(value, maxlen=3000):
    return (value or "").replace("\x00", "").replace("\r\n", "\n").strip()[:maxlen]


def normalize_phone(raw):
    digits = re.sub(r"\D", "", raw or "")
    if digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    elif digits.startswith("0") and len(digits) == 11:
        digits = digits[1:]
    return digits if re.fullmatch(r"[6-9]\d{9}", digits) else None


def slugify(text):
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s or "item"


def wa_link(text=""):
    base = f"https://wa.me/{COMPANY['whatsapp']}"
    return f"{base}?text={quote(text)}" if text else base


@app.template_filter("ist")
def ist_filter(value, fmt="%d %b %Y, %I:%M %p"):
    if not value:
        return ""
    try:
        dt = datetime.strptime(value, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    except ValueError:
        return value
    return dt.astimezone(IST).strftime(fmt)


@app.template_filter("lines")
def lines_filter(value):
    return [ln.strip() for ln in (value or "").splitlines() if ln.strip()]


@app.context_processor
def inject_globals():
    def asset(path):
        f = BASE_DIR / "static" / path
        v = int(f.stat().st_mtime) if f.exists() else 0
        return url_for("static", filename=path, v=v)
    lang = current_lang()
    base = app.config["SITE_URL"] or request.url_root.rstrip("/")
    nav_svcs = [localize_service(s, lang) for s in q("SELECT slug,title FROM services WHERE is_active=1 ORDER BY sort_order,id")]
    cat_labels = CATEGORIES_TA if lang == "ta" else CATEGORY_LABELS
    return dict(company=COMPANY, csrf_token=csrf_token, wa_link=wa_link, asset=asset,
                year=datetime.now(IST).year, site_base=base, lang=lang,
                t=lambda key: tr(key, lang),
                nav_services=nav_svcs,
                category_labels=cat_labels)


app.jinja_env.globals["t"] = lambda key: tr(key, current_lang())


# ==========================================================================
# Uploads
# ==========================================================================
def ext_of(filename):
    return filename.rsplit(".", 1)[1].lower() if "." in filename else ""


def save_project_image(file_storage):
    """Validate + optimise a project photo. Returns stored filename or raises ValueError."""
    name = secure_filename(file_storage.filename or "")
    if not name or ext_of(name) not in app.config["IMAGE_EXTENSIONS"]:
        raise ValueError(f"'{file_storage.filename}' is not an allowed image (use JPG, PNG, WEBP or GIF).")
    stored = f"{uuid.uuid4().hex}.jpg"
    dest = Path(app.config["PROJECT_UPLOAD_DIR"]) / stored
    if Image is None:                                   # Pillow missing: keep original bytes
        stored = f"{uuid.uuid4().hex}.{ext_of(name)}"
        file_storage.save(Path(app.config["PROJECT_UPLOAD_DIR"]) / stored)
        return stored
    try:
        img = Image.open(file_storage.stream)
        img.verify()
        file_storage.stream.seek(0)
        img = ImageOps.exif_transpose(Image.open(file_storage.stream))
        img = img.convert("RGB")
        img.thumbnail((1800, 1800))
        img.save(dest, "JPEG", quality=84, optimize=True, progressive=True)
    except Exception as exc:
        raise ValueError(f"'{file_storage.filename}' is not a valid image file.") from exc
    return stored


def save_quote_document(file_storage):
    lang = current_lang()
    name = secure_filename(file_storage.filename or "")
    if not name:
        return None, None
    ext = ext_of(name)
    if ext not in app.config["DOC_EXTENSIONS"]:
        raise ValueError(tr("msg.doc_type", lang))
    head = file_storage.stream.read(8)
    file_storage.stream.seek(0)
    if ext == "pdf" and not head.startswith(b"%PDF"):
        raise ValueError(tr("msg.doc_pdf", lang))
    if ext in {"jpg", "jpeg"} and not head.startswith(b"\xff\xd8"):
        raise ValueError(tr("msg.doc_jpg", lang))
    if ext == "png" and not head.startswith(b"\x89PNG"):
        raise ValueError(tr("msg.doc_png", lang))
    stored = f"{uuid.uuid4().hex}.{ext}"
    file_storage.save(Path(app.config["QUOTE_DOC_DIR"]) / stored)
    return stored, name


def delete_file(folder, filename):
    try:
        (Path(folder) / Path(filename).name).unlink(missing_ok=True)
    except OSError:
        log.warning("Could not delete %s", filename)


# ==========================================================================
# E-mail (optional, configurable)
# ==========================================================================
def send_mail(to, subject, body, reply_to=None):
    cfg = app.config
    if not cfg["MAIL_ENABLED"] or not to or not cfg["MAIL_USERNAME"]:
        return

    def worker():
        try:
            msg = EmailMessage()
            msg["Subject"], msg["From"], msg["To"] = subject, cfg["MAIL_SENDER"], to
            if reply_to:
                msg["Reply-To"] = reply_to
            msg.set_content(body)
            with smtplib.SMTP(cfg["MAIL_SERVER"], cfg["MAIL_PORT"], timeout=20) as smtp:
                if cfg["MAIL_USE_TLS"]:
                    smtp.starttls()
                smtp.login(cfg["MAIL_USERNAME"], cfg["MAIL_PASSWORD"])
                smtp.send_message(msg)
        except Exception as exc:                               # never break the request
            log.error("E-mail to %s failed: %s", to, exc)

    threading.Thread(target=worker, daemon=True).start()


# ==========================================================================
# Project loading
# ==========================================================================
_DEFAULT_PROJECT_UPLOAD_DIR = (BASE_DIR / "static" / "uploads" / "projects").resolve()


def img_url(filename):
    if Path(app.config["PROJECT_UPLOAD_DIR"]).resolve() == _DEFAULT_PROJECT_UPLOAD_DIR:
        return url_for("static", filename=f"uploads/projects/{filename}")
    return url_for("uploaded_project_image", filename=filename)


@app.route("/uploads/projects/<path:filename>")
def uploaded_project_image(filename):
    safe_name = Path(filename).name
    upload_dir = Path(app.config["PROJECT_UPLOAD_DIR"])
    if (upload_dir / safe_name).is_file():
        return send_from_directory(upload_dir, safe_name)
    return send_from_directory(_DEFAULT_PROJECT_UPLOAD_DIR, safe_name)


def load_projects(published_only=True, localize=False):
    lang = current_lang() if localize else "en"
    sql = "SELECT * FROM projects" + (" WHERE is_published=1" if published_only else "")
    rows = q(sql + " ORDER BY is_featured DESC, id DESC")
    imgs = defaultdict(list)
    for im in q("SELECT * FROM project_images ORDER BY is_cover DESC, id"):
        imgs[im["project_id"]].append(dict(id=im["id"], url=img_url(im["filename"]),
                                           is_cover=bool(im["is_cover"]), caption=im["caption"] or ""))
    out = []
    for r in rows:
        d = dict(r)
        d["category_label"] = CATEGORY_LABELS.get(r["category"], r["category"])
        d["images"] = imgs.get(r["id"], [])
        d["cover"] = d["images"][0]["url"] if d["images"] else None
        if localize:
            d = localize_project(d, lang)
        out.append(d)
    return out


def project_rows(projects):
    lang = current_lang()
    def pick(f):
        return [p for p in projects if f(p)]
    spec = [
        ("featured", "Featured Projects", pick(lambda p: p["is_featured"])),
        ("civil", "Civil Construction Projects", pick(lambda p: p["category"] == "civil-constructions")),
        ("wind", "Wind Energy Projects", pick(lambda p: p["category"] == "wind-energy-works")),
        ("electrical", "Electrical Works", pick(lambda p: p["category"] == "electrical-works")),
        ("em", "E&M Services Projects", pick(lambda p: p["category"] == "em-services")),
        ("recent", "Recently Completed Projects",
         sorted(pick(lambda p: p["status"] == "Completed"), key=lambda p: p["id"], reverse=True)[:12]),
    ]
    return [
        dict(key=k, title=ROW_TITLES_TA.get(k, t) if lang == "ta" else t, items=i)
        for k, t, i in spec if i
    ]


def public_project_json(projects):
    return {p["id"]: dict(id=p["id"], title=p["title"], location=p["location"], category=p["category"],
                          category_label=p["category_label"], short_desc=p["short_desc"],
                          details=p["details"] or "", status=p.get("status_label", p["status"]),
                          completed_on=p["completed_on"] or "",
                          is_sample=bool(p["is_sample"]), images=p["images"]) for p in projects}


# ==========================================================================
# Public pages
# ==========================================================================
def page(template, **ctx):
    return render_template(template, **ctx)


@app.route("/lang/<lang_code>")
def set_language(lang_code):
    lang = lang_code if lang_code in SUPPORTED_LANGS else "en"
    nxt = request.args.get("next") or url_for("index")
    if not nxt.startswith("/") or nxt.startswith("//"):
        nxt = url_for("index")
    resp = redirect(nxt)
    resp.set_cookie("pm3_lang", lang, max_age=60 * 60 * 24 * 365, samesite="Lax", httponly=False)
    return resp


@app.route("/")
def index():
    lang = current_lang()
    services_ = [localize_service(s, lang) for s in q("SELECT * FROM services WHERE is_active=1 ORDER BY sort_order,id")]
    projects = load_projects(localize=True)
    featured = [p for p in projects if p["is_featured"]] or projects[:8]
    return page("index.html", services=services_, featured=featured,
                featured_title=ROW_TITLES_TA["featured"] if lang == "ta" else "Featured Projects",
                projects_json=public_project_json(projects))


@app.route("/about")
def about():
    return page("about.html")


@app.route("/services")
def services():
    lang = current_lang()
    services_ = [localize_service(s, lang) for s in q("SELECT * FROM services WHERE is_active=1 ORDER BY sort_order,id")]
    return page("services.html", services=services_)


@app.route("/projects")
def projects():
    allp = load_projects(localize=True)
    return page("projects.html", rows=project_rows(allp), projects_json=public_project_json(allp),
                total=len(allp), sample_count=sum(1 for p in allp if p["is_sample"]))


@app.route("/contact")
def contact():
    return page("contact.html")


@app.route("/contact/send", methods=["POST"])
def contact_send():
    lang = current_lang()
    if request.form.get("website"):                                    # honeypot
        return jsonify(ok=True, message=tr("msg.contact_ok", lang)) if wants_json() else redirect(url_for("contact"))
    if rate_limited(f"contact:{client_ip()}", 6, 3600):
        msg = tr("msg.contact_rate", lang)
        return (jsonify(ok=False, message=msg), 429) if wants_json() else (msg, 429)
    name = clean(request.form.get("name"), 80)
    phone_raw = clean(request.form.get("phone"), 20)
    phone = normalize_phone(phone_raw) if phone_raw else None
    email = clean(request.form.get("email"), 120)
    subject = clean(request.form.get("subject"), 120)
    message = clean_multiline(request.form.get("message"), 2000)
    errors = {}
    if len(name) < 2:
        errors["name"] = tr("msg.err_name", lang)
    if not phone and not email:
        errors["phone"] = tr("msg.err_phone_or_email", lang)
    if phone_raw and not phone:
        errors["phone"] = tr("msg.err_phone", lang)
    if email and not EMAIL_RE.match(email):
        errors["email"] = tr("msg.err_email", lang)
    if len(message) < 10:
        errors["message"] = tr("msg.err_message", lang)
    if errors:
        return jsonify(ok=False, errors=errors, message=tr("msg.fix_fields", lang)), 422
    run("INSERT INTO messages (name,phone,email,subject,message,created_at) VALUES (?,?,?,?,?,?)",
        (name, phone, email or None, subject or None, message, now_utc()))
    send_mail(app.config["MAIL_NOTIFY_TO"], f"New website message from {name}",
              f"Name: {name}\nPhone: {phone or '-'}\nEmail: {email or '-'}\nSubject: {subject or '-'}\n\n{message}",
              reply_to=email or None)
    if wants_json():
        return jsonify(ok=True, message=tr("msg.contact_ok", lang))
    flash(tr("msg.contact_ok", lang), "success")
    return redirect(url_for("contact"))


def new_enquiry_id():
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    for _ in range(10):
        eid = "PM3-" + datetime.now(IST).strftime("%y%m%d") + "-" + "".join(secrets.choice(alphabet) for _ in range(4))
        if not q1("SELECT 1 FROM enquiries WHERE enquiry_id=?", (eid,)):
            return eid
    return "PM3-" + secrets.token_hex(5).upper()


def _quote_options(lang):
    ptypes = [(v, PROJECT_TYPES_TA.get(v, v) if lang == "ta" else v) for v in PROJECT_TYPES]
    budgets = [(v, BUDGETS_TA.get(v, v) if lang == "ta" else v) for v in BUDGET_RANGES]
    methods = [(v, METHODS_TA.get(v, v) if lang == "ta" else v) for v in CONTACT_METHODS]
    return ptypes, budgets, methods


@app.route("/quote", methods=["GET", "POST"])
def quote_page():
    lang = current_lang()
    services_ = [localize_service(s, lang) for s in q("SELECT id,slug,title FROM services WHERE is_active=1 ORDER BY sort_order,id")]
    ptypes_opt, budgets_opt, methods_opt = _quote_options(lang)
    if request.method == "GET":
        return page("quote.html", services=services_, project_types=ptypes_opt, budgets=budgets_opt,
                    methods=methods_opt, preselect=request.args.get("service", ""), values={})

    f = request.form
    if f.get("website"):                                                  # honeypot -> silently accept
        return jsonify(ok=True, enquiry_id="PM3-000000-XXXX", message="Submitted.") if wants_json() else redirect(url_for("index"))
    if rate_limited(f"quote:{client_ip()}", 8, 3600):
        msg = tr("msg.quote_rate", lang) + COMPANY["phones"][0] + "."
        return (jsonify(ok=False, message=msg), 429) if wants_json() else (msg, 429)

    name = clean(f.get("name"), 80)
    phone = normalize_phone(f.get("phone"))
    email = clean(f.get("email"), 120)
    service_slug = clean(f.get("service"), 60)
    location = clean(f.get("location"), 160)
    ptype = clean(f.get("project_type"), 60)
    description = clean_multiline(f.get("description"), 3000)
    budget = clean(f.get("budget"), 60)
    method = clean(f.get("contact_method"), 20)

    service = q1("SELECT id,title FROM services WHERE slug=? AND is_active=1", (service_slug,))
    errors = {}
    if len(name) < 2:
        errors["name"] = tr("msg.err_full_name", lang)
    if not phone:
        errors["phone"] = tr("msg.err_phone", lang)
    if email and not EMAIL_RE.match(email):
        errors["email"] = tr("msg.err_email", lang)
    if method not in CONTACT_METHODS:
        errors["contact_method"] = tr("msg.err_method", lang)
    elif method == "Email" and not email:
        errors["email"] = tr("msg.err_email_method", lang)
    if not service and service_slug not in ("other", "ofc-works"):
        errors["service"] = tr("msg.err_service", lang)
    if len(location) < 2:
        errors["location"] = tr("msg.err_location", lang)
    if ptype not in PROJECT_TYPES:
        errors["project_type"] = tr("msg.err_ptype", lang)
    if len(description) < 15:
        errors["description"] = tr("msg.err_desc", lang)
    if budget and budget not in BUDGET_RANGES:
        budget = ""

    doc_stored = doc_name = None
    upload = request.files.get("document")
    if upload and upload.filename:
        try:
            doc_stored, doc_name = save_quote_document(upload)
        except ValueError as exc:
            errors["document"] = str(exc)

    if errors:
        if doc_stored:
            delete_file(app.config["QUOTE_DOC_DIR"], doc_stored)
        if wants_json():
            return jsonify(ok=False, errors=errors, message=tr("msg.fix_fields", lang)), 422
        return page("quote.html", services=services_, project_types=ptypes_opt, budgets=budgets_opt,
                    methods=methods_opt, preselect=service_slug, values=f, errors=errors), 422

    try:
        db = get_db()
        stamp = now_utc()
        cust = q1("SELECT id FROM customers WHERE phone=?", (phone,))
        if cust:
            cid = cust["id"]
            db.execute("UPDATE customers SET name=?, email=COALESCE(NULLIF(?,''),email) WHERE id=?", (name, email, cid))
        else:
            cid = db.execute("INSERT INTO customers (name,phone,email,created_at) VALUES (?,?,?,?)",
                             (name, phone, email or None, stamp)).lastrowid
        eid = new_enquiry_id()
        service_title = (
            service["title"]
            if service
            else ("Optical Fiber Cable (OFC) Works" if service_slug == "ofc-works" else "Other / Not sure")
        )
        db.execute(
            "INSERT INTO enquiries (enquiry_id,customer_id,service_id,service_name,project_location,project_type,"
            "description,budget,contact_method,document_path,document_name,status,ip_address,created_at,updated_at)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,'New',?,?,?)",
            (eid, cid, service["id"] if service else None, service_title, location, ptype, description,
             budget or None, method, doc_stored, doc_name, client_ip(), stamp, stamp))
        db.commit()
    except sqlite3.Error:
        log.exception("Could not save enquiry")
        if doc_stored:
            delete_file(app.config["QUOTE_DOC_DIR"], doc_stored)
        msg = tr("msg.quote_save_err", lang)
        return (jsonify(ok=False, message=msg), 500) if wants_json() else (msg, 500)

    send_mail(app.config["MAIL_NOTIFY_TO"], f"New quote enquiry {eid} – {service_title}",
              f"Enquiry ID: {eid}\nName: {name}\nMobile: {phone}\nEmail: {email or '-'}\nService: {service_title}\n"
              f"Location: {location}\nProject type: {ptype}\nBudget: {budget or '-'}\nContact via: {method}\n\n{description}",
              reply_to=email or None)
    if email:
        send_mail(email, f"We received your enquiry {eid} – PM3 Constructions & Contractors",
                  f"Dear {name},\n\nThank you for contacting PM3 Constructions & Contractors.\n"
                  f"Your enquiry ID is {eid}. Our team will review your request and contact you by {method.lower()}.\n\n"
                  f"Phone: {', '.join(COMPANY['phones'])}\n\n{COMPANY['tagline']}\n{COMPANY['name']}")
    method_label = METHODS_TA.get(method, method) if lang == "ta" else method.lower()
    if wants_json():
        return jsonify(ok=True, enquiry_id=eid, name=name, method=method_label,
                       message=tr("msg.quote_ok", lang),
                       whatsapp=wa_link(f"Hello PM3, I submitted a quote enquiry. My enquiry ID is {eid}."))
    return redirect(url_for("quote_success", enquiry_id=eid))


@app.route("/quote/success/<enquiry_id>")
def quote_success(enquiry_id):
    row = q1("SELECT e.enquiry_id, e.contact_method, c.name FROM enquiries e JOIN customers c ON c.id=e.customer_id"
             " WHERE e.enquiry_id=?", (enquiry_id,))
    if not row:
        abort(404)
    lang = current_lang()
    enq = dict(row)
    enq["contact_method_label"] = METHODS_TA.get(row["contact_method"], row["contact_method"]) if lang == "ta" else row["contact_method"].lower()
    return page("quote_success.html", enq=enq)


@app.route("/robots.txt")
def robots():
    base = app.config["SITE_URL"] or request.url_root.rstrip("/")
    return Response(f"User-agent: *\nDisallow: /admin\nDisallow: /quote/success/\nSitemap: {base}/sitemap.xml\n",
                    mimetype="text/plain")


@app.route("/sitemap.xml")
def sitemap():
    base = app.config["SITE_URL"] or request.url_root.rstrip("/")
    urls = ["/", "/about", "/services", "/projects", "/contact", "/quote"]
    xml = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    xml += [f"<url><loc>{base}{u}</loc></url>" for u in urls]
    xml.append("</urlset>")
    return Response("\n".join(xml), mimetype="application/xml")


@app.route("/favicon.ico")
def favicon():
    return send_from_directory(app.static_folder + "/images", "favicon.png", mimetype="image/png")


# ==========================================================================
# Admin: authentication
# ==========================================================================
def admin_required(view):
    @wraps(view)
    def wrapped(*a, **kw):
        if not session.get("admin_id"):
            return redirect(url_for("admin_login"))
        return view(*a, **kw)
    return wrapped


DUMMY_HASH = generate_password_hash("not-a-real-password")


@app.route("/admin")
def admin_root():
    return redirect(url_for("admin_dashboard" if session.get("admin_id") else "admin_login"))


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if session.get("admin_id"):
        return redirect(url_for("admin_dashboard"))
    if request.method == "POST":
        username = clean(request.form.get("username"), 60).lower()
        password = request.form.get("password") or ""
        key = f"login:{client_ip()}:{username}"
        if rate_limited(key, 5, 15 * 60, record=False):
            flash("Too many failed attempts. Please wait 15 minutes and try again.", "error")
            return page("admin_login.html"), 429
        admin = q1("SELECT * FROM admins WHERE lower(username)=?", (username,))
        ok = check_password_hash(admin["password_hash"] if admin else DUMMY_HASH, password)
        if admin and ok:
            session.clear()
            session.permanent = True
            session["admin_id"] = admin["id"]
            session["admin_name"] = admin["full_name"] or admin["username"]
            csrf_token()
            run("UPDATE admins SET last_login=? WHERE id=?", (now_utc(), admin["id"]))
            return redirect(url_for("admin_dashboard"))
        rate_limited(key, 5, 15 * 60)                                     # record failure
        flash("Invalid username or password.", "error")
        return page("admin_login.html"), 401
    return page("admin_login.html")


@app.route("/admin/logout", methods=["POST"])
def admin_logout():
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("admin_login"))


# ==========================================================================
# Admin: dashboard
# ==========================================================================
ADMIN_TABS = ["overview", "enquiries", "projects", "services", "messages", "customers", "settings"]


def enquiry_dict(r):
    phone = r["phone"]
    summary = f"Hello {r['name']}, this is PM3 Constructions & Contractors regarding your enquiry {r['enquiry_id']}."
    d = dict(r)
    d.update(
        created_ist=ist_filter(r["created_at"]), updated_ist=ist_filter(r["updated_at"]),
        date_short=ist_filter(r["created_at"], "%d %b %Y"),
        doc_url=url_for("admin_enquiry_document", row_id=r["id"]) if r["document_path"] else None,
        tel=f"tel:+91{phone}", wa=f"https://wa.me/91{phone}?text={quote(summary)}",
        mailto=(f"mailto:{r['email']}?subject={quote('Your enquiry ' + r['enquiry_id'] + ' – PM3')}" if r["email"] else None))
    d.pop("document_path", None)
    d.pop("ip_address", None)
    return d


@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    tab = request.args.get("tab", "overview")
    if tab not in ADMIN_TABS:
        tab = "overview"
    counts = {s: 0 for s in ENQUIRY_STATUSES}
    for r in q("SELECT status, COUNT(*) n FROM enquiries GROUP BY status"):
        counts[r["status"]] = r["n"]
    counts["Total"] = sum(counts[s] for s in ENQUIRY_STATUSES)
    unread = q1("SELECT COUNT(*) n FROM messages WHERE is_read=0")["n"]
    ctx = dict(tab=tab, counts=counts, unread=unread, statuses=ENQUIRY_STATUSES)

    enquiry_sql = ("SELECT e.*, c.name, c.phone, c.email FROM enquiries e JOIN customers c ON c.id=e.customer_id")
    if tab == "overview":
        ctx["recent"] = [enquiry_dict(r) for r in q(enquiry_sql + " ORDER BY e.id DESC LIMIT 6")]
        ctx["by_service"] = q("SELECT service_name, COUNT(*) n FROM enquiries GROUP BY service_name ORDER BY n DESC")
        ctx["sample_count"] = q1("SELECT COUNT(*) n FROM projects WHERE is_sample=1")["n"]
        ctx["project_count"] = q1("SELECT COUNT(*) n FROM projects")["n"]
        ctx["last_login"] = q1("SELECT last_login FROM admins WHERE id=?", (session["admin_id"],))["last_login"]
        ctx["recent_messages"] = q("SELECT * FROM messages ORDER BY id DESC LIMIT 4")
    elif tab == "enquiries":
        status = request.args.get("status", "")
        search = clean(request.args.get("q"), 60)
        page_no = max(request.args.get("page", 1, type=int) or 1, 1)
        where, args = [], []
        if status in ENQUIRY_STATUSES:
            where.append("e.status=?")
            args.append(status)
        if search:
            where.append("(e.enquiry_id LIKE ? OR c.name LIKE ? OR c.phone LIKE ? OR e.project_location LIKE ?"
                         " OR e.service_name LIKE ?)")
            args += [f"%{search}%"] * 5
        clause = (" WHERE " + " AND ".join(where)) if where else ""
        per = 20
        total = q1("SELECT COUNT(*) n FROM enquiries e JOIN customers c ON c.id=e.customer_id" + clause, args)["n"]
        rows = q(enquiry_sql + clause + " ORDER BY e.id DESC LIMIT ? OFFSET ?", [*args, per, (page_no - 1) * per])
        enq = [enquiry_dict(r) for r in rows]
        ctx.update(enquiries=enq, enquiries_json={e["id"]: e for e in enq}, f_status=status, f_q=search, page_no=page_no,
                   pages=max((total + per - 1) // per, 1), total_found=total)
    elif tab == "projects":
        ctx["projects_list"] = load_projects(published_only=False)
        ctx["projects_json"] = {p["id"]: p for p in ctx["projects_list"]}
        ctx["categories"] = PROJECT_CATEGORIES
    elif tab == "services":
        ctx["services_list"] = [dict(r) for r in q("SELECT * FROM services ORDER BY sort_order,id")]
        ctx["services_json"] = {s["id"]: s for s in ctx["services_list"]}
    elif tab == "messages":
        ctx["messages"] = q("SELECT * FROM messages ORDER BY id DESC LIMIT 200")
    elif tab == "customers":
        ctx["customers"] = [dict(r) for r in q(
            "SELECT c.*, (SELECT COUNT(*) FROM enquiries e WHERE e.customer_id=c.id) AS enquiry_count"
            " FROM customers c ORDER BY c.id DESC")]
        ctx["customers_json"] = {c["id"]: c for c in ctx["customers"]}
    return page("admin_dashboard.html", **ctx)


def back(tab, **kw):
    return redirect(url_for("admin_dashboard", tab=tab, **kw))


# ---- enquiries ---------------------------------------------------------------
@app.route("/admin/enquiries/<int:row_id>/update", methods=["POST"])
@admin_required
def admin_enquiry_update(row_id):
    status = request.form.get("status")
    if status not in ENQUIRY_STATUSES:
        flash("Invalid status.", "error")
        return back("enquiries")
    notes = clean_multiline(request.form.get("admin_notes"), 2000)
    cur = run("UPDATE enquiries SET status=?, admin_notes=?, updated_at=? WHERE id=?",
              (status, notes, now_utc(), row_id))
    flash("Enquiry updated." if cur.rowcount else "Enquiry not found.", "success" if cur.rowcount else "error")
    return redirect(request.form.get("return_to") if (request.form.get("return_to") or "").startswith("/admin/dashboard")
                    else url_for("admin_dashboard", tab="enquiries"))


@app.route("/admin/enquiries/<int:row_id>/delete", methods=["POST"])
@admin_required
def admin_enquiry_delete(row_id):
    row = q1("SELECT document_path FROM enquiries WHERE id=?", (row_id,))
    if row:
        run("DELETE FROM enquiries WHERE id=?", (row_id,))
        if row["document_path"]:
            delete_file(app.config["QUOTE_DOC_DIR"], row["document_path"])
        flash("Enquiry deleted.", "success")
    return back("enquiries")


@app.route("/admin/enquiries/<int:row_id>/document")
@admin_required
def admin_enquiry_document(row_id):
    row = q1("SELECT document_path, document_name FROM enquiries WHERE id=?", (row_id,))
    if not row or not row["document_path"]:
        abort(404)
    return send_from_directory(app.config["QUOTE_DOC_DIR"], Path(row["document_path"]).name, as_attachment=True,
                               download_name=row["document_name"] or row["document_path"])


# ---- projects ----------------------------------------------------------------
@app.route("/admin/projects/save", methods=["POST"])
@admin_required
def admin_project_save():
    f = request.form
    pid = f.get("id", type=int)
    title, location = clean(f.get("title"), 140), clean(f.get("location"), 160)
    category, short = clean(f.get("category"), 60), clean(f.get("short_desc"), 300)
    details = clean_multiline(f.get("details"), 4000)
    status = f.get("status") if f.get("status") in ("Completed", "Ongoing") else "Completed"
    completed_on = clean(f.get("completed_on"), 40)
    featured, published = int(bool(f.get("is_featured"))), int(bool(f.get("is_published")))
    sample = int(bool(f.get("is_sample")))
    if len(title) < 3 or len(location) < 2 or len(short) < 10 or category not in CATEGORY_LABELS:
        flash("Please fill title, location, category and a short description (10+ characters).", "error")
        return back("projects")
    stamp = now_utc()
    if pid and q1("SELECT 1 FROM projects WHERE id=?", (pid,)):
        run("UPDATE projects SET title=?,location=?,category=?,short_desc=?,details=?,status=?,completed_on=?,"
            "is_featured=?,is_published=?,is_sample=? WHERE id=?",
            (title, location, category, short, details, status, completed_on, featured, published, sample, pid))
    else:
        pid = run("INSERT INTO projects (title,location,category,short_desc,details,status,completed_on,is_featured,"
                  "is_sample,is_published,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                  (title, location, category, short, details, status, completed_on, featured, sample, published,
                   stamp)).lastrowid
    added, problems = 0, []
    has_cover = q1("SELECT 1 FROM project_images WHERE project_id=? AND is_cover=1", (pid,))
    for fs in request.files.getlist("images"):
        if not fs or not fs.filename:
            continue
        try:
            fname = save_project_image(fs)
        except ValueError as exc:
            problems.append(str(exc))
            continue
        run("INSERT INTO project_images (project_id,filename,is_cover,created_at) VALUES (?,?,?,?)",
            (pid, fname, 0 if has_cover else 1, stamp))
        has_cover = True
        added += 1
    flash(f"Project saved{f' with {added} new photo(s)' if added else ''}.", "success")
    for p in problems:
        flash(p, "error")
    return back("projects")


@app.route("/admin/projects/<int:pid>/delete", methods=["POST"])
@admin_required
def admin_project_delete(pid):
    files = [r["filename"] for r in q("SELECT filename FROM project_images WHERE project_id=?", (pid,))]
    run("DELETE FROM projects WHERE id=?", (pid,))
    for fn in files:
        delete_file(app.config["PROJECT_UPLOAD_DIR"], fn)
    flash("Project deleted.", "success")
    return back("projects")


@app.route("/admin/projects/remove-samples", methods=["POST"])
@admin_required
def admin_remove_samples():
    for p in q("SELECT id FROM projects WHERE is_sample=1"):
        for r in q("SELECT filename FROM project_images WHERE project_id=?", (p["id"],)):
            delete_file(app.config["PROJECT_UPLOAD_DIR"], r["filename"])
    n = run("DELETE FROM projects WHERE is_sample=1").rowcount
    flash(f"Removed {n} sample project(s).", "success")
    return back("projects")


@app.route("/admin/images/<int:img_id>/delete", methods=["POST"])
@admin_required
def admin_image_delete(img_id):
    row = q1("SELECT * FROM project_images WHERE id=?", (img_id,))
    if row:
        run("DELETE FROM project_images WHERE id=?", (img_id,))
        delete_file(app.config["PROJECT_UPLOAD_DIR"], row["filename"])
        if row["is_cover"]:
            nxt = q1("SELECT id FROM project_images WHERE project_id=? ORDER BY id LIMIT 1", (row["project_id"],))
            if nxt:
                run("UPDATE project_images SET is_cover=1 WHERE id=?", (nxt["id"],))
        flash("Photo removed.", "success")
    return back("projects")


@app.route("/admin/images/<int:img_id>/cover", methods=["POST"])
@admin_required
def admin_image_cover(img_id):
    row = q1("SELECT project_id FROM project_images WHERE id=?", (img_id,))
    if row:
        run("UPDATE project_images SET is_cover=0 WHERE project_id=?", (row["project_id"],))
        run("UPDATE project_images SET is_cover=1 WHERE id=?", (img_id,))
        flash("Cover photo updated.", "success")
    return back("projects")


# ---- services ----------------------------------------------------------------
@app.route("/admin/services/save", methods=["POST"])
@admin_required
def admin_service_save():
    f = request.form
    sid = f.get("id", type=int)
    title = clean(f.get("title"), 80)
    icon = f.get("icon") if f.get("icon") in ("wind", "civil", "electrical", "em") else "civil"
    short, long_ = clean(f.get("short_desc"), 300), clean_multiline(f.get("long_desc"), 2000)
    points = "\n".join(ln.strip() for ln in clean_multiline(f.get("points"), 1000).splitlines() if ln.strip())
    order, active = f.get("sort_order", 0, type=int) or 0, int(bool(f.get("is_active")))
    if len(title) < 3 or len(short) < 10:
        flash("Service title and a short description (10+ characters) are required.", "error")
        return back("services")
    try:
        if sid and q1("SELECT 1 FROM services WHERE id=?", (sid,)):
            run("UPDATE services SET title=?,icon=?,short_desc=?,long_desc=?,points=?,sort_order=?,is_active=? WHERE id=?",
                (title, icon, short, long_, points, order, active, sid))
        else:
            slug, n = slugify(title), 2
            base = slug
            while q1("SELECT 1 FROM services WHERE slug=?", (slug,)):
                slug, n = f"{base}-{n}", n + 1
            run("INSERT INTO services (slug,title,icon,short_desc,long_desc,points,sort_order,is_active)"
                " VALUES (?,?,?,?,?,?,?,?)", (slug, title, icon, short, long_, points, order, active))
        flash("Service saved.", "success")
    except sqlite3.Error:
        log.exception("service save")
        flash("Could not save the service.", "error")
    return back("services")


@app.route("/admin/services/<int:sid>/delete", methods=["POST"])
@admin_required
def admin_service_delete(sid):
    run("DELETE FROM services WHERE id=?", (sid,))
    flash("Service deleted (existing enquiries keep their service name).", "success")
    return back("services")


# ---- messages / customers / settings ------------------------------------------
@app.route("/admin/messages/<int:mid>/<action>", methods=["POST"])
@admin_required
def admin_message_action(mid, action):
    if action == "read":
        run("UPDATE messages SET is_read=1 WHERE id=?", (mid,))
    elif action == "unread":
        run("UPDATE messages SET is_read=0 WHERE id=?", (mid,))
    elif action == "delete":
        run("DELETE FROM messages WHERE id=?", (mid,))
        flash("Message deleted.", "success")
    else:
        abort(404)
    return back("messages")


@app.route("/admin/customers/<int:cid>/update", methods=["POST"])
@admin_required
def admin_customer_update(cid):
    name = clean(request.form.get("name"), 80)
    phone = normalize_phone(request.form.get("phone"))
    email = clean(request.form.get("email"), 120)
    notes = clean_multiline(request.form.get("notes"), 1000)
    if len(name) < 2 or not phone or (email and not EMAIL_RE.match(email)):
        flash("Enter a valid name, 10-digit mobile number and (optional) email.", "error")
        return back("customers")
    try:
        run("UPDATE customers SET name=?, phone=?, email=?, notes=? WHERE id=?",
            (name, phone, email or None, notes, cid))
        flash("Customer details updated.", "success")
    except sqlite3.IntegrityError:
        flash("Another customer already uses that mobile number.", "error")
    return back("customers")


@app.route("/admin/customers/<int:cid>/delete", methods=["POST"])
@admin_required
def admin_customer_delete(cid):
    if q1("SELECT 1 FROM enquiries WHERE customer_id=?", (cid,)):
        flash("This customer has enquiries. Delete their enquiries first.", "error")
    else:
        run("DELETE FROM customers WHERE id=?", (cid,))
        flash("Customer deleted.", "success")
    return back("customers")


@app.route("/admin/password", methods=["POST"])
@admin_required
def admin_password():
    admin = q1("SELECT * FROM admins WHERE id=?", (session["admin_id"],))
    cur, new, conf = (request.form.get(k) or "" for k in ("current", "new", "confirm"))
    if not check_password_hash(admin["password_hash"], cur):
        flash("Current password is incorrect.", "error")
    elif len(new) < 10 or new.lower() == new or not re.search(r"\d", new):
        flash("New password must be 10+ characters and include upper-case letters and numbers.", "error")
    elif new != conf:
        flash("New passwords do not match.", "error")
    else:
        run("UPDATE admins SET password_hash=? WHERE id=?", (generate_password_hash(new), admin["id"]))
        flash("Password changed successfully.", "success")
    return back("settings")


# ==========================================================================
# Errors
# ==========================================================================
def error_response(code, title, text):
    if wants_json():
        return jsonify(ok=False, message=text), code
    return render_template("404.html", code=code, title=title, text=text), code


@app.errorhandler(404)
def e404(_e):
    lang = current_lang()
    return error_response(404, tr("err.404_title", lang), tr("err.404_text", lang))


@app.errorhandler(400)
def e400(_e):
    lang = current_lang()
    return error_response(400, tr("err.400_title", lang), tr("err.400_text", lang))


@app.errorhandler(413)
def e413(_e):
    lang = current_lang()
    return error_response(413, tr("err.413_title", lang), tr("err.413_text", lang))


@app.errorhandler(500)
def e500(_e):
    lang = current_lang()
    return error_response(500, tr("err.500_title", lang), tr("err.500_text", lang))


# ==========================================================================
# CLI + entry point
# ==========================================================================
@app.cli.command("reset-admin")
@click.option("--username", default=None)
@click.password_option()
def reset_admin(username, password):
    """Create or reset an admin account:  flask --app app reset-admin"""
    username = (username or app.config["ADMIN_USERNAME"]).lower()
    h = generate_password_hash(password)
    db = get_db()
    if db.execute("SELECT 1 FROM admins WHERE lower(username)=?", (username,)).fetchone():
        db.execute("UPDATE admins SET password_hash=? WHERE lower(username)=?", (h, username))
    else:
        db.execute("INSERT INTO admins (username,password_hash,full_name,created_at) VALUES (?,?,?,?)",
                   (username, h, username, now_utc()))
    db.commit()
    click.echo(f"Admin '{username}' is ready.")


init_db()

if __name__ == "__main__":
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "5000")),
            debug=os.environ.get("FLASK_DEBUG", "0") == "1")
