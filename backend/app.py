
import os
import secrets
import smtplib
from email.message import EmailMessage
from datetime import datetime, timezone, timedelta
from functools import wraps

from flask import Flask, request, jsonify
from flask_cors import CORS
from dotenv import load_dotenv
from pymongo import MongoClient, ASCENDING
from bson import ObjectId
from werkzeug.security import generate_password_hash, check_password_hash
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired

# Load .env from the same folder as app.py
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(BASE_DIR, ".env")
load_dotenv(dotenv_path=ENV_PATH, override=True)

app = Flask(__name__)

app.config["SECRET_KEY"] = os.getenv(
    "SECRET_KEY",
    "smart-tutoring-development-secret-change-this"
)

# CORS: React Vite frontend
CORS(
    app,
    resources={
        r"/api/*": {
            "origins": [
                "http://localhost:5173",
                "http://127.0.0.1:5173",
                "http://localhost:5174",
                "http://127.0.0.1:5174",
                "http://localhost:5175",
                "http://127.0.0.1:5175"
            ]
        }
    }
)

# MongoDB connection
MONGO_URI = os.getenv(
    "MONGO_URI",
    "mongodb://localhost:27017/"
)

client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
db = client["smarttutoring_db"]

students = db["students"]
tutors = db["tutors"]
bookings = db["bookings"]
messages = db["messages"]
notifications = db["notifications"]
ai_chat_history = db["ai_chat_history"]
reviews = db["reviews"]
password_resets = db["password_resets"]

serializer = URLSafeTimedSerializer(app.config["SECRET_KEY"])


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def response_error(message, status=400):
    return jsonify({
        "success": False,
        "error": message
    }), status


def serialize_user(user):
    if not user:
        return None

    data = {
        "id": str(user["_id"]),
        "name": user.get("name", ""),
        "email": user.get("email", ""),
        "role": user.get("role", ""),
    }

    for field in [
        "subjects",
        "experience",
        "qualification",
        "hourly_rate",
        "bio",
        "approved"
    ]:
        if field in user:
            data[field] = user[field]

    return data


def create_token(user):
    return serializer.dumps({
        "id": str(user["_id"]),
        "role": user["role"]
    })


def get_logged_in_user():
    header = request.headers.get("Authorization", "")

    if not header.startswith("Bearer "):
        return None

    token = header.replace("Bearer ", "", 1)

    try:
        payload = serializer.loads(
            token,
            max_age=60 * 60 * 24 * 7
        )

        user_id = ObjectId(payload["id"])
        role = payload["role"]

        if role == "student":
            collection = students
        elif role == "tutor":
            collection = tutors
        else:
            return None

        user = collection.find_one({"_id": user_id})

        if user:
            user["role"] = role

        return user

    except (BadSignature, SignatureExpired, ValueError, KeyError):
        return None


def login_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        user = get_logged_in_user()

        if not user:
            return response_error("Please login first.", 401)

        request.current_user = user
        return function(*args, **kwargs)

    return wrapper


def create_notification(user_id, title, message):
    notifications.insert_one({
        "user_id": str(user_id),
        "title": title,
        "message": message,
        "read": False,
        "created_at": datetime.now(timezone.utc)
    })


def convert_document(document):
    if not document:
        return None

    document["_id"] = str(document["_id"])

    for key, value in document.items():
        if isinstance(value, ObjectId):
            document[key] = str(value)

    return document


# --------------------------------------------------
# ADMIN AUTHENTICATION AND TUTOR APPROVAL
# --------------------------------------------------

def admin_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")

        if not header.startswith("Bearer "):
            return response_error("Admin login required.", 401)

        try:
            payload = serializer.loads(
                header.replace("Bearer ", "", 1),
                max_age=60 * 60 * 8
            )

            if payload.get("role") != "admin":
                return response_error("Admin access required.", 403)

        except (BadSignature, SignatureExpired):
            return response_error(
                "Admin session expired. Please login again.",
                401
            )

        return function(*args, **kwargs)

    return wrapper


