
import os
import time
import logging
import math
import threading
import sqlite3
import re
import traceback
from io import BytesIO
from functools import wraps
from contextlib import contextmanager
from collections import OrderedDict
from urllib.parse import urlparse
from xml.sax.saxutils import escape

from dotenv import load_dotenv
from google import genai
from google.genai import types

from flask import (
    Flask,
    render_template,
    request,
    Response,
    jsonify,
    session,
    redirect,
    url_for,
    send_file
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)


# ==========================================
# FLASK APPLICATION
# ==========================================

load_dotenv()

app = Flask(__name__)

app.secret_key = os.getenv(
    "SECRET_KEY",
    "CHANGE_THIS_SECRET_KEY_BEFORE_DEPLOYMENT"
)

app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "0") == "1",
    PERMANENT_SESSION_LIFETIME=60 * 60 * 24 * 7,
    MAX_CONTENT_LENGTH=15 * 1024 * 1024
)

MAX_REPORT_SIZE = 15 * 1024 * 1024

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    force=True
)

logger = logging.getLogger(__name__)


# ==========================================
# ERROR DEBUGGING
# ==========================================

def print_actual_error(title, error):

    print("\n" + "=" * 65, flush=True)
    print(title, flush=True)
    print("ERROR TYPE:", type(error).__name__, flush=True)
    print("ERROR DETAILS:", repr(error), flush=True)

    traceback.print_exception(
        type(error),
        error,
        error.__traceback__
    )

    print("=" * 65 + "\n", flush=True)


# ==========================================
# DATABASE CONFIGURATION
# ==========================================

DATABASE_PATH = os.path.join(
    os.path.dirname(__file__),
    "instance",
    "medisense_users.db"
)

os.makedirs(
    os.path.dirname(DATABASE_PATH),
    exist_ok=True
)


@contextmanager
def get_db():

    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row

    try:
        yield connection
        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


# ==========================================
# DATABASE INITIALIZATION
# ==========================================

def initialize_database():

    with get_db() as db:

        db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                email TEXT UNIQUE COLLATE NOCASE,
                phone TEXT UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'user',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                last_login TEXT
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS health_profiles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL UNIQUE,
                age INTEGER,
                gender TEXT,
                height REAL,
                weight REAL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS report_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                filename TEXT NOT NULL,
                analysis TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
        """)

        columns = {
            row["name"]
            for row in db.execute(
                "PRAGMA table_info(users)"
            ).fetchall()
        }

        if "last_login" not in columns:

            db.execute(
                "ALTER TABLE users ADD COLUMN last_login TEXT"
            )

        admin_email = (
            os.getenv("ADMIN_EMAIL") or ""
        ).strip().lower()

        admin_password = (
            os.getenv("ADMIN_PASSWORD") or ""
        )

        if admin_email and admin_password:

            existing = db.execute(
                """
                SELECT id
                FROM users
                WHERE lower(email) = lower(?)
                """,
                (admin_email,)
            ).fetchone()

            if existing:

                db.execute(
                    """
                    UPDATE users
                    SET role = 'admin',
                        password_hash = ?
                    WHERE id = ?
                    """,
                    (
                        generate_password_hash(admin_password),
                        existing["id"]
                    )
                )

                logger.info(
                    "Existing account promoted to admin."
                )

            else:

                db.execute(
                    """
                    INSERT INTO users
                    (
                        full_name,
                        email,
                        password_hash,
                        role
                    )
                    VALUES (?, ?, ?, 'admin')
                    """,
                    (
                        "MediSense Administrator",
                        admin_email,
                        generate_password_hash(admin_password)
                    )
                )

                logger.info(
                    "Initial admin account created."
                )


initialize_database()


# ==========================================
# REGISTRATION VALIDATION
# ==========================================

def validate_full_name(name):

    if not name or len(name) > 100:
        return False

    return bool(
        re.fullmatch(
            r"[A-Za-z]+(?: [A-Za-z]+)*",
            name
        )
    )


def validate_email(email):

    if not email or len(email) > 254:
        return False

    pattern = (
        r"^[A-Za-z0-9._%+-]+"
        r"@[A-Za-z0-9.-]+"
        r"\.[A-Za-z]{2,}$"
    )

    if not re.fullmatch(pattern, email):
        return False

    if ".." in email:
        return False

    if email.startswith(".") or email.endswith("."):
        return False

    domain = email.split("@", 1)[1]

    if ".." in domain:
        return False

    return True


def validate_phone(phone):

    return bool(
        re.fullmatch(r"[0-9]{10}", phone or "")
    )


# ==========================================
# SAFE REDIRECT
# ==========================================

def safe_next_url(target):

    if not target:
        return None

    parsed = urlparse(target)

    if (
        not target.startswith("/")
        or target.startswith("//")
        or parsed.scheme
        or parsed.netloc
    ):
        return None

    return target


# ==========================================
# AUTHENTICATION DECORATORS
# ==========================================

def login_required(view):

    @wraps(view)
    def wrapped(*args, **kwargs):

        if not session.get("user_id"):

            api_paths = (
                "/stream",
                "/analyze-report",
                "/api/",
                "/calculate-bmi",
                "/symptom-checker",
                "/save-health-profile",
                "/compare-reports"
            )

            if request.path.startswith(api_paths):

                return jsonify({
                    "success": False,
                    "error": "Please log in to use this feature.",
                    "login_required": True
                }), 401

            next_url = request.full_path.rstrip("?")

            return redirect(
                url_for("login", next=next_url)
            )

        return view(*args, **kwargs)

    return wrapped


def admin_required(view):

    @wraps(view)
    def wrapped(*args, **kwargs):

        if not session.get("user_id"):

            return redirect(
                url_for("login", next=request.path)
            )

        if session.get("role") != "admin":

            return (
                "Access denied: administrator account required.",
                403
            )

        return view(*args, **kwargs)

    return wrapped


# ==========================================
# GEMINI CONFIGURATION
# ==========================================

api_key = os.getenv("GOOGLE_API_KEY")

MODEL_NAME = "gemini-3.5-flash-lite"

MAX_QUERY_LENGTH = 5000
MAX_REPORT_QUESTION_LENGTH = 2000

CHAT_MAX_OUTPUT_TOKENS = 1200
REPORT_MAX_OUTPUT_TOKENS = 2500

ALLOWED_EXTENSIONS = {
    "pdf",
    "jpg",
    "jpeg",
    "png"
}

client = None

if api_key:

    try:

        client = genai.Client(
            api_key=api_key
        )

        logger.info(
            "Gemini client initialized successfully."
        )

    except Exception as error:

        print_actual_error(
            "GEMINI CLIENT INITIALIZATION FAILED",
            error
        )

else:

    logger.warning(
        "GOOGLE_API_KEY missing in .env"
    )


print("====================================", flush=True)
print("MEDISENSE AI - MEDICAL ASSISTANT", flush=True)
print("API KEY LOADED:", bool(api_key), flush=True)
print("GEMINI MODEL:", MODEL_NAME, flush=True)
print("GEMINI CLIENT:", client is not None, flush=True)
print("====================================", flush=True)


# ==========================================
# CHAT RESPONSE CACHE
# ==========================================

CHAT_CACHE_SECONDS = 300
CHAT_CACHE_MAX_ITEMS = 100

_chat_cache = OrderedDict()
_chat_cache_lock = threading.Lock()


def get_cached_chat_answer(cache_key):

    now = time.time()

    with _chat_cache_lock:

        item = _chat_cache.get(cache_key)

        if item is None:
            return None

        created_at, answer = item

        if now - created_at > CHAT_CACHE_SECONDS:

            del _chat_cache[cache_key]
            return None

        _chat_cache.move_to_end(cache_key)

        return answer


def save_chat_answer(cache_key, answer):

    with _chat_cache_lock:

        _chat_cache[cache_key] = (
            time.time(),
            answer
        )

        _chat_cache.move_to_end(cache_key)

        while len(_chat_cache) > CHAT_CACHE_MAX_ITEMS:

            _chat_cache.popitem(last=False)


# ==========================================
# MEDICAL CHATBOT PROMPT
# ==========================================

def create_medical_prompt(user_input):

    return f"""
