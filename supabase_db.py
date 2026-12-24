import os
import re
from pathlib import Path

from dotenv import load_dotenv
from supabase import create_client


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env", override=True)

SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip()
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()

TABLE_NAME = "students"
STORAGE_BUCKET = "student-photos"

# --------------------------------------------------
# ALLOWED STUDENT CLASSES
# --------------------------------------------------

STUDENT_CLASSES = [
    "1ይ ዓመት",
    "2ይ ዓመት",
    "3ይ ዓመት",
    "4ይ ዓመት",
    "ነባር ኣባል",
]

if not SUPABASE_URL:
    raise RuntimeError("SUPABASE_URL is missing from .env")

if not SUPABASE_KEY:
    raise RuntimeError("SUPABASE_SERVICE_ROLE_KEY is missing from .env")

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)


# --------------------------------------------------
# ALLOWED SERVICE DEPARTMENTS
# --------------------------------------------------

DEPARTMENTS = [
    "ትምህርቲ",
    "መዝሙር",
    "ልምዓት",
    "ስነ ጽሑፍ",
    "መርኃግብሪ",
    "ርክብ",
    "ንብረት",
]


def normalize_departments(value):
    """
    Convert service departments into a clean list.

    Supports:
    - None
    - Empty string
    - A single department string (legacy data)
    - A list of departments
    """

    if value is None:
        return []

    if isinstance(value, str):
        value = [value]

    if not isinstance(value, (list, tuple)):
        return []

    departments = []

    for department in value:
        if not isinstance(department, str):
            continue

        department = department.strip()

        if department and department not in departments:
            departments.append(department)

    return departments


# --------------------------------------------------
# DATABASE FIELD MAPPING
# --------------------------------------------------

EDITABLE_FIELDS = {
    "name": "full_name",
    "phone": "phone_number",
    "address": "current_address",
}


def normalize_student(row):
    """Convert a Supabase row to the format used by the bot."""

    if not row:
        return None

    photo = row.get("profile_photo")

    language = row.get("language", "ti")
    if language not in ("en", "am", "ti"):
        language = "ti"

    return {
        "id": row.get("student_id"),
        "formatted_student_id": row.get("formatted_student_id"),
        "name": row.get("full_name", ""),
        "phone": row.get("phone_number", ""),
        "address": row.get("current_address", ""),
        "date": row.get("registration_date", ""),
        "service_start_date": row.get("service_start_date"),
        "service_department": normalize_departments(
            row.get("service_department")
        ),
        "date_of_birth": row.get("date_of_birth"),
        "age_group": row.get("age_group"),
        "student_class": row.get("student_class"),
        "telegram_user_id": row.get("telegram_user_id"),
        "chat_id": row.get("telegram_chat_id"),
        "telegram_username": row.get("telegram_username") or "Not set",
        "photo_status": "Photo stored" if photo else "No photo",
        "profile_photo": photo,
        "language": language,
    }


# --------------------------------------------------
# CONNECTION AND COUNT
# --------------------------------------------------

def test_connection():
    response = (
        supabase.table(TABLE_NAME)
        .select("student_id")
        .limit(1)
        .execute()
    )
    return response is not None


def count_students():
    response = (
        supabase.table(TABLE_NAME)
        .select("student_id", count="exact")
        .execute()
    )
    return response.count or 0


# --------------------------------------------------
# LIST STUDENTS
# --------------------------------------------------

def list_students():
    response = (
        supabase.table(TABLE_NAME)
        .select("*")
        .order("student_id", desc=False)
        .execute()
    )

    return [
        normalize_student(row)
        for row in (response.data or [])
    ]


# --------------------------------------------------
# GET STUDENT BY STUDENT ID
# --------------------------------------------------

def get_student(student_id):
    try:
        student_id = int(student_id)
    except (TypeError, ValueError):
        return None

    response = (
        supabase.table(TABLE_NAME)
        .select("*")
        .eq("student_id", student_id)
        .limit(1)
        .execute()
    )

    if not response.data:
        return None

    return normalize_student(response.data[0])


# --------------------------------------------------
# GET STUDENT BY TELEGRAM USER ID
# --------------------------------------------------