@app.route("/api/admin/login", methods=["POST"])
def admin_login():
    data = request.get_json(silent=True) or {}

    # Reload the correct backend .env file
    load_dotenv(dotenv_path=ENV_PATH, override=True)

    configured_email = os.getenv(
        "ADMIN_EMAIL", ""
    ).strip().lower()

    configured_password = os.getenv(
        "ADMIN_PASSWORD", ""
    )

    # Accept common frontend field names
    raw_email = (
        data.get("email")
        or data.get("admin_email")
        or data.get("adminEmail")
        or ""
    )

    raw_password = (
        data.get("password")
        or data.get("admin_password")
        or data.get("adminPassword")
        or ""
    )

    email = str(raw_email).strip().lower()
    password = str(raw_password)

    if not configured_email or not configured_password:
        return response_error(
            "Admin credentials are not configured. Check backend .env.",
            503
        )

    if (
        email != configured_email
        or not secrets.compare_digest(
            password,
            configured_password
        )
    ):
        return response_error(
            "Invalid admin email or password.",
            401
        )

    token = serializer.dumps({
        "role": "admin",
        "email": configured_email
    })

    return jsonify({
        "success": True,
        "token": token,
        "message": "Admin login successful."
    })


@app.route("/api/admin/tutors", methods=["GET"])
@admin_required
def admin_get_tutors():

    pending_list = [
        serialize_user(t)
        for t in tutors.find({
            "approved": False,
            "approval_status": {"$ne": "rejected"}
        }).sort("created_at", -1)
    ]

    approved_list = [
        serialize_user(t)
        for t in tutors.find({
            "approved": True
        }).sort("created_at", -1)
    ]

    return jsonify({
        "success": True,
        "pending": pending_list,
        "approved": approved_list
    })


@app.route(
    "/api/admin/tutors/<tutor_id>/decision",
    methods=["PATCH"]
)
@admin_required
def admin_tutor_decision(tutor_id):

    data = request.get_json(silent=True) or {}
    approved_value = data.get("approved")

    if not isinstance(approved_value, bool):
        return response_error("approved must be true or false.")

    try:
        tutor_object_id = ObjectId(tutor_id)
    except Exception:
        return response_error("Invalid tutor ID.")

    tutor = tutors.find_one({"_id": tutor_object_id})

    if not tutor:
        return response_error("Tutor not found.", 404)

    tutors.update_one(
        {"_id": tutor_object_id},
        {
            "$set": {
                "approved": approved_value,
                "approval_status": (
                    "approved" if approved_value else "rejected"
                ),
                "reviewed_at": datetime.now(timezone.utc)
            }
        }
    )

    create_notification(
        tutor_object_id,
        "Tutor application update",
        (
            "Your tutor account has been approved."
            if approved_value
            else "Your tutor account has been rejected."
        )
    )

    return jsonify({
        "success": True,
        "message": (
            "Tutor approved successfully."
            if approved_value
            else "Tutor rejected successfully."
        )
    })


# --------------------------------------------------
# FORGOT PASSWORD: EMAIL OTP
# --------------------------------------------------

def send_password_otp_email(recipient, otp):

    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_email = os.getenv("SMTP_EMAIL", "")
    smtp_password = os.getenv("SMTP_PASSWORD", "")

    if not smtp_email or not smtp_password:
        raise RuntimeError(
            "Email service is not configured. "
            "Check SMTP_EMAIL and SMTP_PASSWORD in .env."
        )

    message = EmailMessage()
    message["Subject"] = "SmartTutoring Password Reset OTP"
    message["From"] = smtp_email
    message["To"] = recipient

    message.set_content(
        f"Your SmartTutoring password reset OTP is: {otp}\n\n"
        "This OTP is valid for 10 minutes. "
        "Do not share it with anyone."
    )

    with smtplib.SMTP(
        smtp_host,
        smtp_port,
        timeout=20
    ) as server:

        server.starttls()
        server.login(smtp_email, smtp_password)
        server.send_message(message)