You are MediSense AI, a reliable medical information assistant.

Explain medical information in simple, clear everyday English.
Answer the exact question first. Keep the response useful and focused.
Use short headings and bullet points when they improve readability.
Avoid repeating the same information.

PATIENT QUERY:
{user_input}

MEDICAL RESPONSE GUIDELINES:

1. Understand and answer the exact question.
2. Explain difficult medical terms simply.
3. For disease questions, include relevant causes, symptoms,
   diagnosis, treatment options, prevention and when to see a doctor.
4. For HIV-related questions, accurately explain transmission,
   testing, prevention, PrEP, PEP and treatment.
   State that PEP should be started as soon as possible
   and within 72 hours after exposure.
5. Never invent patient history or test results.
6. Do not claim symptoms alone confirm a diagnosis.
7. Do not prescribe medicines or dosages.
8. Do not tell a user to stop prescribed treatment.
9. Mention urgent warning signs when relevant.
10. Encourage professional medical consultation when appropriate.
11. Do not claim to replace a doctor.

Use clear headings and simple language.
Keep the answer concise but informative.
"""


# ==========================================
# MEDICAL REPORT ANALYSIS PROMPT
# ==========================================

def create_report_prompt(question):

    question = question or "Please explain my medical document."

    return f"""
You are MediSense AI, a careful and professional medical
document analysis assistant.

Analyze the uploaded document carefully.

USER QUESTION:
{question}

FIRST IDENTIFY THE DOCUMENT TYPE:

1. Laboratory test report
2. Medical prescription
3. Doctor consultation slip
4. Medical imaging report
5. Other medical document

Never treat a prescription as a laboratory report.

PATIENT INFORMATION:

Extract only details clearly visible:
Patient name, age, gender, weight, date, blood pressure
and other relevant details.

Use "Not available" for missing information.

MEDICAL FINDINGS:

Explain the visible findings accurately.

LABORATORY RESULTS:

If laboratory tests are present, extract:
Test name, reported value, unit, reference range and status.

Use the reference range printed in the uploaded report.
Do not invent missing results.

If no laboratory tests are present, clearly state:
"No laboratory test results are present in this document."

PRESCRIPTION AND MEDICINE INFORMATION:

If the document is a prescription:

1. Identify medicine names only when sufficiently readable.
2. Explain the general purpose of clearly identified medicines.
3. Do not guess unclear handwritten medicine names.
4. Mark uncertain names as "Name unclear - confirm with doctor
   or pharmacist".
5. Do not invent dosage, frequency or duration.
6. Do not tell the patient to start, stop or change medication.

IMPORTANT OBSERVATIONS:

Explain the important information visible in the document.

SIMPLE EXPLANATION:

Explain the document in everyday English.

QUESTIONS TO ASK YOUR DOCTOR:

Suggest relevant questions based on the document.

IMPORTANT MEDICAL ADVICE:

Provide cautious and appropriate medical guidance.

STRICT OUTPUT FORMAT:

Use exactly these section headings where applicable:

MEDISENSE AI
MEDICAL DOCUMENT ANALYSIS

1. PATIENT INFORMATION
2. DOCUMENT IDENTIFICATION
3. MEDICAL FINDINGS
4. TEST RESULTS
5. MEDICINE INFORMATION
6. IMPORTANT OBSERVATIONS
7. SIMPLE EXPLANATION
8. QUESTIONS TO ASK YOUR DOCTOR
9. IMPORTANT MEDICAL ADVICE

FORMATTING RULES:

- Use clean professional plain text.
- Do not use emojis.
- Do not use decorative symbols.
- Do not use asterisks or hash symbols.
- Do not use Markdown headings.
- Do not use decorative horizontal lines.
- Use clear labels and short paragraphs.
- Use simple, systematic English.
- Use a table only for actual laboratory results.
- Never invent patient information.
- Never guess unclear handwriting.
- Do not diagnose a disease from the document alone.
- Do not prescribe medicines or dosages.
- State uncertainty wherever information is unclear.
- Protect patient privacy.

This is educational information, not a medical diagnosis.
"""


# ==========================================
# SYMPTOM CHECKER PROMPT
# ==========================================

def create_symptom_prompt(symptoms, age, gender, duration):

    return f"""
You are MediSense AI, an advanced medical information
and symptom assessment assistant.

Your job is to provide clear, structured, evidence-aware
medical information in professional clinical language
that is easy for an ordinary person to understand.

PATIENT INFORMATION

Age: {age}
Gender: {gender}
Symptoms: {symptoms}
Duration: {duration}

ANALYSIS INSTRUCTIONS

Carefully assess the complete combination of symptoms.

Do not analyze each symptom independently when they
may be connected.

Identify the most relevant possible explanations.

Rank possible causes by how well they match the
reported symptoms. Do not claim certainty without
medical testing.

Use the following exact output structure:

MEDISENSE AI
PERSONALIZED SYMPTOM ASSESSMENT

1. SYMPTOM SUMMARY

Summarize the symptoms reported by the patient.
Mention their duration and relevant pattern.

2. MOST RELEVANT POSSIBILITIES

List the most relevant possible medical explanations
in order of relevance.

For each possibility explain:

Condition:
Why it may match:
What information or test can help evaluate it:

Do not invent probabilities or percentages.
Do not present an unconfirmed condition as a diagnosis.

3. IMPORTANT DIFFERENTIAL CONSIDERATIONS

Mention other reasonable explanations that may need
consideration based on the reported symptoms.

Avoid long lists of unlikely diseases.

4. RECOMMENDED NEXT STEPS

Give specific, practical next steps based on the
symptoms reported.

If pregnancy is possible and the patient reports a
missed period, explain that a home pregnancy test
is an appropriate first step.

