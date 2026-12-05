# PM3 Constructions & Contractors – Website + Admin Dashboard

Premium black-and-gold company website with a Netflix-style project showcase, a quote-request system
and a secure admin dashboard. Built with **Python Flask + SQLite** (MySQL-ready), vanilla HTML/CSS/JS.

> *We Build with Strength, We Deliver with Trust.* — Quality | Safety | Commitment

---------------------------------------------------------------------------------------------------

## 1. What is included

| Area | Features |
|---|---|
| Public site | Home (hero, about, services, featured projects, why-choose-us, CTA), About, Services, Projects, Contact, Request a Quote, custom 404/400/413/500 pages |
| Design | Navy/gold theme, animated hero scene (spinning wind turbines, tower crane, twinkling skyline), preloader, scroll progress bar, scroll-reveal, card spotlight/tilt, glassmorphism, marquee, animated tick on success, mobile slide-in menu, respects *reduced motion* |
| Projects | Netflix-style horizontal rows (Featured, Civil, Wind Energy, Electrical, E&M, Recently Completed) + detail modal with photo gallery |
| Quote system | All 10 requested fields, client + server validation, unique enquiry ID (`PM3-YYMMDD-XXXX`), saved to DB, optional document upload (stored privately), success screen, WhatsApp share of the ID, optional e-mail notifications |
| Contact | Phones, e-mail, address, Google Map, WhatsApp button, message form (saved in DB), floating WhatsApp button on every page |
| Admin | Login (hashed passwords, lockout after 5 failures), dashboard stats, enquiries (search/filter/paginate, view, contact via call/WhatsApp/e-mail, update status + notes, delete, download customer documents), projects (add/edit/delete, multi-photo upload, cover photo, featured/hidden/sample flags), services (add/edit/hide/delete), customer messages, customer details, change password |
| Security | CSRF tokens on every POST, password hashing (Werkzeug), HttpOnly/SameSite cookies, security headers + CSP, rate-limiting of forms and login, honeypot spam field, upload whitelist + real image validation (Pillow), private customer documents, SQL parameters everywhere, no secrets in code |
| SEO | Per-page title/description, canonical + Open Graph tags, JSON-LD (GeneralContractor), `sitemap.xml`, `robots.txt` (admin blocked) |

**Honesty rules followed:** no invented statistics, testimonials, reviews, project photos or achievements.
The only numbers shown are real facts (4 service divisions, 3 core values, Udyam & GST registration).
Project cards seeded on first run are clearly labelled **SAMPLE CONTENT** and can be removed with one click.
Service descriptions only repeat what was supplied (no unconfirmed technical capabilities).

---------------------------------------------------------------------------------------------------

## 2. Project structure

```
pm3-website/
├── app.py                 # Flask app: routes, DB, security, admin
├── config.py              # Company facts + settings (env-overridable)
├── requirements.txt
├── database/
│   ├── schema.sql         # Tables: admins, customers, enquiries, services, projects, project_images, messages
│   └── pm3.db             # created automatically on first run
├── templates/             # index, about, services, projects, contact, quote, quote_success,
│                          # admin_login, admin_dashboard, 404, base + partials (_sprite, _macros)
├── static/
│   ├── css/style.css
│   ├── js/script.js
│   ├── images/            # pm3-logo.png (cropped from your business card), favicon.png
│   └── uploads/projects/  # admin-uploaded project photos
└── README.md
```

---------------------------------------------------------------------------------------------------

## 3. Install & run locally (Windows / macOS / Linux)

Requires **Python 3.9+**.

```bash
cd pm3-website

# 1) create a virtual environment
python -m venv .venv
#   Windows:  .venv\Scripts\activate
#   macOS/Linux:  source .venv/bin/activate

# 2) install dependencies
pip install -r requirements.txt

# 3) (optional) choose your own admin password for the very first run
#   Windows (PowerShell):  $env:ADMIN_PASSWORD="ChooseAStrongPass123"
#   macOS/Linux:           export ADMIN_PASSWORD="ChooseAStrongPass123"

# 4) run
python app.py
```