@app.route("/api/password/forgot", methods=["POST"])
def forgot_password():

    data = request.get_json(silent=True) or {}

    email = data.get("email", "").strip().lower()
    role = data.get("role", "student").strip().lower()

    if not email or role not in ("student", "tutor"):
        return response_error(
            "A valid email and account type are required."
        )

    collection = students if role == "student" else tutors

    user = collection.find_one({"email": email})

    # Do not reveal whether an account exists
    if not user:
        return jsonify({
            "success": True,
            "message": (
                "If an account matches these details, "
                "an OTP will be sent."
            )
        })

    otp = f"{secrets.randbelow(1000000):06d}"

    password_resets.delete_many({
        "email": email,
        "role": role
    })

    password_resets.insert_one({
        "email": email,
        "role": role,
        "otp_hash": generate_password_hash(otp),
        "expires_at": (
            datetime.now(timezone.utc) + timedelta(minutes=10)
        ),
        "created_at": datetime.now(timezone.utc)
    })

    try:
        send_password_otp_email(email, otp)

    except Exception:
        password_resets.delete_many({
            "email": email,
            "role": role
        })

        app.logger.exception(
            "Password reset email could not be sent"
        )

        return response_error(
            "Could not send OTP. Check SMTP settings in .env.",
            503
        )

    return jsonify({
        "success": True,
        "message": (
            "OTP sent to your registered email. "
            "It is valid for 10 minutes."
        )
    })


@app.route("/api/password/reset", methods=["POST"])
def reset_password():

    data = request.get_json(silent=True) or {}

    email = data.get("email", "").strip().lower()
    role = data.get("role", "student").strip().lower()
    otp = data.get("otp", "").strip()
    new_password = data.get("new_password", "")

    if (
        not email
        or role not in ("student", "tutor")
        or not otp
        or not new_password
    ):
        return response_error(
            "Email, account type, OTP and new password are required."
        )

    if len(new_password) < 6:
        return response_error(
            "New password must contain at least 6 characters."
        )

    reset_record = password_resets.find_one({
        "email": email,
        "role": role
    })

    if not reset_record:
        return response_error(
            "OTP not found. Please request a new OTP.",
            400
        )

    if reset_record["expires_at"] < datetime.now(timezone.utc):
        password_resets.delete_many({
            "email": email,
            "role": role
        })

        return response_error(
            "OTP expired. Please request a new OTP.",
            400
        )

    if not check_password_hash(
        reset_record["otp_hash"],
        otp
    ):
        return response_error("Incorrect OTP.", 400)

    collection = students if role == "student" else tutors

    update_result = collection.update_one(
        {"email": email},
        {
            "$set": {
                "password": generate_password_hash(new_password)
            }
        }
    )

    password_resets.delete_many({
        "email": email,
        "role": role
    })

    if update_result.matched_count == 0:
        return response_error("Account not found.", 404)

    return jsonify({
        "success": True,
        "message": "Password reset successful. Please login."
    })


# --------------------------------------------------
# BASIC ROUTES
# --------------------------------------------------

@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "success": True,
        "message": "SmartTutoring API is running."
    })


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({
        "status": "ok",
        "message": "Backend is running"
    })


@app.route("/api/db-health", methods=["GET"])
def db_health():

    try:
        client.admin.command("ping")

        return jsonify({
            "status": "connected",
            "database": "smarttutoring_db",
            "message": "MongoDB connection successful"
        })

    except Exception as error:
        return response_error(
            "MongoDB connection failed: " + str(error),
            500
        )

# --------------------------------------------------
# STUDENT REGISTRATION
# --------------------------------------------------