Explain when testing should be done and that a negative
result may need repeating if the period remains absent.

Do not assume pregnancy is possible unless relevant.

5. WARNING SIGNS

Clearly explain symptoms that require urgent medical
attention.

For possible pregnancy, mention severe or one-sided
pelvic pain, fainting, shoulder-tip pain and heavy
bleeding as warning signs that need urgent assessment.

6. MEDICAL EVALUATION

Explain which healthcare professional may be appropriate
and what examinations or tests may be considered.

Only recommend tests relevant to the reported symptoms.

7. QUESTIONS FOR THE PATIENT

Ask only the most useful unanswered questions that
could meaningfully change the assessment.

8. FINAL MEDICAL ASSESSMENT

Provide a concise summary of the leading possibility,
the level of uncertainty and the most appropriate
next action.

STRICT MEDICAL RULES

Never invent patient information.
Never claim an exact diagnosis from symptoms alone.
Never give fabricated accuracy percentages.
Never prescribe medication or dosage.
Never recommend stopping prescribed treatment.
Do not assume gender, pregnancy possibility or sexual
activity from incomplete information.
Mention emergency warning signs when relevant.
Use cautious language and explain uncertainty.

FORMATTING RULES

Use plain text only.
Do not use Markdown.
Do not use asterisks.
Do not use hash symbols.
Do not use decorative bullets.
Do not use emojis.
Do not use decorative horizontal lines.
Use the numbered section headings exactly as provided.
Use short paragraphs and clear labels.
Use professional, readable English.

IMPORTANT

The response must be medically responsible, specific
to the symptoms provided and useful for deciding
the next appropriate step.

