
import logging
import os
import sys
import uuid
from datetime import date, datetime
from io import BytesIO
from pathlib import Path
from zoneinfo import ZoneInfo

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv
from ethiopian_calendar import (
    parse_ethiopian_date,
    gregorian_to_ethiopian,
    calculate_ethiopian_age,
)
from fastapi import (
    FastAPI,
    File,
    Form,
    Header,
    HTTPException,
    UploadFile,
)
from fastapi.middleware.cors import CORSMiddleware
from PIL import Image, UnidentifiedImageError

from auth import validate_telegram_init_data
from supabase_db import (
    DEPARTMENTS,
    STUDENT_CLASSES,
    supabase,
    STORAGE_BUCKET,
    count_students,
    create_student,
    get_student_by_telegram_id,
)


# ---------------------------------------------------------
# CONFIGURATION
# ---------------------------------------------------------

load_dotenv(PROJECT_ROOT / ".env", override=True)

MAX_PHOTO_SIZE = 5 * 1024 * 1024

ALLOWED_LANGUAGES = {"en", "am", "ti"}

AGE_GROUPS = {
    "ዓበይቲ",
    "ማእከለዎት",
}


def calculate_age(date_of_birth):
    dob = date.fromisoformat(str(date_of_birth)[:10])
    return calculate_ethiopian_age(dob)


def format_ethiopian_date(value):
    if not value:
        return None

    dob = date.fromisoformat(str(value)[:10])
    year, month, day = gregorian_to_ethiopian(dob)

    return f"{day:02d}/{month:02d}/{year}"


ALLOWED_IMAGE_FORMATS = {
    "JPEG": (".jpg", "image/jpeg"),
    "PNG": (".png", "image/png"),
    "WEBP": (".webp", "image/webp"),
}

logger = logging.getLogger(__name__)


# ---------------------------------------------------------
# FASTAPI APPLICATION
# ---------------------------------------------------------

app = FastAPI(
    title="Gete Registration Mini App API",
    description="Backend API for the Gete Telegram Registration Mini App",
    version="2.0.0",
    telemetry={"logs": False},
)


# ---------------------------------------------------------
# CORS
# ---------------------------------------------------------

allowed_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

configured_origins = os.getenv(
    "FRONTEND_URLS",
    os.getenv("FRONTEND_URL", ""),
)