@app.route("/api/students/register", methods=["POST"])
def student_register():

    data = request.get_json(silent=True) or {}

    name = data.get("name", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not name or not email or not password:
        return response_error(
            "Name, email and password are required."
        )

    if len(password) < 6:
        return response_error(
            "Password must contain at least 6 characters."
        )

    if students.find_one({"email": email}) or tutors.find_one({"email": email}):
        return response_error(
            "This email is already registered."
        )

    student = {
        "name": name,
        "email": email,
        "password": generate_password_hash(password),
        "role": "student",
        "created_at": datetime.now(timezone.utc)
    }

    result = students.insert_one(student)

    return jsonify({
        "success": True,
        "message": "Student account created successfully.",
        "user": {
            "id": str(result.inserted_id),
            "name": name,
            "email": email,
            "role": "student"
        }
    }), 201


# --------------------------------------------------
# TUTOR REGISTRATION
# --------------------------------------------------

@app.route("/api/tutors/register", methods=["POST"])
def tutor_register():

    data = request.get_json(silent=True) or {}

    name = data.get("name", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    qualification = data.get("qualification", "").strip()
    experience = data.get("experience", 0)
    hourly_rate = data.get("hourly_rate", 0)
    subjects = data.get("subjects", [])
    bio = data.get("bio", "").strip()

    if not name or not email or not password:
        return response_error(
            "Name, email and password are required."
        )

    if len(password) < 6:
        return response_error(
            "Password must contain at least 6 characters."
        )

    if students.find_one({"email": email}) or tutors.find_one({"email": email}):
        return response_error(
            "This email is already registered."
        )

    if not isinstance(subjects, list):
        return response_error(
            "Subjects must be provided as a list."
        )

    try:
        experience = max(0, int(experience))
        hourly_rate = max(0, float(hourly_rate))
    except (ValueError, TypeError):
        return response_error(
            "Experience and hourly rate must be valid numbers."
        )

    tutor = {
        "name": name,
        "email": email,
        "password": generate_password_hash(password),
        "role": "tutor",
        "qualification": qualification,
        "experience": experience,
        "hourly_rate": hourly_rate,
        "subjects": subjects,
        "bio": bio,
        "approved": False,
        "approval_status": "pending",
        "created_at": datetime.now(timezone.utc)
    }

    result = tutors.insert_one(tutor)

    return jsonify({
        "success": True,
        "message": (
            "Tutor account created successfully. "
            "Your profile is waiting for admin approval."
        ),
        "user": {
            "id": str(result.inserted_id),
            "name": name,
            "email": email,
            "role": "tutor",
            "approved": False
        }
    }), 201


# --------------------------------------------------
# USER LOGIN
# --------------------------------------------------

@app.route("/api/login", methods=["POST"])
def user_login():

    data = request.get_json(silent=True) or {}

    email = data.get("email", "").strip().lower()
    password = data.get("password", "")
    role = data.get("role", "student").strip().lower()

    if not email or not password:
        return response_error(
            "Email and password are required."
        )

    if role == "student":
        collection = students
    elif role == "tutor":
        collection = tutors
    else:
        return response_error(
            "Invalid account type."
        )

    user = collection.find_one({"email": email})

    if not user or not check_password_hash(
        user.get("password", ""),
        password
    ):
        return response_error(
            "Invalid email or password.",
            401
        )

    if role == "tutor" and not user.get("approved", False):
        return response_error(
            "Your tutor account is waiting for admin approval.",
            403
        )

    user["role"] = role
    token = create_token(user)

    return jsonify({
        "success": True,
        "message": "Login successful.",
        "token": token,
        "user": serialize_user(user)
    })


# --------------------------------------------------
# CURRENT USER PROFILE
# --------------------------------------------------

@app.route("/api/me", methods=["GET"])
@login_required
def get_me():

    return jsonify({
        "success": True,
        "user": serialize_user(request.current_user)
    })


# --------------------------------------------------
# TUTOR DIRECTORY
# Only admin-approved tutors are publicly visible
# --------------------------------------------------

@app.route("/api/tutors", methods=["GET"])
def get_tutors():

    subject = request.args.get("subject", "").strip()
    search = request.args.get("search", "").strip()

    query = {"approved": True}

    if subject:
        query["subjects"] = {
            "$regex": subject,
            "$options": "i"
        }

    if search:
        query["$or"] = [
            {"name": {"$regex": search, "$options": "i"}},
            {"qualification": {"$regex": search, "$options": "i"}},
            {"subjects": {"$regex": search, "$options": "i"}}
        ]

    tutor_list = []

    for tutor in tutors.find(query).sort("created_at", -1):
        tutor_list.append(serialize_user(tutor))

    return jsonify({
        "success": True,
        "tutors": tutor_list,
        "count": len(tutor_list)
    })


# --------------------------------------------------
# SINGLE TUTOR PROFILE
# --------------------------------------------------

@app.route("/api/tutors/<tutor_id>", methods=["GET"])
def get_tutor_profile(tutor_id):

    try:
        tutor = tutors.find_one({
            "_id": ObjectId(tutor_id),
            "approved": True
        })
    except Exception:
        return response_error("Invalid tutor ID.")

    if not tutor:
        return response_error("Tutor not found.", 404)

    return jsonify({
        "success": True,
        "tutor": serialize_user(tutor)
    })


# --------------------------------------------------
# UPDATE TUTOR PROFILE
# --------------------------------------------------

@app.route("/api/tutors/profile", methods=["PATCH"])
@login_required
def update_tutor_profile():

    user = request.current_user

    if user.get("role") != "tutor":
        return response_error(
            "Only tutors can update tutor profiles.",
            403
        )

    data = request.get_json(silent=True) or {}

    allowed_fields = [
        "name",
        "qualification",
        "experience",
        "hourly_rate",
        "subjects",
        "bio"
    ]

    updates = {}

    for field in allowed_fields:
        if field in data:
            updates[field] = data[field]

    if "name" in updates:
        updates["name"] = str(updates["name"]).strip()

        if not updates["name"]:
            return response_error("Name cannot be empty.")

    if "experience" in updates:
        try:
            updates["experience"] = max(
                0,
                int(updates["experience"])
            )
        except (ValueError, TypeError):
            return response_error("Invalid experience value.")

    if "hourly_rate" in updates:
        try:
            updates["hourly_rate"] = max(
                0,
                float(updates["hourly_rate"])
            )
        except (ValueError, TypeError):
            return response_error("Invalid hourly rate.")

    if "subjects" in updates and not isinstance(
        updates["subjects"], list
    ):
        return response_error("Subjects must be a list.")

    if not updates:
        return response_error("No profile fields provided.")

    tutors.update_one(
        {"_id": user["_id"]},
        {"$set": updates}
    )

    updated_user = tutors.find_one({"_id": user["_id"]})

    return jsonify({
        "success": True,
        "message": "Tutor profile updated.",
        "user": serialize_user(updated_user)
    })


# --------------------------------------------------
# STUDENT PROFILE UPDATE
# --------------------------------------------------

@app.route("/api/students/profile", methods=["PATCH"])
@login_required
def update_student_profile():

    user = request.current_user

    if user.get("role") != "student":
        return response_error(
            "Only students can update this profile.",
            403
        )

    data = request.get_json(silent=True) or {}

    name = data.get("name")

    if name is None or not str(name).strip():
        return response_error("A valid name is required.")

    students.update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "name": str(name).strip()
            }
        }
    )

    updated_user = students.find_one({"_id": user["_id"]})

    return jsonify({
        "success": True,
        "message": "Student profile updated.",
        "user": serialize_user(updated_user)
    })