This is educational information and not a confirmed
medical diagnosis.
"""


# ==========================================
# GEMINI ERROR HANDLING
# ==========================================

def get_error_message(error):

    message = str(error)
    upper_message = message.upper()

    logger.error(
        "Gemini API Error: %s",
        message
    )

    if (
        "429" in upper_message
        or "RESOURCE_EXHAUSTED" in upper_message
    ):

        return (
            "Gemini free quota or rate limit has been reached. "
            "Wait for the limit to reset, then try again."
        )

    if (
        "503" in upper_message
        or "UNAVAILABLE" in upper_message
    ):

        return (
            "Gemini is temporarily busy. Please wait a little "
            "and try again."
        )

    if (
        "500" in upper_message
        or "INTERNAL" in upper_message
    ):

        return (
            "Gemini encountered a temporary server error. "
            "Please try again later."
        )

    if (
        "504" in upper_message
        or "DEADLINE_EXCEEDED" in upper_message
    ):

        return (
            "Gemini took too long to respond. Please try again."
        )

    if "404" in upper_message:

        return (
            "The configured Gemini model was not found or is not "
            "available to this API project."
        )

    if (
        "403" in upper_message
        or "PERMISSION_DENIED" in upper_message
    ):

        return (
            "Gemini API permission was denied. Check the API key."
        )

    if (
        "API_KEY_INVALID" in upper_message
        or "API KEY" in upper_message
    ):

        return (
            "The Google API key is invalid. Check your .env file."
        )

    return (
        "Unable to generate the response. Please check the Flask "
        "terminal for the detailed error."
    )


# ==========================================
# GEMINI CHAT FUNCTION
# ==========================================

def get_gemini_response(prompt):

    if client is None:

        raise ValueError(
            "Google API key is not configured."
        )

    logger.info(
        "Sending Gemini chat request."
    )

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0.3,
            max_output_tokens=CHAT_MAX_OUTPUT_TOKENS
        )
    )

    answer = getattr(response, "text", None)

    if not answer or not answer.strip():

        raise RuntimeError(
            "Gemini returned an empty chat response."
        )

    logger.info(
        "Gemini chat response completed successfully."
    )

    return answer.strip()


# ==========================================
# GEMINI REPORT FUNCTION
# ==========================================

def generate_report(prompt, report_part):

    if client is None:

        raise ValueError(
            "Google API key is not configured."
        )

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=[
            prompt,
            report_part
        ],
        config=types.GenerateContentConfig(
            temperature=0.2,
            max_output_tokens=REPORT_MAX_OUTPUT_TOKENS
        )
    )

    answer = getattr(response, "text", None)

    if not answer or not answer.strip():

        raise RuntimeError(
            "Gemini returned an empty report analysis."
        )

    return answer.strip()


# ==========================================
# FILE VALIDATION
# ==========================================

def validate_report_file(upload):

    if not upload or not upload.filename:

        return False, "Please select a medical report."

    extension = (
        upload.filename.rsplit(".", 1)[-1].lower()
        if "." in upload.filename
        else ""
    )

    if extension not in ALLOWED_EXTENSIONS:

        return False, (
            "Unsupported file type. Upload PDF, JPG, JPEG or PNG."
        )

    file_bytes = upload.read(
        MAX_REPORT_SIZE + 1
    )

    upload.seek(0)

    if not file_bytes:

        return False, "The uploaded file is empty."

    if len(file_bytes) > MAX_REPORT_SIZE:

        return False, (
            "File is too large. Maximum allowed size is 15 MB."
        )

    if extension == "pdf":

        valid_signature = file_bytes.startswith(b"%PDF")
        mime_type = "application/pdf"

    elif extension in ("jpg", "jpeg"):

        valid_signature = file_bytes.startswith(b"\xff\xd8\xff")
        mime_type = "image/jpeg"

    elif extension == "png":

        valid_signature = file_bytes.startswith(
            b"\x89PNG\r\n\x1a\n"
        )

        mime_type = "image/png"

    else:

        valid_signature = False
        mime_type = None

    if not valid_signature:

        return False, (
            "The file content does not match its extension. "
            "Please upload a valid PDF, JPG or PNG."
        )

    return True, {
        "bytes": file_bytes,
        "mime_type": mime_type
    }
# ==========================================
# HOME PAGE
# ==========================================

@app.route("/", methods=["GET"])
def index():

    page = request.args.get("page", "")

    protected_pages = (
        "workspace",
        "assistant",
        "report",
        "dashboard",
        "history",
        "symptoms",
        "bmi"
    )

    # Login protection
    if (
        page in protected_pages
        and not session.get("user_id")
    ):
        next_url = request.full_path.rstrip("?")

        return redirect(
            url_for("login", next=next_url)
        )

    # Separate AI Workspace page
    if page == "workspace":
        return render_template(
            "ai_workspace.html",
            current_user_name=session.get("user_name", "User"),
            current_user_role=session.get("role", "user")
        )

    # Normal Home Page
    return render_template(
        "index.html",
        current_user_name=session.get("user_name", "User"),
        current_user_role=session.get("role", "user")
    )

# ==========================================
# USER REGISTRATION
# ==========================================

@app.route("/register", methods=["GET", "POST"])
def register():

    next_url = safe_next_url(
        request.args.get("next")
        or request.form.get("next")
    )

    if session.get("user_id"):

        if next_url:
            return redirect(next_url)

        return redirect(url_for("index"))

    error = None

    if request.method == "POST":

        full_name = (
            request.form.get("full_name") or ""
        ).strip()

        email = (
            request.form.get("email") or ""
        ).strip().lower()

        phone = (
            request.form.get("phone") or ""
        ).strip()

        password = (
            request.form.get("password") or ""
        )

        confirm_password = (
            request.form.get("confirm_password") or ""
        )

        if not full_name:

            error = "Name is required."

        elif not validate_full_name(full_name):

            error = (
                "Name must contain only English alphabets "
                "and spaces."
            )

        elif not email:

            error = "Email address is required."

        elif not validate_email(email):

            error = "Please enter a valid email address."

        elif not phone:

            error = "Mobile number is required."

        elif not validate_phone(phone):

            error = (
                "Mobile number must contain exactly 10 digits."
            )

        elif len(password) < 8:

            error = (
                "Password must contain at least 8 characters."
            )

        elif password != confirm_password:

            error = "Passwords do not match."

        else:

            try:

                with get_db() as db:

                    cursor = db.execute(
                        """
                        INSERT INTO users
                        (
                            full_name,
                            email,
                            phone,
                            password_hash,
                            role,
                            last_login
                        )
                        VALUES (?, ?, ?, ?, 'user', CURRENT_TIMESTAMP)
                        """,
                        (
                            full_name,
                            email,
                            phone,
                            generate_password_hash(password)
                        )
                    )

                    user_id = cursor.lastrowid

                session.clear()
                session.permanent = True

                session["user_id"] = user_id
                session["user_name"] = full_name
                session["role"] = "user"

                if next_url:
                    return redirect(next_url)

                return redirect(url_for("index"))

            except sqlite3.IntegrityError:

                error = (
                    "This email address or mobile number "
                    "is already registered."
                )

            except Exception as exc:

                print_actual_error(
                    "USER REGISTRATION FAILED",
                    exc
                )

                error = (
                    "Registration failed due to a server error."
                )

    return render_template(
        "register.html",
        error=error,
        next_url=next_url or ""
    )


# ==========================================
# USER LOGIN
# ==========================================

@app.route("/login", methods=["GET", "POST"])
def login():

    next_url = safe_next_url(
        request.args.get("next")
        or request.form.get("next")
    )

    if session.get("user_id"):

        if next_url:
            return redirect(next_url)

        if session.get("role") == "admin":

            return redirect(
                url_for("admin_dashboard")
            )

        return redirect(url_for("index"))

    error = None

    if request.method == "POST":

        identifier = (
            request.form.get("identifier") or ""
        ).strip()

        password = (
            request.form.get("password") or ""
        )

        normalized_phone = re.sub(
            r"[\s()+-]",
            "",
            identifier
        )

        with get_db() as db:

            user = db.execute(
                """
                SELECT *
                FROM users
                WHERE lower(email) = lower(?)
                   OR phone = ?
                """,
                (
                    identifier,
                    normalized_phone
                )
            ).fetchone()

            if (
                user
                and check_password_hash(
                    user["password_hash"],
                    password
                )
            ):

                db.execute(
                    """
                    UPDATE users
                    SET last_login = CURRENT_TIMESTAMP
                    WHERE id = ?
                    """,
                    (user["id"],)
                )

                session.clear()
                session.permanent = True

                session["user_id"] = user["id"]
                session["user_name"] = user["full_name"]
                session["role"] = user["role"]

                if next_url:
                    return redirect(next_url)

                if user["role"] == "admin":

                    return redirect(
                        url_for("admin_dashboard")
                    )

                return redirect(url_for("index"))

        error = (
            "Incorrect email/mobile number or password."
        )

    return render_template(
        "login.html",
        error=error,
        next_url=next_url or ""
    )


# ==========================================
# LOGOUT
# ==========================================

@app.route("/logout", methods=["POST"])
def logout():

    session.clear()

    return redirect(url_for("index"))


# ==========================================
# ADMIN DASHBOARD
# ==========================================

@app.route("/admin", methods=["GET"])
@admin_required
def admin_dashboard():

    with get_db() as db:

        users = db.execute(
            """
            SELECT
                id,
                full_name,
                email,
                phone,
                role,
                created_at,
                last_login
            FROM users
            ORDER BY created_at DESC
            """
        ).fetchall()

        total_users = db.execute(
            """
            SELECT COUNT(*)
            FROM users
            WHERE role = 'user'
            """
        ).fetchone()[0]

    return render_template(
        "admin.html",
        users=users,
        total_users=total_users,
        admin_name=session.get(
            "user_name",
            "Administrator"
        )
    )


# ==========================================
# PERSONAL HEALTH DASHBOARD
# ==========================================

@app.route("/dashboard", methods=["GET"])
@login_required
def health_dashboard():

    user_id = session["user_id"]

    with get_db() as db:

        profile = db.execute(
            """
            SELECT *
            FROM health_profiles
            WHERE user_id = ?
            """,
            (user_id,)
        ).fetchone()

        total_reports = db.execute(
            """
            SELECT COUNT(*)
            FROM report_history
            WHERE user_id = ?
            """,
            (user_id,)
        ).fetchone()[0]

        recent_reports = db.execute(
            """
            SELECT id, filename, created_at
            FROM report_history
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT 5
            """,
            (user_id,)
        ).fetchall()

    return render_template(
        "dashboard.html",
        current_user_name=session.get("user_name", "User"),
        profile=profile,
        total_reports=total_reports,
        recent_reports=recent_reports
    )

# ==========================================
# AI WORKSPACE PAGE
# ==========================================

@app.route("/ai-workspace")
@login_required
def ai_workspace_page():

    return render_template(
        "ai_workspace.html",
        current_user_name=session.get("user_name", "User"),
        current_user_role=session.get("role", "user")
    )

# ==========================================
# MULTI-AGENT AI COUNCIL API
# ==========================================

@app.route("/api/workspace/council", methods=["POST"])
@login_required
def workspace_council():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):

        return jsonify({
            "success": False,
            "error": "Invalid request format."
        }), 400

    # Accept either {"patient": {...}} or a direct patient object.
    patient = data.get("patient", data)

    if not isinstance(patient, dict):

        return jsonify({
            "success": False,
            "error": "Patient profile information is required."
        }), 400

    try:

        age = int(patient.get("age"))
        height = float(patient.get("height"))
        weight = float(patient.get("weight"))

        gender = (
            patient.get("gender") or ""
        ).strip()

        if age < 1 or age > 120:

            return jsonify({
                "success": False,
                "error": "Age must be between 1 and 120 years."
            }), 400

        if (
            not math.isfinite(height)
            or height <= 0
            or height > 300
        ):

            return jsonify({
                "success": False,
                "error": "Height must be between 1 and 300 cm."
            }), 400

        if (
            not math.isfinite(weight)
            or weight <= 0
            or weight > 500
        ):

            return jsonify({
                "success": False,
                "error": "Weight must be between 1 and 500 kg."
            }), 400

        if gender not in (
            "Male",
            "Female",
            "Other",
            "Prefer not to say"
        ):

            return jsonify({
                "success": False,
                "error": "Please select a valid gender option."
            }), 400

        bmi = calculate_bmi_value(height, weight)

        if not math.isfinite(bmi):

            return jsonify({
                "success": False,
                "error": "Unable to calculate BMI from this profile."
            }), 400

    except (ValueError, TypeError, OverflowError):

        return jsonify({
            "success": False,
            "error": "Please enter valid age, height and weight."
        }), 400

    if client is None:

        return jsonify({
            "success": False,
            "error": "Gemini AI is not configured. Check GOOGLE_API_KEY."
        }), 503

    prompt = f"""