allowed_origins.extend(
    origin.strip().rstrip("/")
    for origin in configured_origins.split(",")
    if origin.strip()
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(dict.fromkeys(allowed_origins)),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------
# SUPABASE HELPERS
# ---------------------------------------------------------

def find_telegram_student(telegram_id):
    """Check whether this Telegram account is already registered."""

    response = (
        supabase.table("students")
        .select("student_id")
        .eq("telegram_user_id", int(telegram_id))
        .limit(1)
        .execute()
    )

    return bool(response.data)


def delete_uploaded_photo(photo_path):
    """Remove an unused photo from Supabase Storage."""

    if not photo_path:
        return

    try:
        supabase.storage.from_(STORAGE_BUCKET).remove([photo_path])
    except Exception:
        logger.exception(
            "Could not remove an unused Supabase photo: %s",
            photo_path,
        )


def get_student_photo_url(photo_path):
    """Generate a temporary URL for a private student profile photo."""

    if not photo_path:
        return None

    try:
        response = (
            supabase.storage
            .from_(STORAGE_BUCKET)
            .create_signed_url(photo_path, 3600)
        )
        return response.signedURL
    except Exception:
        logger.exception("Could not generate student photo URL")
        return None


# ---------------------------------------------------------
# BASIC ENDPOINTS
# ---------------------------------------------------------

@app.get("/")
def home():
    return {
        "message": "Gete Registration API",
        "status": "running",
        "database": "Supabase",
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "service": "Gete Registration API",
    }


# Keep the old endpoint so existing frontend requests
# do not break during the migration.

@app.get("/api/workbook/status")
def workbook_status():
    try:
        student_count = count_students()

        headers = [
            "Student ID",
            "Full Name",
            "Phone Number",
            "Current Address",
            "Registration Date",
            "Service Start Date",
            "Service Department",
            "Date of Birth",
            "Age Group",
            "Age",
            "Telegram User ID",
            "Telegram Chat ID",
            "Telegram Username",
            "Profile Photo",
            "Language",
        ]

        return {
            "workbook": "Supabase",
            "worksheet": "students",
            "status": "connected",
            "student_count": student_count,
            "column_count": len(headers),
            "headers": headers,
            "embedded_image_count": 0,
        }

    except Exception as error:
        logger.exception("Supabase status check failed")

        raise HTTPException(
            status_code=503,
            detail="The student database is currently unavailable.",
        ) from error


# ---------------------------------------------------------
# TELEGRAM AUTHENTICATION
# ---------------------------------------------------------

@app.post("/api/auth/telegram")
def telegram_login(
    init_data: str = Header(
        default="",
        alias="X-Telegram-Init-Data",
    ),
):
    user = validate_telegram_init_data(init_data)

    return {
        "authenticated": True,
        "user": user,
    }


# ---------------------------------------------------------
# EXISTING STUDENT PROFILE
# ---------------------------------------------------------

@app.get("/api/students/me")
def get_my_student_profile(
    init_data: str = Header(
        default="",
        alias="X-Telegram-Init-Data",
    ),
):
    # Verify the Telegram account.

    telegram_user = validate_telegram_init_data(init_data)
    telegram_id = int(telegram_user["id"])

    try:
        student = get_student_by_telegram_id(telegram_id)

        if not student:
            return {
                "registered": False,
                "student": None,
            }

        photo_url = get_student_photo_url(
            student.get("profile_photo")
        )
        try:
            student["age"] = (
                calculate_age(student["date_of_birth"])
                if student.get("date_of_birth")
                else None
            )
        except (TypeError, ValueError):
            logger.warning(
                "Student %s has an invalid date of birth; age was omitted.",
                student.get("id"),
            )
            student["age"] = None

        return {
            "registered": True,
            "student": {
                "id": student["id"],
                "formatted_student_id": student.get("formatted_student_id"),
                "name": student["name"],
                "phone": student["phone"],
                "address": student["address"],
                "language": student["language"],
                "photo_url": photo_url,
                "registration_date": format_ethiopian_date(
                    student.get("registration_date")
                ),
                "service_start_date": format_ethiopian_date(
                    student.get("service_start_date")
                ),
                "service_department": student.get("service_department") or [],
                "date_of_birth": student.get("date_of_birth"),
                "date_of_birth_ec": format_ethiopian_date(
                    student.get("date_of_birth")
                ),
                "age_group": student.get("age_group"),
                "student_class": student.get("student_class"),
                "age": student.get("age"),
            },
        }

    except Exception as error:
        logger.exception("Could not load existing student profile")

        raise HTTPException(
            status_code=503,
            detail="Could not load student profile. Please try again.",
        ) from error


# ---------------------------------------------------------
# STUDENT REGISTRATION
# ---------------------------------------------------------

@app.post("/api/students/register")
async def register_student(
    name: str = Form(...),
    phone: str = Form(...),
    address: str = Form(...),
    service_start_date: str = Form(...),
    service_department: list[str] = Form(default=[]),
    date_of_birth: str = Form(...),
    age_group: str = Form(...),
    student_class: str = Form(...),
    language: str = Form("ti"),
    photo: UploadFile | None = File(None),
    init_data: str = Header(
        default="",
        alias="X-Telegram-Init-Data",
    ),
):
    # 1. Verify Telegram identity.

    telegram_user = validate_telegram_init_data(init_data)

    telegram_id = int(telegram_user["id"])

    # 2. Validate submitted information.

    name = name.strip()
    phone = phone.strip()
    address = address.strip()
    language = language.strip().lower()

    if not name or len(name) > 150:
        raise HTTPException(
            status_code=400,
            detail="Enter a valid full name.",
        )

    if not phone or len(phone) > 40:
        raise HTTPException(
            status_code=400,
            detail="Enter a valid phone number.",
        )

    if not address or len(address) > 250:
        raise HTTPException(
            status_code=400,
            detail="Enter a valid current address.",
        )

    if language not in ALLOWED_LANGUAGES:
        raise HTTPException(
            status_code=400,
            detail="Unsupported registration language.",
        )

    # Validate Ethiopian service start date.
    try:
        service_start = parse_ethiopian_date(
            service_start_date.strip()
        )
        today = datetime.now(
            ZoneInfo("Africa/Addis_Ababa")
        ).date()
        if service_start > today:
            raise ValueError
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=400,
            detail=(
                "Enter a valid Ethiopian service start date "
                "in DD/MM/YYYY format. Future dates are not allowed."
            ),
        )

    # Validate Ethiopian date of birth and calculate age.
    try:
        dob = parse_ethiopian_date(date_of_birth)
        age = calculate_age(dob.isoformat())
    except (TypeError, ValueError) as error:
        raise HTTPException(
            status_code=400,
            detail=(
                "Enter a valid Ethiopian date of birth "
                "in DD/MM/YYYY format. Future dates are not allowed."
            ),
        ) from error

    service_department = list(dict.fromkeys(
        department.strip()
        for department in service_department
        if department.strip()
    ))
    if not set(service_department).issubset(set(DEPARTMENTS)):
        raise HTTPException(
            status_code=400,
            detail="Select valid service departments.",
        )

    age_group = age_group.strip()
    if age_group not in AGE_GROUPS:
        raise HTTPException(
            status_code=400,
            detail="Select a valid age group.",
        )

    student_class = student_class.strip()

    if student_class not in STUDENT_CLASSES:
        raise HTTPException(
            status_code=400,
            detail="Select a valid student class.",
        )

    # 3. Check whether this Telegram account already exists.

    try:
        if find_telegram_student(telegram_id):
            raise HTTPException(
                status_code=409,
                detail=(
                    "This Telegram account is already registered. "
                    "Please contact the administrator for assistance."
                ),
            )

    except HTTPException:
        raise

    except Exception as error:
        logger.exception("Could not check existing student registration")

        raise HTTPException(
            status_code=503,
            detail="Could not verify registration status. Please try again.",
        ) from error

    # 4. Read and validate the optional photo.

    photo_bytes = None
    photo_extension = None
    photo_content_type = None

    if photo and photo.filename:
        photo_bytes = await photo.read(MAX_PHOTO_SIZE + 1)

        if len(photo_bytes) > MAX_PHOTO_SIZE:
            raise HTTPException(
                status_code=413,
                detail="Photo must be 5 MB or smaller.",
            )

        try:
            image = Image.open(BytesIO(photo_bytes))
            image.verify()

            image_format = image.format

            if image_format not in ALLOWED_IMAGE_FORMATS:
                raise HTTPException(
                    status_code=400,
                    detail="Upload a JPG, PNG, or WEBP photo.",
                )

            (
                photo_extension,
                photo_content_type,
            ) = ALLOWED_IMAGE_FORMATS[image_format]

        except HTTPException:
            raise

        except (
            UnidentifiedImageError,
            OSError,
            ValueError,
        ) as error:
            raise HTTPException(
                status_code=400,
                detail="The uploaded photo is not a valid image.",
            ) from error

    # 5. Upload the photo to Supabase Storage, if provided.

    uploaded_photo_path = None

    if photo_bytes and photo_extension:
        uploaded_photo_path = (
            f"students/{telegram_id}/"
            f"{uuid.uuid4().hex}{photo_extension}"
        )

        try:
            supabase.storage.from_(STORAGE_BUCKET).upload(
                uploaded_photo_path,
                photo_bytes,
                file_options={
                    "content-type": photo_content_type,
                    "upsert": "false",
                },
            )

        except Exception as error:
            logger.exception("Supabase photo upload failed")

            raise HTTPException(
                status_code=503,
                detail="Could not upload your photo. Please try again.",
            ) from error

    # 6. Insert the registration into Supabase.

    try:
        registration_date = datetime.now(
            ZoneInfo("Africa/Addis_Ababa")
        ).isoformat()

        student_data = {
            "full_name": name,
            "phone_number": phone,
            "current_address": address,
            "registration_date": registration_date,
            "service_start_date": service_start.isoformat(),
            "service_department": service_department or None,
            "date_of_birth": dob.isoformat(),
            "age_group": age_group,
            "student_class": student_class,
            "telegram_user_id": telegram_id,
            "telegram_chat_id": telegram_id,
            "telegram_username": telegram_user.get("username") or "",
            "profile_photo": uploaded_photo_path,
            "language": language,
        }

        created_student = create_student(student_data)
        created_student["age"] = age

    except Exception as error:
        # Remove the uploaded photo if the database insert fails.

        delete_uploaded_photo(uploaded_photo_path)

        logger.exception("Supabase student registration failed")

        # Handle a duplicate Telegram account caused by
        # two simultaneous registration requests.

        if "23505" in str(error):
            raise HTTPException(
                status_code=409,
                detail=(
                    "This Telegram account is already registered. "
                    "Please contact the administrator for assistance."
                ),
            ) from error

        raise HTTPException(
            status_code=500,
            detail="Registration could not be saved. Please try again.",
        ) from error

    # 7. Return the same basic response structure expected
    # by the existing React Mini App.

    return {
        "success": True,
        "message": "Student registration submitted successfully.",
        "student": {
            "id": created_student["id"],
            "formatted_student_id": created_student.get("formatted_student_id"),
            "name": created_student["name"],
            "phone": created_student["phone"],
            "address": created_student["address"],
            "language": created_student["language"],
            "service_start_date": format_ethiopian_date(
                created_student["service_start_date"]
            ),
            "registration_date": format_ethiopian_date(
                created_student.get("registration_date") or registration_date
            ),
            "service_department": service_department,
            "date_of_birth": created_student["date_of_birth"],
            "date_of_birth_ec": format_ethiopian_date(
                created_student["date_of_birth"]
            ),
            "age_group": created_student["age_group"],
            "student_class": created_student["student_class"],
            "age": created_student["age"],
        },
    }


