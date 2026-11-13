import os
import sqlite3
import uuid
from datetime import datetime
from functools import wraps
from io import BytesIO

from flask import (
    Flask, render_template, request, redirect, url_for, flash,
    session, send_file, abort
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
UPLOAD_DIR = os.path.join(INSTANCE_DIR, "uploads")
DB_PATH = os.path.join(INSTANCE_DIR, "birth_certificate.db")
os.makedirs(UPLOAD_DIR, exist_ok=True)

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-demo-secret-key")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB
app.config["UPLOAD_FOLDER"] = UPLOAD_DIR
ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg"}

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    with get_db() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('applicant','officer','admin')),
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            applicant_id INTEGER NOT NULL,
            child_name TEXT NOT NULL,
            dob TEXT NOT NULL,
            gender TEXT NOT NULL,
            place_of_birth TEXT NOT NULL,
            father_name TEXT NOT NULL,
            mother_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            address TEXT NOT NULL,
            document_name TEXT NOT NULL,
            stored_document TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Submitted',
            remarks TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            reviewed_at TEXT,
            FOREIGN KEY(applicant_id) REFERENCES users(id)
        );
        """)
        # Demo accounts for project evaluation. Change these passwords before any real deployment.
        seeds = [
            ("Demo Officer", "officer@birthdemo.com", "Officer@123", "officer"),
            ("Demo Administrator", "admin@birthdemo.com", "Admin@123", "admin"),
        ]
        for name, email, password, role in seeds:
            exists = db.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()
            if not exists:
                db.execute(
                    "INSERT INTO users(full_name,email,password_hash,role,created_at) VALUES(?,?,?,?,?)",
                    (name, email, generate_password_hash(password), role, datetime.now().isoformat(timespec="seconds"))
                )

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped

def role_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if "user_id" not in session:
                flash("Please log in to continue.", "warning")
                return redirect(url_for("login"))
            if session.get("role") not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator

@app.context_processor
def inject_user():
    return {"current_user": session.get("full_name"), "current_role": session.get("role")}

@app.route("/")
def home():
    return render_template("home.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        if not name or not email or not password:
            flash("Please fill in all required fields.", "danger")
        elif password != confirm:
            flash("Passwords do not match.", "danger")
        elif len(password) < 8:
            flash("Password must contain at least 8 characters.", "danger")
        else:
            try:
                with get_db() as db:
                    db.execute(
                        "INSERT INTO users(full_name,email,password_hash,role,created_at) VALUES(?,?,?,?,?)",
                        (name, email, generate_password_hash(password), "applicant",
                         datetime.now().isoformat(timespec="seconds"))
                    )
                flash("Registration successful. Please log in.", "success")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("This email is already registered.", "danger")
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        with get_db() as db:
            user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["full_name"] = user["full_name"]
            session["role"] = user["role"]
            flash("Welcome back, " + user["full_name"] + "!", "success")
            if user["role"] == "applicant":
                return redirect(url_for("applicant_dashboard"))
            if user["role"] == "officer":
                return redirect(url_for("officer_dashboard"))
            return redirect(url_for("admin_dashboard"))
        flash("Invalid email or password.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("home"))

@app.route("/applicant")
@role_required("applicant")
def applicant_dashboard():
    with get_db() as db:
        applications = db.execute(
            "SELECT * FROM applications WHERE applicant_id=? ORDER BY id DESC",
            (session["user_id"],)
        ).fetchall()
    return render_template("applicant_dashboard.html", applications=applications)

@app.route("/apply", methods=["GET", "POST"])
@role_required("applicant")
def apply():
    if request.method == "POST":
        fields = ["child_name", "dob", "gender", "place_of_birth", "father_name",
                  "mother_name", "phone", "address"]
        values = {field: request.form.get(field, "").strip() for field in fields}
        upload = request.files.get("document")
        if any(not value for value in values.values()):
            flash("Please complete every application field.", "danger")
        elif not upload or upload.filename == "":
            flash("Please upload one supporting document.", "danger")
        elif not allowed_file(upload.filename):
            flash("Only PDF, PNG, JPG and JPEG files are allowed.", "danger")
        else:
            original_name = secure_filename(upload.filename)
            stored_name = uuid.uuid4().hex + "_" + original_name
            upload.save(os.path.join(UPLOAD_DIR, stored_name))
            with get_db() as db:
                db.execute("""
                    INSERT INTO applications(
                        applicant_id, child_name, dob, gender, place_of_birth,
                        father_name, mother_name, phone, address,
                        document_name, stored_document, status, created_at
                    ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
                """, (
                    session["user_id"], values["child_name"], values["dob"],
                    values["gender"], values["place_of_birth"], values["father_name"],
                    values["mother_name"], values["phone"], values["address"],
                    original_name, stored_name, "Submitted",
                    datetime.now().isoformat(timespec="seconds")
                ))
                app_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
            flash(f"Application BC-{datetime.now().year}-{app_id:05d} submitted successfully.", "success")
            return redirect(url_for("applicant_dashboard"))
    return render_template("application_form.html")

@app.route("/application/<int:application_id>")
@login_required
def application_detail(application_id):
    with get_db() as db:
        application = db.execute("""
            SELECT a.*, u.full_name AS applicant_name, u.email AS applicant_email
            FROM applications a JOIN users u ON a.applicant_id=u.id
            WHERE a.id=?
        """, (application_id,)).fetchone()
    if not application:
        abort(404)
    if session["role"] == "applicant" and application["applicant_id"] != session["user_id"]:
        abort(403)
    return render_template("application_detail.html", application=application)

@app.route("/document/<int:application_id>")
@login_required
def view_document(application_id):
    with get_db() as db:
        item = db.execute("SELECT * FROM applications WHERE id=?", (application_id,)).fetchone()
    if not item:
        abort(404)
    if session["role"] == "applicant" and item["applicant_id"] != session["user_id"]:
        abort(403)
    path = os.path.join(UPLOAD_DIR, item["stored_document"])
    if not os.path.isfile(path):
        abort(404)
    return send_file(path, as_attachment=True, download_name=item["document_name"])

@app.route("/officer")
@role_required("officer", "admin")
def officer_dashboard():
    with get_db() as db:
        applications = db.execute("""
            SELECT a.*, u.full_name AS applicant_name
            FROM applications a JOIN users u ON a.applicant_id=u.id
            ORDER BY CASE a.status WHEN 'Submitted' THEN 1 WHEN 'Under Verification' THEN 2 ELSE 3 END, a.id DESC
        """).fetchall()
    return render_template("officer_dashboard.html", applications=applications)

@app.route("/review/<int:application_id>", methods=["POST"])
@role_required("officer", "admin")
def review_application(application_id):
    status = request.form.get("status")
    remarks = request.form.get("remarks", "").strip()
    if status not in {"Under Verification", "Approved", "Rejected"}:
        flash("Invalid status selected.", "danger")
        return redirect(url_for("officer_dashboard"))
    if status == "Rejected" and not remarks:
        flash("Please enter a reason before rejecting an application.", "danger")
        return redirect(url_for("officer_dashboard"))
    with get_db() as db:
        item = db.execute("SELECT id FROM applications WHERE id=?", (application_id,)).fetchone()
        if not item:
            abort(404)
        db.execute(
            "UPDATE applications SET status=?, remarks=?, reviewed_at=? WHERE id=?",
            (status, remarks, datetime.now().isoformat(timespec="seconds"), application_id)
        )
    flash(f"Application updated to: {status}.", "success")
    return redirect(url_for("officer_dashboard"))

@app.route("/certificate/<int:application_id>")
@role_required("applicant", "officer", "admin")
def certificate(application_id):
    with get_db() as db:
        item = db.execute("""
            SELECT a.*, u.full_name AS applicant_name
            FROM applications a JOIN users u ON a.applicant_id=u.id
            WHERE a.id=?
        """, (application_id,)).fetchone()
    if not item:
        abort(404)
    if session["role"] == "applicant" and item["applicant_id"] != session["user_id"]:
        abort(403)
    if item["status"] != "Approved":
        flash("A certificate is available only after approval.", "warning")
        return redirect(url_for("application_detail", application_id=application_id))

    output = BytesIO()
    pdf = canvas.Canvas(output, pagesize=A4)
    width, height = A4
    cert_no = f"BC-{datetime.now().year}-{item['id']:05d}"
    pdf.setStrokeColorRGB(0.12, 0.30, 0.52)
    pdf.setLineWidth(3)
    pdf.rect(35, 35, width - 70, height - 70)
    pdf.setStrokeColorRGB(0.75, 0.60, 0.25)
    pdf.setLineWidth(1)
    pdf.rect(43, 43, width - 86, height - 86)
    pdf.setFont("Helvetica-Bold", 20)
    pdf.drawCentredString(width / 2, height - 105, "BIRTH CERTIFICATE")
    pdf.setFont("Helvetica", 10)
    pdf.drawCentredString(width / 2, height - 125, "ACADEMIC PROJECT DEMONSTRATION COPY")
    pdf.line(85, height - 145, width - 85, height - 145)
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(75, height - 185, f"Certificate No.: {cert_no}")
    pdf.setFont("Helvetica", 12)
    rows = [
        ("Child Name", item["child_name"]),
        ("Date of Birth", item["dob"]),
        ("Gender", item["gender"]),
        ("Place of Birth", item["place_of_birth"]),
        ("Father's Name", item["father_name"]),
        ("Mother's Name", item["mother_name"]),
        ("Applicant", item["applicant_name"]),
        ("Application Status", item["status"]),
        ("Date Issued", datetime.now().strftime("%d-%m-%Y")),
    ]
    y = height - 230
    for label, value in rows:
        pdf.setFont("Helvetica-Bold", 11)
        pdf.drawString(85, y, label + ":")
        pdf.setFont("Helvetica", 11)
        pdf.drawString(230, y, str(value)[:65])
        y -= 32
    pdf.setFont("Helvetica-Oblique", 9)
    pdf.drawCentredString(width / 2, 90, "This is a sample certificate generated for an academic software project.")
    pdf.save()
    output.seek(0)
    return send_file(output, as_attachment=True, download_name=f"{cert_no}.pdf", mimetype="application/pdf")

@app.route("/admin")
@role_required("admin")
def admin_dashboard():
    with get_db() as db:
        total = db.execute("SELECT COUNT(*) FROM applications").fetchone()[0]
        submitted = db.execute("SELECT COUNT(*) FROM applications WHERE status='Submitted'").fetchone()[0]
        pending = db.execute("SELECT COUNT(*) FROM applications WHERE status='Under Verification'").fetchone()[0]
        approved = db.execute("SELECT COUNT(*) FROM applications WHERE status='Approved'").fetchone()[0]
        rejected = db.execute("SELECT COUNT(*) FROM applications WHERE status='Rejected'").fetchone()[0]
        users = db.execute("SELECT id,full_name,email,role,created_at FROM users ORDER BY id DESC").fetchall()
    stats = {"total": total, "submitted": submitted, "pending": pending,
             "approved": approved, "rejected": rejected}
    return render_template("admin_dashboard.html", stats=stats, users=users)

@app.route("/admin/create-officer", methods=["POST"])
@role_required("admin")
def create_officer():
    name = request.form.get("full_name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    if not name or not email or len(password) < 8:
        flash("Enter a name, valid email and password of at least 8 characters.", "danger")
    else:
        try:
            with get_db() as db:
                db.execute(
                    "INSERT INTO users(full_name,email,password_hash,role,created_at) VALUES(?,?,?,?,?)",
                    (name, email, generate_password_hash(password), "officer",
                     datetime.now().isoformat(timespec="seconds"))
                )
            flash("Officer account created successfully.", "success")
        except sqlite3.IntegrityError:
            flash("That email address is already registered.", "danger")
    return redirect(url_for("admin_dashboard"))

@app.errorhandler(403)
def forbidden(error):
    return render_template("error.html", code=403, message="You do not have permission to view this page."), 403

@app.errorhandler(404)
def not_found(error):
    return render_template("error.html", code=404, message="The requested page or record was not found."), 404

@app.errorhandler(413)
def too_large(error):
    flash("File is too large. Maximum upload size is 5 MB.", "danger")
    return redirect(request.referrer or url_for("applicant_dashboard"))

init_db()

if __name__ == "__main__":
    app.run(debug=True)