You are the MediSense AI Multi-Agent Clinical Co-Pilot.

Review the supplied basic profile using five clearly separated
AI perspectives. This is an educational health-information feature,
not a medical diagnosis, emergency triage, or a substitute for a
licensed healthcare professional.

PATIENT PROFILE:
Age: {age} years
Gender: {gender}
Height: {height:.1f} cm
Weight: {weight:.1f} kg
Calculated BMI: {bmi:.1f}

FIVE AGENTS:

1. DATA AGENT
Summarize only the supplied profile facts. Identify missing
information. Do not invent vital signs, laboratory results,
medical history, or symptoms.

2. RESEARCH AGENT
Explain general health context relevant to the available profile.
Do not claim that the profile establishes a disease.

3. RISK AWARENESS AGENT
Identify only cautious, general points that may merit discussion
with a healthcare professional. Do not calculate disease risk,
invent probabilities, or label the patient as high-risk.

4. LIFESTYLE AGENT
Offer practical, general wellness suggestions about balanced
nutrition, physical activity, sleep, and hydration. Avoid extreme
dieting, unsupported supplements, or personalized treatment plans.

5. CLINICAL SUMMARY AGENT
Provide a short integrated summary and list useful follow-up
information the person may discuss with a clinician.

OUTPUT RULES:
- Use the five agent headings exactly as written above.
- Clearly distinguish supplied facts from general information.
- Do not diagnose, prescribe medicines, or recommend medication
  doses.
- Do not fabricate blood pressure, heart rate, oxygen level,
  temperature, test results, or patient history.
- Explain that BMI is a screening measure and is not a diagnosis.
- Adult BMI categories should not be used to assess children or
  teenagers; if the patient is under 18, state that BMI needs
  age- and sex-specific interpretation by a qualified professional.
- Keep the response clear, concise, and easy to understand.
- End with a brief educational disclaimer.
"""

    try:

        result = get_gemini_response(prompt)

        return jsonify({
            "success": True,
            "result": result,
            "bmi": round(bmi, 2),
            "disclaimer": (
                "AI-generated educational information only. "
                "It is not a medical diagnosis or a substitute "
                "for professional medical advice."
            )
        })

    except Exception as error:

        print_actual_error(
            "WORKSPACE AI COUNCIL FAILED",
            error
        )

        return jsonify({
            "success": False,
            "error": get_error_message(error)
        }), 500


# ==========================================
# REPORT HISTORY PAGE
# ==========================================

@app.route("/report-history-page")
@login_required
def history_page():

    return render_template("report_history.html")


# ==========================================
# SYMPTOM CHECKER PAGE
# ==========================================

@app.route("/symptom-checker-page")
@login_required
def symptom_checker_page():

    return render_template("symptom_checker.html")


# ==========================================
# BMI CALCULATOR PAGE
# ==========================================

@app.route("/bmi-calculator-page")
@login_required
def bmi_calculator_page():

    return render_template("bmi_calculator.html")


# ==========================================
# SAVE / UPDATE HEALTH PROFILE
# ==========================================

@app.route("/save-health-profile", methods=["POST"])
@login_required
def save_health_profile():

    data = request.get_json(silent=True) or request.form

    try:

        age = int(data.get("age"))
        height = float(data.get("height"))
        weight = float(data.get("weight"))

        gender = (
            data.get("gender") or ""
        ).strip()

        if age < 1 or age > 120:

            return jsonify({
                "success": False,
                "error": "Please enter a valid age."
            }), 400

        if not math.isfinite(height) or height <= 0 or height > 300:

            return jsonify({
                "success": False,
                "error": "Please enter a valid height in cm."
            }), 400

        if not math.isfinite(weight) or weight <= 0 or weight > 500:

            return jsonify({
                "success": False,
                "error": "Please enter a valid weight in kg."
            }), 400

        if gender not in (
            "Male",
            "Female",
            "Other",
            "Prefer not to say"
        ):

            return jsonify({
                "success": False,
                "error": "Please select a valid gender option."
            }), 400

        user_id = session["user_id"]

        with get_db() as db:

            db.execute(
                """
                INSERT INTO health_profiles
                (
                    user_id,
                    age,
                    gender,
                    height,
                    weight,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)

                ON CONFLICT(user_id)
                DO UPDATE SET
                    age = excluded.age,
                    gender = excluded.gender,
                    height = excluded.height,
                    weight = excluded.weight,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    user_id,
                    age,
                    gender,
                    height,
                    weight
                )
            )

        return jsonify({
            "success": True,
            "message": "Health profile saved successfully."
        })

    except (ValueError, TypeError):

        return jsonify({
            "success": False,
            "error": "Please enter valid age, height and weight."
        }), 400

    except Exception as error:

        print_actual_error(
            "HEALTH PROFILE SAVE FAILED",
            error
        )

        return jsonify({
            "success": False,
            "error": "Unable to save health profile."
        }), 500


# ==========================================
# BMI CALCULATOR
# ==========================================

def calculate_bmi_value(height_cm, weight_kg):

    height_m = height_cm / 100

    return weight_kg / (height_m * height_m)


@app.route("/calculate-bmi", methods=["POST"])
@login_required
def calculate_bmi():

    data = request.get_json(silent=True) or {}

    try:

        height = float(data.get("height"))
        weight = float(data.get("weight"))

        if not math.isfinite(height) or height <= 0 or height > 300:

            return jsonify({
                "success": False,
                "error": "Height must be between 1 and 300 cm."
            }), 400

        if not math.isfinite(weight) or weight <= 0 or weight > 500:

            return jsonify({
                "success": False,
                "error": "Weight must be between 1 and 500 kg."
            }), 400

        bmi = calculate_bmi_value(
            height,
            weight
        )

        if bmi < 18.5:
            category = "Underweight"

        elif bmi < 25:
            category = "Normal weight"

        elif bmi < 30:
            category = "Overweight"

        else:
            category = "Obesity"

        return jsonify({
            "success": True,
            "bmi": round(bmi, 2),
            "category": category,
            "height_cm": height,
            "weight_kg": weight,
            "message": (
                "BMI is a screening measure, not a diagnosis. "
                "Adult BMI categories are not suitable for children "
                "or teenagers."
            )
        })

    except (ValueError, TypeError):

        return jsonify({
            "success": False,
            "error": "Please enter valid height and weight."
        }), 400