# ---------------------------------------------------------
# UPLOAD STUDENT PROFILE PHOTO
# ---------------------------------------------------------

@app.post("/api/students/photo")
async def upload_student_photo(
    photo: UploadFile = File(...),
    init_data: str = Header(
        default="",
        alias="X-Telegram-Init-Data",
    ),
):
    telegram_user = validate_telegram_init_data(init_data)
    telegram_id = int(telegram_user["id"])

    try:
        student = get_student_by_telegram_id(telegram_id)
    except Exception as error:
        logger.exception("Could not find student for photo upload")

        raise HTTPException(
            status_code=503,
            detail="Could not verify student registration. Please try again.",
        ) from error

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Student registration not found.",
        )

    photo_bytes = await photo.read(MAX_PHOTO_SIZE + 1)

    if len(photo_bytes) > MAX_PHOTO_SIZE:
        raise HTTPException(
            status_code=413,
            detail="Photo must be 5 MB or smaller.",
        )

    try:
        image = Image.open(BytesIO(photo_bytes))
        image.verify()

        image_format = image.format

        if image_format not in ALLOWED_IMAGE_FORMATS:
            raise HTTPException(
                status_code=400,
                detail="Upload a JPG, PNG, or WEBP photo.",
            )

        photo_extension, photo_content_type = (
            ALLOWED_IMAGE_FORMATS[image_format]
        )

    except HTTPException:
        raise

    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
    ) as error:
        raise HTTPException(
            status_code=400,
            detail="The uploaded photo is not a valid image.",
        ) from error

    uploaded_photo_path = (
        f"students/{telegram_id}/"
        f"{uuid.uuid4().hex}{photo_extension}"
    )

    try:
        supabase.storage.from_(STORAGE_BUCKET).upload(
            uploaded_photo_path,
            photo_bytes,
            file_options={
                "content-type": photo_content_type,
                "upsert": "false",
            },
        )
    except Exception as error:
        delete_uploaded_photo(uploaded_photo_path)
        logger.exception("Supabase student photo upload failed")

        raise HTTPException(
            status_code=503,
            detail="Could not upload your photo. Please try again.",
        ) from error

    try:
        response = (
            supabase.table("students")
            .update({"profile_photo": uploaded_photo_path})
            .eq("student_id", student["id"])
            .select("student_id")
            .execute()
        )
    except Exception as error:
        delete_uploaded_photo(uploaded_photo_path)
        logger.exception("Could not save the student photo path")

        raise HTTPException(
            status_code=503,
            detail="Could not save your photo. Please try again.",
        ) from error

    if not response.data:
        delete_uploaded_photo(uploaded_photo_path)
        raise HTTPException(
            status_code=404,
            detail="Student registration not found.",
        )

    previous_photo_path = student.get("profile_photo")
    if previous_photo_path:
        delete_uploaded_photo(previous_photo_path)

    return {
        "success": True,
        "message": "Profile photo uploaded successfully.",
        "photo_url": get_student_photo_url(uploaded_photo_path),
    }