# --------------------------------------------------
# BOOKING SYSTEM
# --------------------------------------------------

@app.route("/api/bookings", methods=["POST"])
@login_required
def create_booking():

    user = request.current_user
    data = request.get_json(silent=True) or {}

    if user.get("role") != "student":
        return response_error(
            "Only students can book tutors.",
            403
        )

    tutor_id = data.get("tutor_id", "").strip()
    subject = data.get("subject", "").strip()
    booking_date = data.get("booking_date", "").strip()
    booking_time = data.get("booking_time", "").strip()
    notes = data.get("notes", "").strip()

    if not tutor_id or not subject or not booking_date or not booking_time:
        return response_error(
            "Tutor, subject, date and time are required."
        )

    try:
        tutor_object_id = ObjectId(tutor_id)
    except Exception:
        return response_error("Invalid tutor ID.")

    tutor = tutors.find_one({
        "_id": tutor_object_id,
        "approved": True
    })

    if not tutor:
        return response_error(
            "Tutor not found or not approved.",
            404
        )

    booking = {
        "student_id": str(user["_id"]),
        "student_name": user.get("name", ""),
        "tutor_id": str(tutor["_id"]),
        "tutor_name": tutor.get("name", ""),
        "subject": subject,
        "booking_date": booking_date,
        "booking_time": booking_time,
        "notes": notes,
        "status": "pending",
        "created_at": datetime.now(timezone.utc)
    }

    result = bookings.insert_one(booking)

    create_notification(
        tutor["_id"],
        "New booking request",
        f"{user.get('name', 'A student')} requested a {subject} session."
    )

    return jsonify({
        "success": True,
        "message": "Booking request submitted successfully.",
        "booking_id": str(result.inserted_id)
    }), 201