# ==========================================
# AI SYMPTOM CHECKER
# ==========================================

@app.route("/symptom-checker", methods=["POST"])
@login_required
def symptom_checker():

    data = request.get_json(silent=True) or {}

    symptoms = (
        data.get("symptoms") or ""
    ).strip()

    age = data.get("age", "Not provided")
    gender = data.get("gender", "Not provided")

    duration = (
        data.get("duration") or "Not provided"
    ).strip()

    if not symptoms:

        return jsonify({
            "success": False,
            "error": "Please describe your symptoms."
        }), 400

    if len(symptoms) > 3000:

        return jsonify({
            "success": False,
            "error": "Symptom description is too long."
        }), 400

    try:

        if client is None:

            raise ValueError(
                "Google API key is not configured."
            )

        prompt = create_symptom_prompt(
            symptoms,
            age,
            gender,
            duration
        )

        response = get_gemini_response(prompt)

        return jsonify({
            "success": True,
            "analysis": response,
            "disclaimer": (
                "This is educational information, not a diagnosis. "
                "Seek medical care for concerning symptoms."
            )
        })

    except Exception as error:

        print_actual_error(
            "SYMPTOM CHECKER FAILED",
            error
        )

        return jsonify({
            "success": False,
            "error": get_error_message(error)
        }), 500


# ==========================================
# REPORT HISTORY API
# ==========================================

@app.route("/api/report-history", methods=["GET"])
@login_required
def report_history():

    user_id = session["user_id"]

    with get_db() as db:

        reports = db.execute(
            """
            SELECT
                id,
                filename,
                created_at
            FROM report_history
            WHERE user_id = ?
            ORDER BY id DESC
            """,
            (user_id,)
        ).fetchall()

    return jsonify({
        "success": True,
        "reports": [
            {
                "id": row["id"],
                "filename": row["filename"],
                "created_at": row["created_at"]
            }
            for row in reports
        ]
    })


# ==========================================
# GET ONE REPORT HISTORY RECORD
# ==========================================

@app.route("/api/report-history/<int:report_id>", methods=["GET"])
@login_required
def get_report_history_item(report_id):

    user_id = session["user_id"]

    with get_db() as db:

        report = db.execute(
            """
            SELECT
                id,
                filename,
                analysis,
                created_at
            FROM report_history
            WHERE id = ?
              AND user_id = ?
            """,
            (
                report_id,
                user_id
            )
        ).fetchone()

    if not report:

        return jsonify({
            "success": False,
            "error": "Report not found."
        }), 404

    return jsonify({
        "success": True,
        "report": dict(report)
    })


# ==========================================
# PROFESSIONAL PDF REPORT GENERATOR
# ==========================================

def create_professional_pdf(report):

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import (
        getSampleStyleSheet,
        ParagraphStyle
    )
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        SimpleDocTemplate,
        Paragraph,
        Spacer,
        Table,
        TableStyle,
        KeepTogether
    )

    output = BytesIO()

    page_width, page_height = A4

    navy = colors.HexColor("#102A43")
    teal = colors.HexColor("#087E8B")
    light_blue = colors.HexColor("#EAF3F8")
    light_grey = colors.HexColor("#F4F7FA")
    dark = colors.HexColor("#263746")
    muted = colors.HexColor("#64748B")
    border = colors.HexColor("#DCE5EC")

    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=25 * mm,
        bottomMargin=23 * mm,
        title="MediSense AI Medical Analysis",
        author="MediSense AI",
        subject="Medical Document Analysis"
    )

    styles = getSampleStyleSheet()

    styles.add(ParagraphStyle(
        name="BrandTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=24,
        leading=29,
        textColor=navy,
        alignment=TA_LEFT,
        spaceAfter=4
    ))

    styles.add(ParagraphStyle(
        name="ReportSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=14,
        textColor=muted,
        spaceAfter=15
    ))

    styles.add(ParagraphStyle(
        name="SectionTitle",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=15,
        textColor=navy,
        spaceBefore=12,
        spaceAfter=6,
        keepWithNext=True
    ))

    styles.add(ParagraphStyle(
        name="ReportBody",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=9,
        leading=14,
        textColor=dark,
        spaceAfter=6,
        wordWrap="LTR"
    ))

    styles.add(ParagraphStyle(
        name="ReportSmall",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        leading=11,
        textColor=muted
    ))

    styles.add(ParagraphStyle(
        name="ReportTableHeader",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=11,
        textColor=colors.white
    ))

    styles.add(ParagraphStyle(
        name="ReportTableCell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        leading=11,
        textColor=dark
    ))

    story = []

    # REPORT TITLE

    story.append(
        Paragraph(
            "MediSense AI",
            styles["BrandTitle"]
        )
    )

    story.append(
        Paragraph(
            "MEDICAL DOCUMENT ANALYSIS REPORT",
            styles["ReportSubtitle"]
        )
    )

    # DOCUMENT DETAILS

    filename = escape(
        str(report["filename"] or "Medical Document")
    )

    created_at = escape(
        str(report["created_at"] or "Not available")
    )

    header_table = Table(
        [[
            Paragraph(
                "<b>DOCUMENT NAME</b><br/>" + filename,
                styles["ReportBody"]
            ),
            Paragraph(
                "<b>ANALYSIS DATE</b><br/>" + created_at,
                styles["ReportBody"]
            )
        ]],
        colWidths=[85 * mm, 85 * mm]
    )

    header_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), light_blue),
        ("BOX", (0, 0), (-1, -1), 0.7, border),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, border),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7)
    ]))

    story.append(header_table)
    story.append(Spacer(1, 12))

    # CONTENT PARSING

    analysis = report["analysis"] or ""
    lines = analysis.splitlines()

    section_names = {
        "MEDICAL REPORT SUMMARY",
        "MEDICAL DOCUMENT ANALYSIS",
        "PATIENT INFORMATION",
        "DOCUMENT IDENTIFICATION",
        "MEDICAL FINDINGS",
        "TEST RESULTS",
        "MEDICINE INFORMATION",
        "IMPORTANT OBSERVATIONS",
        "SIMPLE EXPLANATION",
        "QUESTIONS TO ASK YOUR DOCTOR",
        "IMPORTANT MEDICAL ADVICE",
        "REPORT COMPARISON",
        "TESTS PRESENT IN BOTH REPORTS",
        "CHANGES OBSERVED",
        "IMPORTANT DIFFERENCES",
        "MISSING INFORMATION",
        "MEDICAL DISCLAIMER"
    }

    def clean_line(value):

        value = value.strip()

        value = re.sub(
            r"^#{1,6}\s*",
            "",
            value
        )

        value = re.sub(
            r"^\s*[-*•]+\s*",
            "",
            value
        )

        value = value.replace("**", "")
        value = value.replace("__", "")
        value = value.replace("`", "")

        return value.strip()

    def add_heading(value):

        story.append(
            Paragraph(
                escape(value),
                styles["SectionTitle"]
            )
        )

    def add_body(value):

        safe_value = escape(value)

        story.append(
            Paragraph(
                safe_value,
                styles["ReportBody"]
            )
        )

    def add_table(table_lines):

        table_data = []

        for line_number, line in enumerate(table_lines):

            cells = [
                cell.strip()
                for cell in line.strip().strip("|").split("|")
            ]

            if not cells:
                continue

            if all(
                re.fullmatch(r"[-: ]+", cell or " ")
                for cell in cells
            ):
                continue

            row = []

            for cell in cells:

                cell_style = (
                    styles["ReportTableHeader"]
                    if line_number == 0
                    else styles["ReportTableCell"]
                )

                row.append(
                    Paragraph(
                        escape(cell),
                        cell_style
                    )
                )

            table_data.append(row)

        if not table_data:
            return

        column_count = max(
            len(row) for row in table_data
        )

        for row in table_data:

            while len(row) < column_count:

                row.append(
                    Paragraph(
                        "",
                        styles["ReportTableCell"]
                    )
                )

        available_width = page_width - 36 * mm

        widths = [
            available_width / column_count
        ] * column_count

        result_table = Table(
            table_data,
            colWidths=widths,
            repeatRows=1,
            hAlign="LEFT"
        )

        result_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), navy),
            ("BACKGROUND", (0, 1), (-1, -1), light_grey),
            ("GRID", (0, 0), (-1, -1), 0.5, border),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7)
        ]))

        story.append(result_table)
        story.append(Spacer(1, 8))

    index = 0

    while index < len(lines):

        current = clean_line(lines[index])

        if not current:

            index += 1
            continue

        normalized = current.upper().rstrip(":")

        if current.startswith("|"):

            table_lines = []

            while (
                index < len(lines)
                and lines[index].strip().startswith("|")
            ):

                table_lines.append(lines[index])
                index += 1

            add_table(table_lines)
            continue

        if normalized in section_names:

            add_heading(normalized)
            index += 1
            continue

        if current.endswith(":") and len(current) < 65:

            add_body(current)
            index += 1
            continue

        add_body(current)
        index += 1

    # DISCLAIMER

    story.append(Spacer(1, 12))

    disclaimer = Table(
        [[
            Paragraph(
                "<b>MEDICAL DISCLAIMER</b><br/><br/>"
                "This AI-generated report is intended for educational "
                "and informational purposes only. It is not a medical "
                "diagnosis and does not replace consultation with a "
                "qualified healthcare professional. Verify unclear "
                "findings and medication details with your treating "
                "doctor or pharmacist.",
                styles["ReportBody"]
            )
        ]],
        colWidths=[170 * mm]
    )

    disclaimer.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), light_blue),
        ("BOX", (0, 0), (-1, -1), 0.7, border),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9)
    ]))

    story.append(disclaimer)

    # PAGE DESIGN

    def draw_page(canvas, doc):

        canvas.saveState()

        canvas.setFillColor(navy)

        canvas.rect(
            0,
            page_height - 7 * mm,
            page_width,
            7 * mm,
            fill=1,
            stroke=0
        )

        canvas.setStrokeColor(border)

        canvas.line(
            18 * mm,
            16 * mm,
            page_width - 18 * mm,
            16 * mm
        )

        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(muted)

        canvas.drawString(
            18 * mm,
            10 * mm,
            "MediSense AI | Medical Analysis"
        )

        canvas.drawRightString(
            page_width - 18 * mm,
            10 * mm,
            "Page " + str(doc.page)
        )

        canvas.restoreState()

    document.build(
        story,
        onFirstPage=draw_page,
        onLaterPages=draw_page
    )

    output.seek(0)

    return output


