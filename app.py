from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash
)

import sqlite3
import os
import uuid

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from werkzeug.utils import secure_filename
from functools import wraps

from pypdf import PdfReader

from services.ai_service import analyze_medical_report


# =========================================================
# FLASK APPLICATION
# =========================================================

app = Flask(__name__)

app.secret_key = "mediexplain_ai_secret_key"

DATABASE = "mediexplain.db"


# =========================================================
# UPLOAD CONFIGURATION
# =========================================================

UPLOAD_FOLDER = "uploads"

ALLOWED_EXTENSIONS = {
    "pdf",
    "jpg",
    "jpeg",
    "png"
}

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

# Maximum file size = 10 MB
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024

os.makedirs(
    UPLOAD_FOLDER,
    exist_ok=True
)


# =========================================================
# DATABASE CONNECTION
# =========================================================

def get_db():

    conn = sqlite3.connect(DATABASE)

    conn.row_factory = sqlite3.Row

    return conn


# =========================================================
# DATABASE INITIALIZATION
# =========================================================

def init_db():

    conn = get_db()

    # -----------------------------------------------------
    # USERS TABLE
    # -----------------------------------------------------

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            name TEXT NOT NULL,

            email TEXT UNIQUE NOT NULL,

            password TEXT NOT NULL,

            created_at TIMESTAMP
            DEFAULT CURRENT_TIMESTAMP

        )
    """)


    # -----------------------------------------------------
    # REPORTS TABLE
    # -----------------------------------------------------

    conn.execute("""
        CREATE TABLE IF NOT EXISTS reports (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            user_id INTEGER NOT NULL,

            original_filename TEXT NOT NULL,

            stored_filename TEXT NOT NULL,

            file_type TEXT NOT NULL,

            extracted_text TEXT,

            status TEXT DEFAULT 'Uploaded',

            uploaded_at TIMESTAMP
            DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY(user_id)
            REFERENCES users(id)

        )
    """)


    conn.commit()

    conn.close()


# =========================================================
# LOGIN REQUIRED
# =========================================================

def login_required(route_function):

    @wraps(route_function)
    def wrapper(*args, **kwargs):

        if "user_id" not in session:

            flash(
                "Please login to continue.",
                "error"
            )

            return redirect(
                url_for("login")
            )

        return route_function(
            *args,
            **kwargs
        )

    return wrapper


# =========================================================
# CHECK ALLOWED FILE
# =========================================================

def allowed_file(filename):

    return (
        "." in filename
        and
        filename.rsplit(
            ".",
            1
        )[1].lower()
        in ALLOWED_EXTENSIONS
    )


# =========================================================
# HOME
# =========================================================

@app.route("/")
def home():

    return render_template(
        "index.html"
    )


# =========================================================
# REGISTER
# =========================================================

@app.route(
    "/register",
    methods=["GET", "POST"]
)
def register():

    if request.method == "POST":

        name = request.form.get(
            "name",
            ""
        ).strip()

        email = request.form.get(
            "email",
            ""
        ).strip().lower()

        password = request.form.get(
            "password",
            ""
        )

        confirm_password = request.form.get(
            "confirm_password",
            ""
        )


        # Validation

        if not name or not email or not password:

            flash(
                "Please fill in all required fields.",
                "error"
            )

            return redirect(
                url_for("register")
            )


        if password != confirm_password:

            flash(
                "Passwords do not match.",
                "error"
            )

            return redirect(
                url_for("register")
            )


        if len(password) < 6:

            flash(
                "Password must contain at least 6 characters.",
                "error"
            )

            return redirect(
                url_for("register")
            )


        # Database

        conn = get_db()

        existing_user = conn.execute(
            """
            SELECT id
            FROM users
            WHERE email = ?
            """,
            (email,)
        ).fetchone()


        if existing_user:

            conn.close()

            flash(
                "An account with this email already exists.",
                "error"
            )

            return redirect(
                url_for("register")
            )


        hashed_password = generate_password_hash(
            password
        )


        conn.execute(
            """
            INSERT INTO users
            (
                name,
                email,
                password
            )
            VALUES (?, ?, ?)
            """,
            (
                name,
                email,
                hashed_password
            )
        )


        conn.commit()

        conn.close()


        flash(
            "Account created successfully. Please sign in.",
            "success"
        )


        return redirect(
            url_for("login")
        )


    return render_template(
        "register.html"
    )


# =========================================================
# LOGIN
# =========================================================

@app.route(
    "/login",
    methods=["GET", "POST"]
)
def login():

    if request.method == "POST":

        email = request.form.get(
            "email",
            ""
        ).strip().lower()

        password = request.form.get(
            "password",
            ""
        )


        if not email or not password:

            flash(
                "Please enter your email and password.",
                "error"
            )

            return redirect(
                url_for("login")
            )


        conn = get_db()

        user = conn.execute(
            """
            SELECT *
            FROM users
            WHERE email = ?
            """,
            (email,)
        ).fetchone()


        conn.close()


        if user and check_password_hash(
            user["password"],
            password
        ):

            session["user_id"] = user["id"]

            session["user_name"] = user["name"]

            session["user_email"] = user["email"]


            return redirect(
                url_for("dashboard")
            )


        flash(
            "Invalid email or password.",
            "error"
        )

        return redirect(
            url_for("login")
        )


    return render_template(
        "login.html"
    )


# =========================================================
# DASHBOARD
# =========================================================

@app.route("/dashboard")
@login_required
def dashboard():

    user_id = session.get(
        "user_id"
    )


    conn = get_db()


    reports = conn.execute(
        """
        SELECT *
        FROM reports
        WHERE user_id = ?
        ORDER BY uploaded_at DESC
        """,
        (user_id,)
    ).fetchall()


    total_reports = conn.execute(
        """
        SELECT COUNT(*) AS count
        FROM reports
        WHERE user_id = ?
        """,
        (user_id,)
    ).fetchone()["count"]


    conn.close()


    return render_template(
        "dashboard.html",

        user_name=session.get(
            "user_name"
        ),

        user_email=session.get(
            "user_email"
        ),

        reports=reports,

        total_reports=total_reports
    )


# =========================================================
# UPLOAD PAGE
# =========================================================

@app.route("/upload")
@login_required
def upload():

    return render_template(
        "upload.html"
    )


# =========================================================
# UPLOAD REPORT
# =========================================================

@app.route(
    "/upload-report",
    methods=["POST"]
)
@login_required
def upload_report():

    # -----------------------------------------------------
    # CHECK FILE
    # -----------------------------------------------------

    if "report" not in request.files:

        flash(
            "Please select a medical report.",
            "error"
        )

        return redirect(
            url_for("upload")
        )


    file = request.files["report"]


    # -----------------------------------------------------
    # EMPTY FILE
    # -----------------------------------------------------

    if file.filename == "":

        flash(
            "Please select a file.",
            "error"
        )

        return redirect(
            url_for("upload")
        )


    # -----------------------------------------------------
    # FILE TYPE
    # -----------------------------------------------------

    if not allowed_file(
        file.filename
    ):

        flash(
            "Only PDF, JPG, JPEG and PNG files are allowed.",
            "error"
        )

        return redirect(
            url_for("upload")
        )


    # -----------------------------------------------------
    # SECURE FILE NAME
    # -----------------------------------------------------

    original_filename = secure_filename(
        file.filename
    )


    extension = original_filename.rsplit(
        ".",
        1
    )[1].lower()


    # -----------------------------------------------------
    # UNIQUE FILE NAME
    # -----------------------------------------------------

    unique_filename = (
        str(uuid.uuid4())
        + "."
        + extension
    )


    file_path = os.path.join(
        app.config["UPLOAD_FOLDER"],
        unique_filename
    )


    # -----------------------------------------------------
    # SAVE FILE
    # -----------------------------------------------------

    file.save(
        file_path
    )


    # -----------------------------------------------------
    # EXTRACT PDF TEXT
    # -----------------------------------------------------

    extracted_text = ""


    if extension == "pdf":

        try:

            reader = PdfReader(
                file_path
            )

            text_parts = []


            for page in reader.pages:

                page_text = page.extract_text()


                if page_text:

                    text_parts.append(
                        page_text
                    )


            extracted_text = "\n".join(
                text_parts
            )


        except Exception as error:

            print(
                "PDF extraction error:",
                error
            )

            extracted_text = ""


    # -----------------------------------------------------
    # SAVE REPORT IN DATABASE
    # -----------------------------------------------------

    conn = get_db()


    cursor = conn.execute(
        """
        INSERT INTO reports
        (
            user_id,
            original_filename,
            stored_filename,
            file_type,
            extracted_text,
            status
        )
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            session["user_id"],

            original_filename,

            unique_filename,

            extension.upper(),

            extracted_text,

            "Uploaded"
        )
    )


    report_id = cursor.lastrowid


    conn.commit()

    conn.close()


    # -----------------------------------------------------
    # CHECK WHETHER TEXT WAS EXTRACTED
    # -----------------------------------------------------

    if not extracted_text.strip():

        flash(
            "The report was uploaded, but no readable text was found. "
            "Scanned reports may require OCR.",
            "error"
        )

        return redirect(
            url_for(
                "view_report",
                report_id=report_id
            )
        )


    # -----------------------------------------------------
    # AI ANALYSIS
    # -----------------------------------------------------

    print(
        "Starting AI analysis..."
    )


    ai_result = analyze_medical_report(
        extracted_text
    )


    # -----------------------------------------------------
    # SAVE AI RESULT IN SESSION
    # -----------------------------------------------------

    session["latest_ai_result"] = ai_result


    # -----------------------------------------------------
    # UPDATE REPORT STATUS
    # -----------------------------------------------------

    conn = get_db()


    conn.execute(
        """
        UPDATE reports
        SET status = ?
        WHERE id = ?
        AND user_id = ?
        """,
        (
            "Analyzed",

            report_id,

            session["user_id"]
        )
    )


    conn.commit()

    conn.close()


    # -----------------------------------------------------
    # OPEN RESULT PAGE
    # -----------------------------------------------------

    return redirect(
        url_for(
            "report_result",
            report_id=report_id
        )
    )