@app.route("/api/bookings", methods=["GET"])
@login_required
def get_bookings():

    user = request.current_user
    user_id = str(user["_id"])

    if user.get("role") == "student":
        query = {"student_id": user_id}
    else:
        query = {"tutor_id": user_id}

    booking_list = []

    for booking in bookings.find(query).sort("created_at", -1):
        booking_list.append(convert_document(booking))

    return jsonify({
        "success": True,
        "bookings": booking_list
    })


@app.route("/api/bookings/<booking_id>", methods=["PATCH"])
@login_required
def update_booking(booking_id):

    user = request.current_user
    data = request.get_json(silent=True) or {}

    status = data.get("status", "").strip().lower()

    allowed_statuses = [
        "accepted",
        "rejected",
        "completed",
        "cancelled"
    ]

    if status not in allowed_statuses:
        return response_error("Invalid booking status.")

    try:
        booking_object_id = ObjectId(booking_id)
    except Exception:
        return response_error("Invalid booking ID.")

    booking = bookings.find_one({
        "_id": booking_object_id
    })

    if not booking:
        return response_error("Booking not found.", 404)

    user_id = str(user["_id"])

    if user.get("role") == "tutor":
        if booking.get("tutor_id") != user_id:
            return response_error(
                "You cannot update this booking.",
                403
            )

        if status not in ["accepted", "rejected", "completed"]:
            return response_error(
                "Invalid tutor booking action."
            )

    elif user.get("role") == "student":
        if booking.get("student_id") != user_id:
            return response_error(
                "You cannot update this booking.",
                403
            )

        if status != "cancelled":
            return response_error(
                "Students can only cancel bookings."
            )

    else:
        return response_error("Access denied.", 403)

    bookings.update_one(
        {"_id": booking_object_id},
        {
            "$set": {
                "status": status,
                "updated_at": datetime.now(timezone.utc)
            }
        }
    )

    receiver_id = (
        booking.get("student_id")
        if user.get("role") == "tutor"
        else booking.get("tutor_id")
    )

    create_notification(
        receiver_id,
        "Booking status updated",
        f"Your booking status is now {status}."
    )

    return jsonify({
        "success": True,
        "message": f"Booking {status} successfully."
    })


