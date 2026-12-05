"""Configuration for the PM3 Constructions & Contractors website.

Every setting can be overridden with an environment variable (or a .env file
loaded by your hosting platform).  Nothing secret is hard-coded here.
"""
import os
import secrets
import tempfile
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_DIR = BASE_DIR / "database"
IS_VERCEL = bool(
    os.environ.get("VERCEL")
    or os.environ.get("VERCEL_ENV")
    or os.environ.get("AWS_LAMBDA_FUNCTION_NAME")
    or not os.access(BASE_DIR, os.W_OK)
)
_VERCEL_TMP = Path(tempfile.gettempdir()) / "pm3"


def _env_bool(name, default=False):
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def _load_secret_key():
    """Use SECRET_KEY from the environment, else create + persist one locally
    so that admin sessions survive restarts."""
    key = os.environ.get("SECRET_KEY")
    if key:
        return key
    if IS_VERCEL:
        _VERCEL_TMP.mkdir(parents=True, exist_ok=True)
        keyfile = _VERCEL_TMP / ".secret_key"
        if keyfile.exists():
            return keyfile.read_text().strip()
        key = secrets.token_hex(32)
        keyfile.write_text(key)
        return key
    DB_DIR.mkdir(exist_ok=True)
    keyfile = DB_DIR / ".secret_key"
    if keyfile.exists():
        return keyfile.read_text().strip()
    key = secrets.token_hex(32)
    keyfile.write_text(key)
    try:
        os.chmod(keyfile, 0o600)
    except OSError:
        pass
    return key


# --------------------------------------------------------------------------
# Company facts (taken from the PM3 business card and the Udyam certificate)
# --------------------------------------------------------------------------
COMPANY = {
    "name": "PM3 Constructions & Contractors",
    "name_upper": "PM3 CONSTRUCTIONS & CONTRACTORS",
    "legal_name": "PM3 CONSTRUCTION AND CONTRACTORS",
    "founder": "Mrs. Mala Paramasivan",
    "founder_title": "Founder & Managing Director",
    "business_type": "Proprietorship",
    "tagline": "We Build with Strength, We Deliver with Trust.",
    "hero_line": "Building the Future with Quality, Safety and Commitment.",
    "values": ["Quality", "Safety", "Commitment"],
    "address_lines": [
        "1/138, Panchayat Office Street",
        "Ukkirankottai – 627202",
        "Manur Taluk, Tirunelveli District",
        "Tamil Nadu, India",
    ],
    "address_oneline": "1/138, Panchayat Office Street, Ukkirankottai – 627202, Manur Taluk, "
                       "Tirunelveli District, Tamil Nadu, India",
    "phones": ["8056974310", "9865442527"],
    "email": os.environ.get("COMPANY_EMAIL", "malinisivan224@gmail.com"),
    "udyam": "UDYAM-TN-18-0101122",
    "udyam_class": "Micro Enterprise",
    "udyam_date": "05 May 2026",
    "commenced": "02 November 2024",
    "gst": "33KLZPM7533N1ZX",
    # WhatsApp click-to-chat number: country code + number, digits only.
    "whatsapp": os.environ.get("WHATSAPP_NUMBER", "918056974310"),
    "map_query": "Ukkirankottai, Tirunelveli, Tamil Nadu 627202",
}

PROJECT_CATEGORIES = [
    ("civil-constructions", "Civil Construction"),
    ("wind-energy-works", "Wind Energy"),
    ("electrical-works", "Electrical Works"),
    ("em-services", "E&M Services"),
]

PROJECT_TYPES = [
    "Residential", "Commercial", "Industrial",
    "Government / Public Infrastructure", "Renewable Energy", "Other",
]

BUDGET_RANGES = [
    "Below ₹5 Lakhs", "₹5 – ₹25 Lakhs", "₹25 Lakhs – ₹1 Crore",
    "Above ₹1 Crore", "Prefer to discuss",
]

CONTACT_METHODS = ["Phone Call", "WhatsApp", "Email"]
ENQUIRY_STATUSES = ["New", "Pending", "Contacted", "Completed"]


class Config:
    SECRET_KEY = _load_secret_key()
    DATABASE = os.environ.get(
        "DATABASE_PATH",
        str(_VERCEL_TMP / "pm3.db") if IS_VERCEL else str(DB_DIR / "pm3.db"),
    )

    # Uploads ------------------------------------------------------------
    PROJECT_UPLOAD_DIR = os.environ.get(
        "PROJECT_UPLOAD_DIR",
        str(_VERCEL_TMP / "uploads" / "projects") if IS_VERCEL else str(BASE_DIR / "static" / "uploads" / "projects"),
    )
    # Customer documents are PRIVATE (not under /static) – only admins can fetch them.
    QUOTE_DOC_DIR = os.environ.get(
        "QUOTE_DOC_DIR",
        str(_VERCEL_TMP / "private_uploads") if IS_VERCEL else str(DB_DIR / "private_uploads"),
    )
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024          # 16 MB per request
    IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp", "gif"}
    DOC_EXTENSIONS = {"pdf", "jpg", "jpeg", "png", "doc", "docx", "xls", "xlsx", "dwg", "zip"}

    # Sessions / cookies -----------------------------------------------------
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _env_bool("HTTPS_ONLY", IS_VERCEL)   # set HTTPS_ONLY=1 in production
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 8                  # 8 hours

    # Public URL (used for canonical links / sitemap / emails) ---------------
    SITE_URL = os.environ.get("SITE_URL", "").rstrip("/")
    BEHIND_PROXY = _env_bool("BEHIND_PROXY", IS_VERCEL)

    # Admin bootstrap ----------------------------------------------------------
    ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD")   # if unset, a random one is generated once

    # E-mail notifications (optional) ------------------------------------------
    MAIL_ENABLED = _env_bool("MAIL_ENABLED", False)
    MAIL_SERVER = os.environ.get("MAIL_SERVER", "smtp.gmail.com")
    MAIL_PORT = int(os.environ.get("MAIL_PORT", "587"))
    MAIL_USE_TLS = _env_bool("MAIL_USE_TLS", True)
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD", "")      # Gmail: use an App Password
    MAIL_SENDER = os.environ.get("MAIL_SENDER", "") or os.environ.get("MAIL_USERNAME", "")
    MAIL_NOTIFY_TO = os.environ.get("MAIL_NOTIFY_TO", COMPANY["email"])

    # Seed sample projects on first run (clearly labelled as SAMPLE on the site)
    SEED_SAMPLE_PROJECTS = _env_bool("SEED_SAMPLE_PROJECTS", True)