# =========================================================
# AI REPORT RESULT
# =========================================================

@app.route(
    "/report-result/<int:report_id>"
)
@login_required
def report_result(report_id):

    user_id = session.get(
        "user_id"
    )


    # -----------------------------------------------------
    # GET REPORT
    # -----------------------------------------------------

    conn = get_db()


    report = conn.execute(
        """
        SELECT *
        FROM reports
        WHERE id = ?
        AND user_id = ?
        """,
        (
            report_id,

            user_id
        )
    ).fetchone()


    conn.close()


    # -----------------------------------------------------
    # REPORT NOT FOUND
    # -----------------------------------------------------

    if not report:

        flash(
            "Report not found.",
            "error"
        )

        return redirect(
            url_for("dashboard")
        )


    # -----------------------------------------------------
    # GET AI RESULT
    # -----------------------------------------------------

    ai_result = session.get(
        "latest_ai_result"
    )


    # -----------------------------------------------------
    # IF NO AI RESULT
    # -----------------------------------------------------

    if not ai_result:

        ai_result = {
            "summary": "AI analysis is not available.",
            "health_status": "Unable to determine",
            "status_level": "unknown",
            "findings": [],
            "terms": [],
            "guidance": [
                "Please try analyzing the report again."
            ]
        }


    # -----------------------------------------------------
    # SHOW RESULT
    # -----------------------------------------------------

    return render_template(
        "report_result.html",

        report=report,

        result=ai_result
    )