# --------------------------------------------------
# MESSAGING SYSTEM
# --------------------------------------------------

@app.route("/api/messages", methods=["POST"])
@login_required
def send_message():

    user = request.current_user
    data = request.get_json(silent=True) or {}

    receiver_id = data.get("receiver_id", "").strip()
    message_text = data.get("message", "").strip()

    if not receiver_id or not message_text:
        return response_error(
            "Receiver and message are required."
        )

    if len(message_text) > 5000:
        return response_error(
            "Message is too long."
        )

    try:
        receiver_object_id = ObjectId(receiver_id)
    except Exception:
        return response_error("Invalid receiver ID.")

    if user.get("role") == "student":
        receiver = tutors.find_one({
            "_id": receiver_object_id,
            "approved": True
        })
    else:
        receiver = students.find_one({
            "_id": receiver_object_id
        })

    if not receiver:
        return response_error("Receiver not found.", 404)

    message = {
        "sender_id": str(user["_id"]),
        "sender_name": user.get("name", ""),
        "receiver_id": receiver_id,
        "receiver_name": receiver.get("name", ""),
        "message": message_text,
        "created_at": datetime.now(timezone.utc)
    }

    result = messages.insert_one(message)

    create_notification(
        receiver_id,
        "New message",
        f"You received a message from {user.get('name', 'a user')}."
    )

    return jsonify({
        "success": True,
        "message": "Message sent.",
        "message_id": str(result.inserted_id)
    }), 201


@app.route("/api/messages/<other_user_id>", methods=["GET"])
@login_required
def get_messages(other_user_id):

    user = request.current_user
    current_id = str(user["_id"])

    try:
        ObjectId(other_user_id)
    except Exception:
        return response_error("Invalid user ID.")

    query = {
        "$or": [
            {
                "sender_id": current_id,
                "receiver_id": other_user_id
            },
            {
                "sender_id": other_user_id,
                "receiver_id": current_id
            }
        ]
    }

    message_list = []

    for message in messages.find(query).sort("created_at", ASCENDING):
        message_list.append(convert_document(message))

    return jsonify({
        "success": True,
        "messages": message_list
    })


# --------------------------------------------------
# NOTIFICATIONS
# --------------------------------------------------

@app.route("/api/notifications", methods=["GET"])
@login_required
def get_notifications():

    user_id = str(request.current_user["_id"])

    notification_list = []

    for notification in notifications.find({
        "user_id": user_id
    }).sort("created_at", -1):

        notification_list.append(
            convert_document(notification)
        )

    return jsonify({
        "success": True,
        "notifications": notification_list
    })


@app.route(
    "/api/notifications/<notification_id>/read",
    methods=["PATCH"]
)
@login_required
def mark_notification_read(notification_id):

    user_id = str(request.current_user["_id"])

    try:
        notification_object_id = ObjectId(notification_id)
    except Exception:
        return response_error("Invalid notification ID.")

    result = notifications.update_one(
        {
            "_id": notification_object_id,
            "user_id": user_id
        },
        {
            "$set": {
                "read": True
            }
        }
    )

    if result.matched_count == 0:
        return response_error(
            "Notification not found.",
            404
        )

    return jsonify({
        "success": True,
        "message": "Notification marked as read."
    })


# --------------------------------------------------
# AI STUDY ASSISTANT
# --------------------------------------------------