Open **http://127.0.0.1:5000** (website) and **http://127.0.0.1:5000/admin** (dashboard).

* The database (`database/pm3.db`) and tables are created automatically.
* **First-run admin account:** username `admin`. If you did not set `ADMIN_PASSWORD`, a random password is
  printed in the terminal **once** – copy it, log in and change it under *Dashboard → Settings*.
* Forgot the password? `flask --app app reset-admin` (asks for a new one).

---------------------------------------------------------------------------------------------------

## 4. Using the admin dashboard

1. **Projects → Add Project:** name, location, category, description, status, upload one or many photos
   (JPG/PNG/WEBP – automatically resized and compressed). Use ★ to choose the cover photo.
   Tick **Featured** to show it in the home-page row.
2. **Projects → Remove all sample projects** once real projects are added.
3. **Enquiries:** every quote request appears here with status *New → Pending → Contacted → Completed*.
   *Contact Customer* opens call / WhatsApp / e-mail with a pre-filled message.
4. **Services:** edit text, order, icon or hide a service (the public site updates instantly).
5. **Messages / Customers:** view contact-form messages and edit customer details.

---------------------------------------------------------------------------------------------------

## 5. Configuration (environment variables)

| Variable | Purpose | Default |
|---|---|---|
| `SECRET_KEY` | Session signing key (set a long random value in production) | auto-generated & stored in `database/.secret_key` |
| `ADMIN_USERNAME` / `ADMIN_PASSWORD` | First-run admin account | `admin` / random |
| `SITE_URL` | Public URL, e.g. `https://www.pm3constructions.in` (used in sitemap/canonical) | request host |
| `HTTPS_ONLY` | `1` = secure cookies + HSTS (use when served over HTTPS) | `0` |
| `BEHIND_PROXY` | `1` when behind Nginx/Render/etc. | `0` |
| `WHATSAPP_NUMBER` | Country code + number, digits only | `918056974310` |
| `COMPANY_EMAIL` | Contact e-mail shown on site | `malinisivan224@gmail.com` |
| `DATABASE_PATH` | SQLite file location | `database/pm3.db` |
| `SEED_SAMPLE_PROJECTS` | `0` to skip labelled sample projects on first run | `1` |
| `MAIL_ENABLED` `MAIL_SERVER` `MAIL_PORT` `MAIL_USE_TLS` `MAIL_USERNAME` `MAIL_PASSWORD` `MAIL_SENDER` `MAIL_NOTIFY_TO` | E-mail notifications | disabled |

**E-mail notifications (Gmail example):** enable 2-step verification on the Gmail account, create an
*App Password*, then set `MAIL_ENABLED=1`, `MAIL_USERNAME=malinisivan224@gmail.com`,
`MAIL_PASSWORD=<app password>`. You receive an e-mail for each enquiry/message and customers who gave an
e-mail address get a confirmation containing their enquiry ID.

Company details (address, phones, GST, Udyam…) live in `config.py → COMPANY`.

---------------------------------------------------------------------------------------------------

## 6. Deploy online

### Option A – Render.com / Railway (easiest)
1. Push this folder to a GitHub repository (the `.gitignore` already excludes the DB, secrets and uploads).
2. Create a **Web Service** from the repo. Build command: `pip install -r requirements.txt`.
   Start command: `gunicorn app:app --workers 2 --bind 0.0.0.0:$PORT`
3. Add environment variables: `SECRET_KEY`, `ADMIN_PASSWORD`, `SITE_URL`, `HTTPS_ONLY=1`, `BEHIND_PROXY=1`
   (+ mail settings if wanted).
4. **Important:** SQLite and uploads live on disk. Attach a **persistent disk** (e.g. mounted at `/data`) and set
   `DATABASE_PATH=/data/pm3.db` and `QUOTE_DOC_DIR=/data/private_uploads`; for project photos mount a disk at
   `static/uploads/projects` (or move to MySQL + object storage later). Without a persistent disk, data is lost on redeploy.