# =========================================================
# MY REPORTS
# =========================================================

@app.route("/reports")
@login_required
def reports():

    user_id = session.get(
        "user_id"
    )


    conn = get_db()


    user_reports = conn.execute(
        """
        SELECT *
        FROM reports
        WHERE user_id = ?
        ORDER BY uploaded_at DESC
        """,
        (user_id,)
    ).fetchall()


    conn.close()


    return render_template(
        "reports.html",

        reports=user_reports
    )


# =========================================================
# VIEW REPORT
# =========================================================
@app.route("/report/<int:report_id>")
@login_required
def view_report(report_id):

    return redirect(
        url_for(
            "report_result",
            report_id=report_id
        )
    )

# =========================================================
# LOGOUT
# =========================================================

@app.route("/logout")
def logout():

    session.clear()


    flash(
        "You have been logged out.",
        "success"
    )


    return redirect(
        url_for("home")
    )


# =========================================================
# FILE TOO LARGE
# =========================================================

@app.errorhandler(413)
def file_too_large(error):

    flash(
        "File is too large. Maximum allowed size is 10 MB.",
        "error"
    )


    return redirect(
        url_for("upload")
    )


# =========================================================
# START APPLICATION
# =========================================================

if __name__ == "__main__":

    init_db()

    app.run(
        debug=True
    )