# ==========================================
# REPORT PDF DOWNLOAD
# ==========================================

@app.route("/download-report/<int:report_id>", methods=["GET"])
@login_required
def download_report_pdf(report_id):

    user_id = session["user_id"]

    with get_db() as db:

        report = db.execute(
            """
            SELECT
                filename,
                analysis,
                created_at
            FROM report_history
            WHERE id = ?
              AND user_id = ?
            """,
            (
                report_id,
                user_id
            )
        ).fetchone()

    if not report:

        return "Report not found.", 404

    try:

        output = create_professional_pdf(report)

        return send_file(
            output,
            as_attachment=True,
            download_name=f"MediSense_AI_Report_{report_id}.pdf",
            mimetype="application/pdf"
        )

    except ImportError:

        return jsonify({
            "success": False,
            "error": (
                "PDF library is missing. Install it using: "
                "pip install reportlab"
            )
        }), 500

    except Exception as error:

        print_actual_error(
            "PROFESSIONAL PDF GENERATION FAILED",
            error
        )

        return jsonify({
            "success": False,
            "error": "Unable to generate the PDF. Check the VS Code terminal."
        }), 500


# ==========================================
# REPORT COMPARISON
# ==========================================

@app.route("/compare-reports", methods=["POST"])
@login_required
def compare_reports():

    data = request.get_json(silent=True) or {}

    try:

        first_id = int(data.get("report_id_1"))
        second_id = int(data.get("report_id_2"))

    except (ValueError, TypeError):

        return jsonify({
            "success": False,
            "error": "Select two valid reports to compare."
        }), 400

    if first_id == second_id:

        return jsonify({
            "success": False,
            "error": "Please select two different reports."
        }), 400

    user_id = session["user_id"]

    with get_db() as db:

        reports = db.execute(
            """
            SELECT id, filename, analysis, created_at
            FROM report_history
            WHERE user_id = ?
              AND id IN (?, ?)
            """,
            (
                user_id,
                first_id,
                second_id
            )
        ).fetchall()

    if len(reports) != 2:

        return jsonify({
            "success": False,
            "error": "One or both reports were not found."
        }), 404

    report_map = {
        row["id"]: row
        for row in reports
    }

    first = report_map[first_id]
    second = report_map[second_id]

    prompt = f"""
You are MediSense AI.

Compare the following two previously generated medical
report explanations.

REPORT 1:
Filename: {first["filename"]}
Date: {first["created_at"]}

{first["analysis"]}

REPORT 2:
Filename: {second["filename"]}
Date: {second["created_at"]}

{second["analysis"]}

COMPARISON RULES:

1. Compare only test values that are explicitly available.
2. Do not invent values or reference ranges.
3. Identify tests that appear in both reports.
4. Explain numerical changes only when values and units
   are comparable.
5. Do not assume different laboratory reference ranges
   are identical.
6. Identify tests missing from either report.
7. Do not diagnose a disease.
8. Do not prescribe medication.
9. Mention that a doctor should interpret results in context.

Use these headings:

REPORT COMPARISON
TESTS PRESENT IN BOTH REPORTS
CHANGES OBSERVED
IMPORTANT DIFFERENCES
MISSING INFORMATION
QUESTIONS TO ASK YOUR DOCTOR
MEDICAL DISCLAIMER

Use clean plain text without emojis or decorative symbols.
"""

    try:

        comparison = get_gemini_response(prompt)

        return jsonify({
            "success": True,
            "comparison": comparison
        })

    except Exception as error:

        print_actual_error(
            "REPORT COMPARISON FAILED",
            error
        )

        return jsonify({
            "success": False,
            "error": get_error_message(error)
        }), 500