def get_student_by_telegram_id(telegram_user_id):
    """Find the registered student linked to a Telegram account."""

    try:
        telegram_user_id = int(telegram_user_id)
    except (TypeError, ValueError):
        return None

    response = (
        supabase.table(TABLE_NAME)
        .select("*")
        .eq("telegram_user_id", telegram_user_id)
        .limit(1)
        .execute()
    )

    if not response.data:
        return None

    return normalize_student(response.data[0])


# --------------------------------------------------
# SEARCH BY NAME OR STUDENT ID
# --------------------------------------------------

def search_students(search_term):
    """
    Search by:
    - Exact Student ID when the search term is numeric
    - Partial student name, case-insensitive
    """

    term = str(search_term or "").strip()

    if not term:
        return []

    results = {}

    if term.isdigit():
        response = (
            supabase.table(TABLE_NAME)
            .select("*")
            .eq("student_id", int(term))
            .execute()
        )

        for row in response.data or []:
            results[row["student_id"]] = row

    safe_term = re.sub(r'[(),."\\]', " ", term).strip()

    if safe_term:
        response = (
            supabase.table(TABLE_NAME)
            .select("*")
            .ilike("full_name", f"%{safe_term}%")
            .order("student_id", desc=False)
            .execute()
        )

        for row in response.data or []:
            results[row["student_id"]] = row

    return [
        normalize_student(row)
        for row in sorted(
            results.values(),
            key=lambda item: item["student_id"]
        )
    ]


# --------------------------------------------------
# CREATE STUDENT
# --------------------------------------------------

def create_student(student_data):
    """
    Insert a student.

    Do not provide student_id here.
    Supabase generates it automatically.

    service_department is stored as a PostgreSQL TEXT[] array.
    """

    allowed_columns = {
        "full_name",
        "phone_number",
        "current_address",
        "telegram_user_id",
        "telegram_chat_id",
        "telegram_username",
        "profile_photo",
        "language",
        "registration_date",
        "service_start_date",
        "service_department",
        "date_of_birth",
        "age_group",
        "student_class",
    }

    data = {
        key: value
        for key, value in student_data.items()
        if key in allowed_columns
    }

    # Optional multi-select field.
    departments = normalize_departments(
        data.get("service_department")
    )

    invalid_departments = [
        department
        for department in departments
        if department not in DEPARTMENTS
    ]

    if invalid_departments:
        raise ValueError(
            f"Invalid service departments: {invalid_departments}"
        )

    data["service_department"] = departments or None

    # Required student class.
    student_class = str(data.get("student_class") or "").strip()

    if student_class not in STUDENT_CLASSES:
        raise ValueError("Please select a valid student class.")

    data["student_class"] = student_class

    response = (
        supabase.table(TABLE_NAME)
        .insert(data)
        .execute()
    )

    if not response.data:
        raise RuntimeError("Supabase did not return the created student.")

    return normalize_student(response.data[0])


# --------------------------------------------------
# EDIT STUDENT
# --------------------------------------------------

def update_student(student_id, field, value):
    """
    Update a student's name, phone number, or address.
    """

    try:
        student_id = int(student_id)
    except (TypeError, ValueError):
        return False

    column = EDITABLE_FIELDS.get(field)

    if not column:
        raise ValueError(f"Unsupported student field: {field}")

    response = (
        supabase.table(TABLE_NAME)
        .update({column: value})
        .eq("student_id", student_id)
        .execute()
    )

    return bool(response.data)


# --------------------------------------------------
# DELETE STUDENT
# --------------------------------------------------

def delete_student(student_id):
    try:
        student_id = int(student_id)
    except (TypeError, ValueError):
        return False

    response = (
        supabase.table(TABLE_NAME)
        .delete()
        .eq("student_id", student_id)
        .execute()
    )

    return bool(response.data)


# --------------------------------------------------
# EXPORT DATA
# --------------------------------------------------

def get_all_student_rows():
    """Return raw database rows for Excel export."""

    response = (
        supabase.table(TABLE_NAME)
        .select("*")
        .order("student_id", desc=False)
        .execute()
    )

    return response.data or []


# --------------------------------------------------
# DOWNLOAD STUDENT PHOTO FROM SUPABASE STORAGE
# --------------------------------------------------

def download_student_photo(storage_path):
    """Download a student's original photo from private Supabase Storage."""

    if not storage_path:
        return None

    response = (
        supabase.storage
        .from_(STORAGE_BUCKET)
        .download(storage_path)
    )

    if isinstance(response, bytes):
        return response

    return bytes(response)