### Option B – VPS (Ubuntu) with Gunicorn + Nginx  *(recommended for a permanent site)*
```bash
sudo apt update && sudo apt install -y python3-venv nginx certbot python3-certbot-nginx
sudo mkdir -p /var/www/pm3 && sudo chown $USER /var/www/pm3
# copy the project to /var/www/pm3, then:
cd /var/www/pm3 && python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
```
Create `/etc/systemd/system/pm3.service`:
```ini
[Unit]
Description=PM3 website
After=network.target
[Service]
User=www-data
WorkingDirectory=/var/www/pm3
Environment="SECRET_KEY=PUT-A-LONG-RANDOM-STRING-HERE" "ADMIN_PASSWORD=ChooseAStrongPass123"
Environment="SITE_URL=https://www.yourdomain.in" "HTTPS_ONLY=1" "BEHIND_PROXY=1"
ExecStart=/var/www/pm3/.venv/bin/gunicorn app:app --workers 2 --bind 127.0.0.1:8000
Restart=always
[Install]
WantedBy=multi-user.target
```
Nginx site (`/etc/nginx/sites-available/pm3`):
```nginx
server {
    server_name www.yourdomain.in yourdomain.in;
    client_max_body_size 20M;
    location /static/ { alias /var/www/pm3/static/; expires 7d; }
    location / { proxy_pass http://127.0.0.1:8000; proxy_set_header Host $host;
                 proxy_set_header X-Real-IP $remote_addr; proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
                 proxy_set_header X-Forwarded-Proto $scheme; }
}
```
```bash
sudo chown -R www-data /var/www/pm3/database /var/www/pm3/static/uploads
sudo ln -s /etc/nginx/sites-available/pm3 /etc/nginx/sites-enabled/ && sudo nginx -t && sudo systemctl reload nginx
sudo systemctl enable --now pm3
sudo certbot --nginx -d yourdomain.in -d www.yourdomain.in     # free HTTPS
```
Back up `database/pm3.db`, `database/private_uploads/` and `static/uploads/` regularly.

### Option C – PythonAnywhere
Upload the folder, create a virtualenv, `pip install -r requirements.txt`, add a Flask web app pointing at
`app.py` (`app` object), set the environment variables in the WSGI file, and map `/static/` to the static folder.

### After going live – Google indexing
Add the site to **Google Search Console**, submit `https://yourdomain/sitemap.xml`, and create a
**Google Business Profile** for the Ukkirankottai office.

### Moving to MySQL later
All SQL is plain and parameterised; `database/schema.sql` maps directly to MySQL (`AUTOINCREMENT` →
`AUTO_INCREMENT`, `TEXT` keys → `VARCHAR`). Replace the `sqlite3` helpers (`get_db`, `q`, `q1`, `run`) in `app.py`
with a MySQL driver (e.g. `mysql-connector-python`) and change `?` placeholders to `%s`.

---------------------------------------------------------------------------------------------------

## 7. Items for PM3 to confirm / provide

* **Vision & Mission text** on the About page is draft wording – edit `templates/about.html` if you prefer your own.
* **WhatsApp:** the button uses 8056974310 (+91). Change `WHATSAPP_NUMBER` if another number is on WhatsApp.
* **Real project photographs and details** – add through the dashboard, then remove sample projects.
* **Managing Director photo / biography** – currently an “MP” monogram; add a photo to `static/images/` and edit the card.
* **Statistics** (projects completed, years of experience, etc.) are intentionally not shown; add them only when you have confirmed figures.
* **Google Maps** pin uses “Ukkirankottai, Tirunelveli 627202”; replace the `map_query` in `config.py` with the exact Google Maps location of the office if desired.
* Fonts (Poppins, Playfair Display) load from Google Fonts; the site still works with system fonts if offline.