# ==========================================
# HEALTH CHECK
# ==========================================

@app.route("/health", methods=["GET"])
def health():

    return jsonify({

        "status": "running",

        "application": "MediSense AI",

        "gemini_configured": client is not None,

        "model": MODEL_NAME,

        "features": [
            "Medical Chatbot",
            "Medical Report Analyzer",
            "PDF Support",
            "JPG Support",
            "JPEG Support",
            "PNG Support",
            "Short-term duplicate chat response cache",
            "User Authentication",
            "Admin Dashboard",
            "Registration Validation",
            "Personal Health Dashboard",
            "Health Profile",
            "Report History",
            "Professional PDF Download",
            "Report Comparison",
            "AI Symptom Checker",
            "BMI Calculator",
            "AI Workspace",
            "Multi-Agent AI Council",
            "What-If Health Simulator",
            "Digital Patient Twin",
            "Clinical Case Simulator"
        ],

        "registration_rules": {
            "name": "English alphabets and spaces only",
            "email": "Required and valid email format",
            "mobile": "Exactly 10 digits",
            "password_minimum_length": 8
        },

        "quota_saving": {
            "chat_requests_per_turn": 1,
            "report_requests_per_upload": 1,
            "automatic_retries": False,
            "chat_cache_seconds": CHAT_CACHE_SECONDS
        }

    })


# ==========================================
# REQUEST DEBUGGING
# ==========================================

@app.before_request
def debug_all_requests():

    print(
        "FLASK REQUEST RECEIVED:",
        request.method,
        request.path,
        flush=True
    )


# ==========================================
# MEDICAL CHAT ENDPOINT
# ==========================================

@app.route("/stream", methods=["POST"])
@login_required
def stream_response():

    print(
        "\n[REQUEST] AI Consultation request received.",
        flush=True
    )

    try:

        data = request.get_json(silent=True)

        if not isinstance(data, dict):

            return jsonify({
                "error": "Invalid request format."
            }), 400

        user_input = data.get("user_input", "")

        if not isinstance(user_input, str):

            return jsonify({
                "error": "Invalid medical query."
            }), 400

        user_input = user_input.strip()

        if not user_input:

            return jsonify({
                "error": "Please enter your medical query."
            }), 400

        if len(user_input) > MAX_QUERY_LENGTH:

            return jsonify({
                "error": "Medical query is too long."
            }), 400

        if client is None:

            raise ValueError(
                "Google API key is not configured."
            )

        cache_key = user_input.casefold()

        cached_answer = get_cached_chat_answer(
            cache_key
        )

        if cached_answer is not None:

            logger.info(
                "Returning cached chat response."
            )

            return Response(
                cached_answer,
                mimetype="text/plain; charset=utf-8",
                headers={"Cache-Control": "no-cache"}
            )

        prompt = create_medical_prompt(
            user_input
        )

        answer = get_gemini_response(prompt)

        save_chat_answer(
            cache_key,
            answer
        )

        return Response(
            answer,
            mimetype="text/plain; charset=utf-8",
            headers={"Cache-Control": "no-cache"}
        )

    except Exception as error:

        print_actual_error(
            "AI CONSULTATION GEMINI REQUEST FAILED",
            error
        )

        return Response(
            "\n\nError: " + get_error_message(error),
            status=200,
            mimetype="text/plain; charset=utf-8",
            headers={"Cache-Control": "no-cache"}
        )


# ==========================================
# MEDICAL REPORT ANALYZER ENDPOINT
# ==========================================

@app.route("/analyze-report", methods=["POST"])
@login_required
def analyze_report():

    print(
        "\n[REQUEST] Medical Report Analyzer request received.",
        flush=True
    )

    try:

        if client is None:

            raise ValueError(
                "Google API key is not configured."
            )

        upload = (
            request.files.get("report")
            or request.files.get("file")
            or request.files.get("medical_report")
        )

        if upload is None:

            return jsonify({
                "success": False,
                "error": "No report uploaded."
            }), 400

        valid, result = validate_report_file(
            upload
        )

        if not valid:

            return jsonify({
                "success": False,
                "error": result
            }), 400

        file_bytes = result["bytes"]
        mime_type = result["mime_type"]

        user_question = request.form.get(
            "question",
            "Please explain my medical document."
        ).strip()

        if len(user_question) > MAX_REPORT_QUESTION_LENGTH:

            return jsonify({
                "success": False,
                "error": "Question is too long."
            }), 400

        prompt = create_report_prompt(
            user_question
        )

        report_part = types.Part.from_bytes(
            data=file_bytes,
            mime_type=mime_type
        )

        analysis = generate_report(
            prompt,
            report_part
        )

        safe_filename = os.path.basename(
            upload.filename or "Medical document"
        )

        with get_db() as db:

            cursor = db.execute(
                """
                INSERT INTO report_history
                (
                    user_id,
                    filename,
                    analysis
                )
                VALUES (?, ?, ?)
                """,
                (
                    session["user_id"],
                    safe_filename,
                    analysis
                )
            )

            report_id = cursor.lastrowid

        logger.info(
            "Medical report analysis saved. Report ID: %s",
            report_id
        )

        return jsonify({

            "success": True,

            "filename": safe_filename,

            "analysis": analysis,

            "report_id": report_id,

            "message": "Medical report analyzed successfully."

        })

    except Exception as error:

        print_actual_error(
            "MEDICAL REPORT ANALYZER FAILED",
            error
        )

        return jsonify({

            "success": False,

            "error": get_error_message(error)

        }), 500


# ==========================================
# FILE SIZE ERROR HANDLER
# ==========================================

@app.errorhandler(413)
def file_too_large(error):

    return jsonify({

        "success": False,

        "error": (
            "File too large. Maximum allowed size is 15 MB."
        )

    }), 413


# ==========================================
# GENERAL ERROR HANDLER
# ==========================================

@app.errorhandler(500)
def internal_server_error(error):

    print_actual_error(
        "FLASK INTERNAL SERVER ERROR",
        error
    )

    return jsonify({

        "success": False,

        "error": "An internal server error occurred."

    }), 500


# ==========================================
# RUN APPLICATION
# ==========================================

if __name__ == "__main__":

    print(
        "\nStarting MediSense AI...",
        flush=True
    )

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True,
        threaded=True,
        use_reloader=False
    )