@app.route("/api/ai-chat", methods=["POST"])
@login_required
def ai_chat():

    user = request.current_user
    data = request.get_json(silent=True) or {}

    question = data.get("message", "").strip()

    if not question:
        return response_error("Please enter a question.")

    if len(question) > 10000:
        return response_error("Question is too long.")

    api_key = os.getenv("OPENAI_API_KEY", "").strip()

    if not api_key:
        return response_error(
            "AI service is not configured. Add OPENAI_API_KEY "
            "to backend .env.",
            503
        )

    try:
        from openai import OpenAI

        ai_client = OpenAI(api_key=api_key)

        response = ai_client.chat.completions.create(
            model=os.getenv(
                "OPENAI_MODEL",
                "gpt-4o-mini"
            ),
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are SmartTutoring AI Study Assistant. "
                        "Help students understand academic subjects "
                        "and programming concepts clearly. "
                        "Give accurate, educational explanations."
                    )
                },
                {
                    "role": "user",
                    "content": question
                }
            ]
        )

        answer = response.choices[0].message.content or ""

        ai_chat_history.insert_one({
            "user_id": str(user["_id"]),
            "question": question,
            "answer": answer,
            "created_at": datetime.now(timezone.utc)
        })

        return jsonify({
            "success": True,
            "answer": answer
        })

    except ImportError:
        app.logger.exception("OpenAI package is not installed.")

        return response_error(
            "OpenAI package is missing. Install it using "
            "pip install openai.",
            503
        )

    except Exception:
        app.logger.exception("AI request failed.")

        return response_error(
            "AI service could not process your question. "
            "Please try again later.",
            502
        )


@app.route("/api/ai-chat/history", methods=["GET"])
@login_required
def get_ai_chat_history():

    user_id = str(request.current_user["_id"])

    history = []

    for item in ai_chat_history.find({
        "user_id": user_id
    }).sort("created_at", -1).limit(100):

        history.append(convert_document(item))

    return jsonify({
        "success": True,
        "history": history
    })


# --------------------------------------------------
# REVIEWS AND RATINGS
# --------------------------------------------------

@app.route("/api/reviews", methods=["POST"])
@login_required
def create_review():

    user = request.current_user
    data = request.get_json(silent=True) or {}

    if user.get("role") != "student":
        return response_error(
            "Only students can submit tutor reviews.",
            403
        )

    tutor_id = data.get("tutor_id", "").strip()
    rating = data.get("rating")
    review_text = data.get("review", "").strip()

    if not tutor_id or rating is None:
        return response_error(
            "Tutor and rating are required."
        )

    try:
        tutor_object_id = ObjectId(tutor_id)
        rating = int(rating)
    except Exception:
        return response_error(
            "Invalid tutor ID or rating."
        )

    if rating < 1 or rating > 5:
        return response_error(
            "Rating must be between 1 and 5."
        )

    tutor = tutors.find_one({
        "_id": tutor_object_id,
        "approved": True
    })

    if not tutor:
        return response_error("Tutor not found.", 404)

    existing_review = reviews.find_one({
        "student_id": str(user["_id"]),
        "tutor_id": tutor_id
    })

    if existing_review:
        return response_error(
            "You have already reviewed this tutor."
        )

    result = reviews.insert_one({
        "student_id": str(user["_id"]),
        "student_name": user.get("name", ""),
        "tutor_id": tutor_id,
        "tutor_name": tutor.get("name", ""),
        "rating": rating,
        "review": review_text,
        "created_at": datetime.now(timezone.utc)
    })

    return jsonify({
        "success": True,
        "message": "Review submitted successfully.",
        "review_id": str(result.inserted_id)
    }), 201


@app.route("/api/reviews/<tutor_id>", methods=["GET"])
def get_tutor_reviews(tutor_id):

    try:
        ObjectId(tutor_id)
    except Exception:
        return response_error("Invalid tutor ID.")

    review_list = []

    for review in reviews.find({
        "tutor_id": tutor_id
    }).sort("created_at", -1):

        review_list.append(convert_document(review))

    return jsonify({
        "success": True,
        "reviews": review_list
    })


# --------------------------------------------------
# SERVER START
# --------------------------------------------------

if __name__ == "__main__":

    try:
        client.admin.command("ping")
        print("MongoDB connected successfully.")

    except Exception as error:
        print("MongoDB connection failed:", error)

    print("SmartTutoring backend starting...")

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True,
        use_reloader=False
    )
