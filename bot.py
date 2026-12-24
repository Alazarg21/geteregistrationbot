import os
import re
import logging
import asyncio
from datetime import date, datetime
from zoneinfo import ZoneInfo
from pathlib import Path
from io import BytesIO

from dotenv import load_dotenv
from ethiopian_calendar import (
    parse_ethiopian_date,
    gregorian_to_ethiopian,
)
from supabase_db import (
    DEPARTMENTS,
    STUDENT_CLASSES,
    create_student,
    list_students,
    get_student as db_get_student,
    search_students,
    update_student,
    delete_student as db_delete_student,
    get_all_student_rows,
    download_student_photo,
    normalize_departments,
)
from openpyxl import Workbook
from openpyxl.drawing.image import Image as ExcelImage
from openpyxl.utils import get_column_letter
from PIL import Image as PILImage

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    WebAppInfo,
)

from telegram.error import Forbidden, RetryAfter, TelegramError

from telegram.ext import (
    Application,
    ApplicationHandlerStop,
    CommandHandler,
    ConversationHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    TypeHandler,
    filters,
)


# =========================================================
# GETE REGISTRATION BOT
# REACT MINI APP + ADMIN CONTROLS
# python-telegram-bot 22.8
# =========================================================


# ---------------------------------------------------------
# LOGGING
# ---------------------------------------------------------

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------
# CONFIGURATION
# ---------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env", override=True)

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
WEB_APP_URL = os.getenv("WEB_APP_URL", "").strip()

_admin_value = os.getenv("ADMIN_IDS", "").strip()

if not _admin_value:
    _admin_value = os.getenv("ADMIN_ID", "").strip()

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN is missing in .env")

if not WEB_APP_URL.startswith("https://"):
    raise RuntimeError(
        "WEB_APP_URL must be a public HTTPS URL in .env"
    )

if not _admin_value:
    raise RuntimeError("ADMIN_IDS or ADMIN_ID is missing in .env")

try:
    ADMIN_IDS = {
        int(item.strip())
        for item in _admin_value.split(",")
        if item.strip()
    }

    if not ADMIN_IDS:
        raise ValueError

except ValueError as exc:
    raise RuntimeError(
        "ADMIN_IDS must contain numeric Telegram user IDs."
    ) from exc


BASE_HEADERS = [
    "Formatted Student ID",
    "Database ID",
    "Full Name",
    "Phone Number",
    "Current Address",
    "Registration Date",
    "Service Start Date",
    "Service Department",
    "Date of Birth",
    "Age Group",
    "Student Class",
]

TELEGRAM_HEADERS = [
    "Telegram User ID",
    "Telegram Chat ID",
    "Telegram Username",
    "Profile Photo",
    "Language",
]

HEADERS = BASE_HEADERS + TELEGRAM_HEADERS

AGE_GROUPS = {"ዓበይቲ", "ማእከለዎት"}


# ---------------------------------------------------------
# CONVERSATION STATES
# ---------------------------------------------------------

(
    EDIT_FIELD,
    EDIT_VALUE,
    BROADCAST_MESSAGE,
    BROADCAST_CONFIRM,
    DELETE_CONFIRM,
    REGISTER_NAME,
    REGISTER_PHONE,
    REGISTER_ADDRESS,
    REGISTER_SERVICE_START_DATE,
    REGISTER_DATE_OF_BIRTH,
    REGISTER_SERVICE_DEPARTMENT,
    REGISTER_AGE_GROUP,
    REGISTER_STUDENT_CLASS,
    REGISTER_LANGUAGE,
) = range(14)


# =========================================================
# PRIVATE CHAT PROTECTION
# =========================================================

async def private_chat_only(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    """
    Allow the bot to operate only in private chats.
    """

    chat = update.effective_chat

    if chat and chat.type != "private":

        message = update.effective_message

        if message and message.text and message.text.startswith("/"):
            try:
                await message.reply_text(
                    "Please open Gete Registration Bot in a private chat."
                )
            except TelegramError:
                pass

        raise ApplicationHandlerStop


def as_int(value):
    try:
        return int(value)

    except (TypeError, ValueError):
        try:
            return int(float(value))

        except (TypeError, ValueError):
            return None


# =========================================================
# SUPABASE STUDENT READING
# =========================================================

def read_students():
    try:
        return list_students()
    except Exception:
        logger.exception("Unable to read students from Supabase")
        raise


def get_student(student_id):
    try:
        return db_get_student(student_id)
    except Exception:
        logger.exception(
            "Unable to retrieve student ID %s from Supabase",
            student_id,
        )
        raise


# =========================================================
# ADMIN AUTHORIZATION
# =========================================================

def is_admin(update):
    user = update.effective_user

    return (
        user is not None
        and user.id in ADMIN_IDS
    )


async def admin_only(update):
    """
    Check administrator authorization and private chat.
    """

    if not is_admin(update):

        message = update.effective_message

        if message:
            await message.reply_text(
                "Access denied. This function is for authorized administrators only."
            )

        return False

    chat = update.effective_chat

    if not chat or chat.type != "private":
        return False

    return True


# =========================================================
# KEYBOARDS
# =========================================================

def user_start_keyboard():
    """
    Ordinary users receive only the React Mini App button.
    """

    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "📱 Open Gete App",
                web_app=WebAppInfo(url=WEB_APP_URL),
            )
        ]
    ])


def admin_start_keyboard():
    """
    Administrators receive the Mini App and Admin Panel buttons.
    """

    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "📱 Open Gete App",
                web_app=WebAppInfo(url=WEB_APP_URL),
            )
        ],
        [
            InlineKeyboardButton(
                "⚙️ Admin Panel",
                callback_data="admin:menu",
            )
        ],
    ])


def admin_menu_keyboard():
    """
    Admin-only inline buttons.
    """

    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "👥 View Students",
                callback_data="admin:students",
            )
        ],
        [
            InlineKeyboardButton(
                "➕ Register Student",
                callback_data="admin:register",
            )
        ],
        [
            InlineKeyboardButton(
                "📥 Export Excel",
                callback_data="admin:export",
            )
        ],
        [
            InlineKeyboardButton(
                "📢 Broadcast Message",
                callback_data="admin:broadcast",
            )
        ],
        [
            InlineKeyboardButton(
                "🔎 Search Instructions",
                callback_data="admin:search",
            )
        ],
        [
            InlineKeyboardButton(
                "✏️ Edit / Delete Instructions",
                callback_data="admin:edit",
            )
        ],
    ])


# =========================================================
# START COMMAND
# =========================================================

async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    """
    Students: React Mini App button only.
    Administrators: React Mini App + Admin Panel buttons.
    """

    if not update.effective_chat:
        return

    if update.effective_chat.type != "private":
        return

    if is_admin(update):

        message = (
            "Welcome to Gete Registration Administration 🎓\n\n"
            "You can open the registration application or manage "
            "student records using the Admin Panel."
        )

        keyboard = admin_start_keyboard()

    else:

        message = (
            "Welcome to Gete Sunday School Registration 🎓\n\n"
            "Tap below to open the Gete Registration App."
        )

        keyboard = user_start_keyboard()

    await update.effective_message.reply_text(
        message,
        reply_markup=keyboard,
    )


# =========================================================
# ADMIN MENU
# =========================================================

async def admin_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await admin_only(update):
        return

    await update.effective_message.reply_text(
        "GETE REGISTRATION — ADMIN PANEL\n\n"
        "Choose an administrative action below.\n\n"
        "Text commands:\n"
        "/students — List student records\n"
        "/search WORD — Search student records\n"
        "/register — Register a student manually\n"
        "/edit NAME_OR_ID — Edit student details\n"
        "/delete NAME_OR_ID — Delete after confirmation\n"
        "/export — Download Excel workbook\n"
        "/broadcast [NAME_OR_ID] — Message all or one student\n",
        reply_markup=admin_menu_keyboard(),
    )


async def admin_menu_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    query = update.callback_query

    await query.answer()

    if not is_admin(update):
        await query.message.reply_text(
            "Access denied. Administrator authorization is required."
        )
        return

    if update.effective_chat.type != "private":
        return

    action = query.data.split(":", 1)[1]

    if action == "menu":

        await query.message.reply_text(
            "GETE REGISTRATION — ADMIN PANEL\n\n"
            "Choose an administrative action below.\n\n"
            "Commands:\n"
            "/students\n"
            "/search WORD\n"
            "/register — Register a student manually\n"
            "/edit NAME_OR_ID\n"
            "/delete NAME_OR_ID — confirm before deleting\n"
            "/export\n"
            "/broadcast [NAME_OR_ID] — all or one student",
            reply_markup=admin_menu_keyboard(),
        )

    elif action == "students":
        await send_students(query.message)

    elif action == "export":
        await send_export(query.message)

    elif action == "broadcast":
        await query.message.reply_text(
            "To message all registered students, send:\n\n"
            "/broadcast\n\n"
            "To message one student, send:\n"
            "/broadcast NAME_OR_ID\n\n"
            "The bot will ask for the message and confirmation."
        )

    elif action == "search":
        await query.message.reply_text(
            "Search student records using:\n\n"
            "/search NAME\n"
            "/search PHONE\n"
            "/search ADDRESS\n"
            "/search STUDENT_ID"
        )

    elif action == "edit":
        await query.message.reply_text(
            "Edit student records using:\n\n"
            "/edit NAME_OR_ID\n\n"
            "Delete a student using:\n"
            "/delete NAME_OR_ID\n"
            "Deletion requires YES confirmation."
        )


# =========================================================
# STUDENT LIST
# =========================================================

def format_date_ec(value):
    if not value:
        return "Not specified"

    try:
        gregorian_date = date.fromisoformat(str(value)[:10])
        year, month, day = gregorian_to_ethiopian(gregorian_date)
        return f"{day:02d}/{month:02d}/{year}"
    except (TypeError, ValueError):
        return "Not specified"


def format_student_admin(student):
    departments = student.get("service_department") or []
    if isinstance(departments, str):
        departments = [departments] if departments.strip() else []
    department_text = (
        ", ".join(departments)
        if departments
        else "Not specified"
    )

    return (
        f"Student ID: {student.get('formatted_student_id') or student['id']}\n"
        f"Database ID: {student['id']}\n"
        f"Name: {student['name']}\n"
        f"Phone: {student['phone']}\n"
        f"Address: {student['address']}\n"
        "Registration Date: "
        f"{format_date_ec(student.get('date'))}\n"
        "Service Start Date: "
        f"{format_date_ec(student.get('service_start_date'))}\n"
        f"Service Department: {department_text}\n"
        "Date of Birth: "
        f"{format_date_ec(student.get('date_of_birth'))}\n"
        f"Age Group: {student.get('age_group') or 'Not specified'}\n"
        f"Student Class: {student.get('student_class') or 'Not specified'}\n"
        f"Telegram: {student['telegram_username']}\n"
        f"Language: {student['language']}\n"
        f"Photo: {student['photo_status']}\n"
        "-------------------------"
    )


async def send_long_message(message, text, limit=3500):
    while len(text) > limit:

        split_at = text.rfind("\n", 0, limit)

        if split_at <= 0:
            split_at = limit

        await message.reply_text(text[:split_at])

        text = text[split_at:].lstrip("\n")

    if text:
        await message.reply_text(text)


async def send_students(message):
    students = read_students()

    if not students:
        await message.reply_text(
            "No student registrations found."
        )
        return

    await message.reply_text(
        f"Total registered students: {len(students)}"
    )

    await send_long_message(
        message,
        "\n".join(
            format_student_admin(student)
            for student in students
        ),
    )


async def students_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await admin_only(update):
        return

    await send_students(update.effective_message)


# =========================================================
# STUDENT SEARCH
# =========================================================

async def search_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await admin_only(update):
        return

    query = " ".join(context.args).strip()

    if not query:
        await update.effective_message.reply_text(
            "Enter a student name or Student ID.\n\n"
            "Examples:\n"
            "/search 12\n"
            "/search Tesfay"
        )
        return

    try:
        matches = search_students(query)
    except Exception:
        logger.exception("Unable to search students in Supabase")
        await update.effective_message.reply_text(
            "Search failed. Please try again."
        )
        return

    if not matches:
        await update.effective_message.reply_text(
            "No matching students found."
        )
        return

    await update.effective_message.reply_text(
        f"Found {len(matches)} matching student(s)."
    )

    await send_long_message(
        update.effective_message,
        "\n".join(
            format_student_admin(student)
            for student in matches
        ),
    )


# =========================================================
# EDIT STUDENT
# =========================================================

def edit_student(student_id, field, value):
    """Update a student in Supabase using their Student ID."""
    return update_student(student_id, field, value)


async def edit_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await admin_only(update):
        return ConversationHandler.END

    query = " ".join(context.args).strip()
    if not query:
        await update.effective_message.reply_text(
            "Usage:\n"
            "/edit STUDENT_ID\n"
            "/edit STUDENT_NAME\n\n"
            "Examples:\n"
            "/edit 12\n"
            "/edit Tesfay"
        )
        return ConversationHandler.END

    try:
        matches = search_students(query)
    except Exception:
        logger.exception("Unable to find student for editing")
        await update.effective_message.reply_text(
            "Unable to search students. Please try again."
        )
        return ConversationHandler.END

    if not matches:
        await update.effective_message.reply_text(
            "No matching student found."
        )
        return ConversationHandler.END

    if len(matches) > 1:
        await update.effective_message.reply_text(
            "Several students match that name.\n\n"
            "Please select the correct Student ID and run:\n"
            "/edit STUDENT_ID\n\n"
            + "\n".join(
                f"ID: {student['id']} | Name: {student['name']}"
                for student in matches
            )
        )
        return ConversationHandler.END

    student = matches[0]
    student_id = student["id"]

    context.user_data["edit_student_id"] = student_id

    await update.effective_message.reply_text(
        f"Editing student {student_id}: {student['name']}\n\n"
        "Which field should change?\n\n"
        "Send one of:\n"
        "name\n"
        "phone\n"
        "address\n\n"
        "Use /cancel to stop."
    )

    return EDIT_FIELD


async def receive_edit_field(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await admin_only(update):
        return ConversationHandler.END

    field = update.effective_message.text.strip().lower()

    if field not in {"name", "phone", "address"}:

        await update.effective_message.reply_text(
            "Please enter name, phone, or address."
        )

        return EDIT_FIELD

    context.user_data["edit_field"] = field

    await update.effective_message.reply_text(
        f"Enter the new {field}:"
    )

    return EDIT_VALUE


def valid_phone(phone):
    phone = phone.strip()

    if not re.fullmatch(
        r"\+?[0-9][0-9\s-]{5,18}[0-9]",
        phone,
    ):
        return False

    digits = re.sub(r"\D", "", phone)

    return 7 <= len(digits) <= 15


def clean_text(value):
    return " ".join(value.strip().split())


async def receive_edit_value(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await admin_only(update):
        return ConversationHandler.END

    field = context.user_data.get("edit_field")
    student_id = context.user_data.get("edit_student_id")

    value = clean_text(update.effective_message.text)

    if not field or not student_id:

        await update.effective_message.reply_text(
            "Edit session expired. Start again with /edit STUDENT_ID or /edit NAME."
        )

        return ConversationHandler.END

    if field == "name" and not 2 <= len(value) <= 100:

        await update.effective_message.reply_text(
            "Enter a name between 2 and 100 characters."
        )

        return EDIT_VALUE

    if field == "phone" and not valid_phone(value):

        await update.effective_message.reply_text(
            "Enter a valid phone number, e.g. +251912345678."
        )

        return EDIT_VALUE

    if field == "address" and not 2 <= len(value) <= 200:

        await update.effective_message.reply_text(
            "Enter an address between 2 and 200 characters."
        )

        return EDIT_VALUE

    try:
        updated = edit_student(student_id, field, value)

    except PermissionError:

        await update.effective_message.reply_text(
            "Database update failed. Please try again."
        )

        return ConversationHandler.END

    except Exception:

        logger.exception("Unable to update student")

        await update.effective_message.reply_text(
            "The update failed. Please check the database connection."
        )

        return ConversationHandler.END

    await update.effective_message.reply_text(
        f"Student {student_id} updated successfully."
        if updated
        else "Student ID not found."
    )

    context.user_data.pop("edit_student_id", None)
    context.user_data.pop("edit_field", None)

    return ConversationHandler.END


# =========================================================
# DELETE STUDENT — ID OR NAME + CONFIRMATION
# =========================================================

def remove_student(student_id):
    """Delete a student from Supabase using their Student ID."""
    return db_delete_student(student_id)


async def delete_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await admin_only(update):
        return ConversationHandler.END

    query = " ".join(context.args).strip()
    if not query:
        await update.effective_message.reply_text(
            "Find a student by ID or name:\n\n"
            "/delete 12\n"
            "/delete Tesfay\n\n"
            "The bot will ask for confirmation before deleting."
        )
        return ConversationHandler.END

    try:
        matches = search_students(query)
    except Exception:
        logger.exception("Unable to find student for deletion")
        await update.effective_message.reply_text(
            "Unable to search students. Please try again."
        )
        return ConversationHandler.END

    if not matches:
        await update.effective_message.reply_text(
            "No matching student found."
        )
        return ConversationHandler.END

    if len(matches) > 1:
        await update.effective_message.reply_text(
            "Several students match that name.\n\n"
            "Please select the correct Student ID and run:\n"
            "/delete STUDENT_ID\n\n"
            + "\n".join(
                f"ID: {student['id']} | Name: {student['name']}"
                for student in matches
            )
        )
        return ConversationHandler.END

    student = matches[0]
    student_id = student["id"]

    context.user_data["delete_student_id"] = student_id
    context.user_data["delete_student_name"] = student["name"]

    await update.effective_message.reply_text(
        "DELETE CONFIRMATION\n\n"
        f"Student ID: {student_id}\n"
        f"Name: {student['name']}\n\n"
        "Send YES to permanently delete this student, or NO to cancel."
    )

    return DELETE_CONFIRM


async def confirm_delete(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await admin_only(update):
        return ConversationHandler.END

    answer = update.effective_message.text.strip().casefold()
    student_id = context.user_data.get("delete_student_id")
    student_name = context.user_data.get("delete_student_name")

    if answer in {"no", "n", "cancel"}:
        context.user_data.pop("delete_student_id", None)
        context.user_data.pop("delete_student_name", None)
        await update.effective_message.reply_text(
            "Deletion cancelled. No student record was deleted."
        )
        return ConversationHandler.END

    if answer not in {"yes", "y"}:
        await update.effective_message.reply_text(
            "Reply YES to delete or NO to cancel."
        )
        return DELETE_CONFIRM

    if student_id is None or student_name is None:
        await update.effective_message.reply_text(
            "Delete confirmation expired. Start again with /delete NAME_OR_ID."
        )
        return ConversationHandler.END

    try:
        deleted = remove_student(student_id)
    except Exception:
        logger.exception("Unable to delete student")
        context.user_data.pop("delete_student_id", None)
        context.user_data.pop("delete_student_name", None)
        await update.effective_message.reply_text(
            "The deletion failed. Please check the database connection."
        )
        return ConversationHandler.END

    context.user_data.pop("delete_student_id", None)
    context.user_data.pop("delete_student_name", None)

    await update.effective_message.reply_text(
        f"Student {student_id} ({student_name}) was deleted."
        if deleted
        else "Student ID not found."
    )

    return ConversationHandler.END


# =========================================================
# EXPORT EXCEL
# =========================================================

async def send_export(message):
    filename = (
        "students_export_"
        + datetime.now().strftime("%Y%m%d_%H%M%S")
        + ".xlsx"
    )

    workbook = None
    output = None
    photo_streams = []

    try:
        rows = get_all_student_rows()
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Students"
        export_headers = [
            "Profile Photo (Embedded)" if header == "Profile Photo" else header
            for header in HEADERS
        ]
        sheet.append(export_headers)
        photo_column = HEADERS.index("Profile Photo") + 1
        photo_column_letter = get_column_letter(photo_column)
        sheet.column_dimensions[photo_column_letter].width = 18
        sheet.row_dimensions[1].height = 25
        embedded_count = 0
        failed_count = 0

        for row in rows:
            departments = normalize_departments(
                row.get("service_department")
            )
            values = {
                "Formatted Student ID": row.get("formatted_student_id"),
                "Database ID": row.get("student_id"),
                "Full Name": row.get("full_name"),
                "Phone Number": row.get("phone_number"),
                "Current Address": row.get("current_address"),
                "Registration Date": format_date_ec(
                    row.get("registration_date")
                ),
                "Service Start Date": format_date_ec(
                    row.get("service_start_date")
                ),
                "Service Department": ", ".join(departments),
                "Date of Birth": format_date_ec(
                    row.get("date_of_birth")
                ),
                "Age Group": row.get("age_group"),
                "Student Class": row.get("student_class"),
                "Telegram User ID": row.get("telegram_user_id"),
                "Telegram Chat ID": row.get("telegram_chat_id"),
                "Telegram Username": row.get("telegram_username"),
                "Profile Photo": None,
                "Language": row.get("language"),
            }
            sheet.append([
                values.get(header)
                for header in HEADERS
            ])
            excel_row = sheet.max_row
            storage_path = row.get("profile_photo")
            if not storage_path:
                continue

            try:
                photo_data = download_student_photo(storage_path)
                if not photo_data:
                    failed_count += 1
                    sheet.cell(excel_row, photo_column, "Photo unavailable")
                    continue

                with PILImage.open(BytesIO(photo_data)) as source_image:
                    photo = source_image.convert("RGBA")
                    photo.thumbnail((96, 96))
                    photo_stream = BytesIO()
                    photo_streams.append(photo_stream)
                    photo.save(photo_stream, format="PNG")

                photo_stream.seek(0)
                sheet.row_dimensions[excel_row].height = 75
                sheet.add_image(
                    ExcelImage(photo_stream),
                    f"{photo_column_letter}{excel_row}",
                )
                embedded_count += 1
            except Exception:
                failed_count += 1
                sheet.cell(excel_row, photo_column, "Photo unavailable")
                logger.exception(
                    "Unable to export photo for student ID %s",
                    row.get("student_id"),
                )

        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions

        output = BytesIO()
        workbook.save(output)
        output.seek(0)

        await message.reply_document(
            document=output,
            filename=filename,
            caption=(
                "ናይ ዳግማዊት አክሱም ጌቴሴማኒ "
                "ኣባል መመዝገቢ - Student Register"
            ),
        )
        logger.info(
            (
                "Excel export completed: %s student records, "
                "%s photos embedded, %s photos unavailable"
            ),
            len(rows),
            embedded_count,
            failed_count,
        )
    except Exception:
        logger.exception("Unable to export Supabase student records")
        await message.reply_text(
            "Export failed. Please check the Supabase database connection."
        )
    finally:
        if workbook is not None:
            workbook.close()
        if output is not None:
            output.close()
        for photo_stream in photo_streams:
            photo_stream.close()


async def export_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await admin_only(update):
        return

    await send_export(update.effective_message)


# =========================================================
# ADMIN BROADCAST — ALL STUDENTS OR ONE STUDENT
# =========================================================

def get_broadcast_recipients(students):
    """Return unique Telegram chat IDs for registered students."""
    return sorted({
        str(student["chat_id"])
        for student in students
        if student.get("chat_id") is not None
        and str(student["chat_id"]).strip()
    })


async def broadcast_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await admin_only(update):
        return ConversationHandler.END

    query = " ".join(context.args).strip()

    if not query:
        try:
            students = read_students()
        except Exception:
            await update.effective_message.reply_text(
                "Unable to load student records."
            )
            return ConversationHandler.END

        recipients = get_broadcast_recipients(students)
        target_label = "ALL REGISTERED STUDENTS"
    else:
        try:
            matches = search_students(query)
        except Exception:
            logger.exception("Unable to find broadcast recipient")
            await update.effective_message.reply_text(
                "Unable to search students. Please try again."
            )
            return ConversationHandler.END

        if not matches:
            await update.effective_message.reply_text(
                "No matching student found."
            )
            return ConversationHandler.END

        if len(matches) > 1:
            await update.effective_message.reply_text(
                "Several students match that name.\n\n"
                "Please select the correct Student ID and run:\n"
                "/broadcast STUDENT_ID\n\n"
                + "\n".join(
                    f"ID: {student['id']} | Name: {student['name']}"
                    for student in matches
                )
            )
            return ConversationHandler.END

        student = matches[0]
        recipients = get_broadcast_recipients([student])
        target_label = f"{student['name']} (ID: {student['id']})"

    if not recipients:
        await update.effective_message.reply_text(
            "There are no registered students with saved Telegram chat IDs."
        )
        return ConversationHandler.END

    context.user_data.pop("broadcast_message", None)
    context.user_data["broadcast_recipients"] = recipients
    context.user_data["broadcast_target_label"] = target_label

    await update.effective_message.reply_text(
        "BROADCAST PREPARATION\n\n"
        f"Target: {target_label}\n"
        f"Recipients: {len(recipients)}\n\n"
        "Send the announcement text.\n"
        "The message will not be sent until you confirm it.\n\n"
        "Use /cancel to stop."
    )

    return BROADCAST_MESSAGE


async def receive_broadcast_message(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await admin_only(update):
        return ConversationHandler.END

    announcement = update.effective_message.text.strip()

    if not announcement:

        await update.effective_message.reply_text(
            "The announcement cannot be empty. Send the text."
        )

        return BROADCAST_MESSAGE

    if len(announcement) > 4000:

        await update.effective_message.reply_text(
            "Please keep the announcement under 4,000 characters."
        )

        return BROADCAST_MESSAGE

    context.user_data["broadcast_message"] = announcement

    recipients = context.user_data.get("broadcast_recipients", [])
    target_label = context.user_data.get(
        "broadcast_target_label",
        "selected students",
    )

    await update.effective_message.reply_text(
        "BROADCAST PREVIEW\n\n"
        f"Target: {target_label}\n\n"
        f"{announcement}\n\n"
        f"Recipients: {len(recipients)}\n\n"
        "Send YES to confirm and send it, or NO to cancel."
    )

    return BROADCAST_CONFIRM


async def confirm_broadcast(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await admin_only(update):
        return ConversationHandler.END

    answer = update.effective_message.text.strip().casefold()

    if answer in {"no", "n", "cancel"}:
        context.user_data.pop("broadcast_message", None)
        context.user_data.pop("broadcast_recipients", None)
        context.user_data.pop("broadcast_target_label", None)

        await update.effective_message.reply_text(
            "Broadcast cancelled. No messages were sent."
        )

        return ConversationHandler.END

    if answer not in {"yes", "y"}:

        await update.effective_message.reply_text(
            "Reply YES to send or NO to cancel."
        )

        return BROADCAST_CONFIRM

    announcement = context.user_data.get("broadcast_message")
    recipients = context.user_data.get("broadcast_recipients")
    target_label = context.user_data.get(
        "broadcast_target_label",
        "selected students",
    )

    if not announcement or not recipients:

        await update.effective_message.reply_text(
            "Broadcast expired. Start again with /broadcast."
        )

        context.user_data.pop("broadcast_message", None)
        context.user_data.pop("broadcast_recipients", None)
        context.user_data.pop("broadcast_target_label", None)
        return ConversationHandler.END

    await update.effective_message.reply_text(
        f"Sending announcement to {len(recipients)} chat(s)..."
    )

    sent = 0
    failed = 0

    for chat_id in recipients:

        try:

            await context.bot.send_message(
                chat_id=chat_id,
                text=(
                    "📢 Announcement from Gete Registration\n\n"
                    + announcement
                ),
            )

            sent += 1

            await asyncio.sleep(0.05)

        except RetryAfter as exc:

            try:
                delay = float(exc.retry_after) + 1
            except (TypeError, ValueError):
                delay = 2

            await asyncio.sleep(delay)

            try:

                await context.bot.send_message(
                    chat_id=chat_id,
                    text=(
                        "📢 Announcement from Gete Registration\n\n"
                        + announcement
                    ),
                )

                sent += 1

            except TelegramError:

                failed += 1

                logger.warning(
                    "Broadcast retry failed for chat ID %s",
                    chat_id,
                )

        except (Forbidden, TelegramError):

            failed += 1

            logger.warning(
                "Broadcast failed for chat ID %s",
                chat_id,
            )

        except Exception:

            failed += 1

            logger.exception(
                "Unexpected broadcast failure for chat ID %s",
                chat_id,
            )

    context.user_data.pop("broadcast_message", None)
    context.user_data.pop("broadcast_recipients", None)
    context.user_data.pop("broadcast_target_label", None)

    await update.effective_message.reply_text(
        "BROADCAST COMPLETE\n\n"
        f"Target: {target_label}\n"
        f"Successful: {sent}\n"
        f"Failed: {failed}\n"
        f"Total recipients: {len(recipients)}\n\n"
        "Students who blocked the bot may not receive messages."
    )

    logger.info(
        "Broadcast completed to %s: %s sent, %s failed",
        target_label,
        sent,
        failed,
    )

    return ConversationHandler.END


# =========================================================
# ADMIN MANUAL STUDENT REGISTRATION
# =========================================================

def clear_register_data(context):
    """Clear temporary manual-registration information."""

    for key in (
        "register_name",
        "register_phone",
        "register_address",
        "register_service_start_date",
        "register_date_of_birth",
        "register_service_department",
        "register_age_group",
        "register_student_class",
        "register_language",
    ):
        context.user_data.pop(key, None)


async def register_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    """Start manual registration from /register or the Admin Panel."""

    if not await admin_only(update):
        return ConversationHandler.END

    if update.callback_query:
        await update.callback_query.answer()

    clear_register_data(context)

    await update.effective_message.reply_text(
        "➕ REGISTER A STUDENT\n\n"
        "Enter the student's full name:"
    )

    return REGISTER_NAME


async def receive_register_name(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await admin_only(update):
        return ConversationHandler.END

    name = clean_text(update.effective_message.text)

    if not 2 <= len(name) <= 100:
        await update.effective_message.reply_text(
            "Enter a name between 2 and 100 characters."
        )
        return REGISTER_NAME

    context.user_data["register_name"] = name

    await update.effective_message.reply_text(
        "Enter the student's phone number:"
    )

    return REGISTER_PHONE


async def receive_register_phone(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await admin_only(update):
        return ConversationHandler.END

    phone = clean_text(update.effective_message.text)

    if not valid_phone(phone):
        await update.effective_message.reply_text(
            "Enter a valid phone number, e.g. +251912345678."
        )
        return REGISTER_PHONE

    context.user_data["register_phone"] = phone

    await update.effective_message.reply_text(
        "Enter the student's current address:"
    )

    return REGISTER_ADDRESS


async def receive_register_address(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await admin_only(update):
        return ConversationHandler.END

    address = clean_text(update.effective_message.text)

    if not 2 <= len(address) <= 200:
        await update.effective_message.reply_text(
            "Enter an address between 2 and 200 characters."
        )
        return REGISTER_ADDRESS

    context.user_data["register_address"] = address

    await update.effective_message.reply_text(
        "Enter the student's service start date in Ethiopian Calendar "
        "(DD/MM/YYYY E.C.).\n"
        "Example: 15/03/2018"
    )

    return REGISTER_SERVICE_START_DATE


async def receive_register_service_start_date(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await admin_only(update):
        return ConversationHandler.END

    try:
        service_start_date = parse_ethiopian_date(
            clean_text(update.effective_message.text)
        )
        today = datetime.now(
            ZoneInfo("Africa/Addis_Ababa")
        ).date()
        if service_start_date > today:
            raise ValueError
    except (TypeError, ValueError):
        await update.effective_message.reply_text(
            "Enter a valid service start date in DD/MM/YYYY Ethiopian Calendar format. "
            "Future dates are not allowed."
        )
        return REGISTER_SERVICE_START_DATE

    context.user_data["register_service_start_date"] = (
        service_start_date.isoformat()
    )

    await update.effective_message.reply_text(
        "Enter the student's date of birth in Ethiopian Calendar "
        "(DD/MM/YYYY E.C.).\n"
        "Example: 15/03/2018"
    )

    return REGISTER_DATE_OF_BIRTH


async def receive_register_date_of_birth(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await admin_only(update):
        return ConversationHandler.END

    try:
        date_of_birth = parse_ethiopian_date(
            clean_text(update.effective_message.text)
        )
        today = datetime.now(
            ZoneInfo("Africa/Addis_Ababa")
        ).date()
        if date_of_birth > today:
            raise ValueError
    except (TypeError, ValueError):
        await update.effective_message.reply_text(
            "Enter a valid date of birth in DD/MM/YYYY Ethiopian Calendar format. "
            "Future dates are not allowed."
        )
        return REGISTER_DATE_OF_BIRTH

    context.user_data["register_date_of_birth"] = (
        date_of_birth.isoformat()
    )

    department_options = ", ".join(DEPARTMENTS)
    await update.effective_message.reply_text(
        "Enter the student's service department(s), separated by commas:\n"
        f"{department_options}\n\n"
        "Type none if no department applies."
    )

    return REGISTER_SERVICE_DEPARTMENT


async def receive_register_service_department(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await admin_only(update):
        return ConversationHandler.END

    department_text = clean_text(update.effective_message.text)
    departments = (
        []
        if department_text.casefold() in {"", "none", "skip"}
        else normalize_departments(department_text.split(","))
    )
    invalid_departments = [
        department
        for department in departments
        if department not in DEPARTMENTS
    ]

    if invalid_departments:
        await update.effective_message.reply_text(
            "Select valid service departments separated by commas:\n"
            f"{', '.join(DEPARTMENTS)}\n\n"
            "Type none if no department applies."
        )
        return REGISTER_SERVICE_DEPARTMENT

    context.user_data["register_service_department"] = departments

    await update.effective_message.reply_text(
        "Enter the student's age group:\n"
        "ዓበይቲ — Adults\n"
        "ማእከለዎት — Youth"
    )

    return REGISTER_AGE_GROUP


async def receive_register_age_group(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await admin_only(update):
        return ConversationHandler.END

    age_group = clean_text(update.effective_message.text)
    if age_group not in AGE_GROUPS:
        await update.effective_message.reply_text(
            "Enter one of the listed age groups:\n"
            "ዓበይቲ — Adults\n"
            "ማእከለዎት — Youth"
        )
        return REGISTER_AGE_GROUP

    context.user_data["register_age_group"] = age_group

    class_options = "\n".join(
        f"{index}. {student_class}"
        for index, student_class in enumerate(
            STUDENT_CLASSES,
            start=1,
        )
    )

    await update.effective_message.reply_text(
        "Select the student's class (ዓመት):\n\n"
        f"{class_options}\n\n"
        "Enter a number from 1 to 5 or the exact class name."
    )

    return REGISTER_STUDENT_CLASS


async def receive_register_student_class(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await admin_only(update):
        return ConversationHandler.END

    class_input = clean_text(update.effective_message.text)

    if class_input.isdigit():
        class_index = int(class_input) - 1

        if 0 <= class_index < len(STUDENT_CLASSES):
            student_class = STUDENT_CLASSES[class_index]
        else:
            student_class = None
    else:
        student_class = next(
            (
                option
                for option in STUDENT_CLASSES
                if option.casefold() == class_input.casefold()
            ),
            None,
        )

    if not student_class:
        class_options = "\n".join(
            f"{index}. {option}"
            for index, option in enumerate(
                STUDENT_CLASSES,
                start=1,
            )
        )

        await update.effective_message.reply_text(
            "Invalid class. Please select one of these:\n\n"
            f"{class_options}\n\n"
            "Enter a number from 1 to 5 or the exact class name."
        )

        return REGISTER_STUDENT_CLASS

    context.user_data["register_student_class"] = student_class

    await update.effective_message.reply_text(
        "Enter the student's language code:\n"
        "en — English\n"
        "am — Amharic\n"
        "ti — Tigrinya"
    )

    return REGISTER_LANGUAGE


async def receive_register_language(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await admin_only(update):
        return ConversationHandler.END

    language_options = {
        "en": "en",
        "english": "en",
        "am": "am",
        "amharic": "am",
        "ti": "ti",
        "tigrinya": "ti",
    }

    language_input = update.effective_message.text.strip().casefold()

    # Default to Tigrinya when the admin presses Enter
    language = language_options.get(language_input) if language_input else "ti"

    if not language:
        await update.effective_message.reply_text(
            "Invalid language. Enter en, am, or ti.\n"
            "Press Enter for Tigrinya."
        )
        return REGISTER_LANGUAGE

    context.user_data["register_language"] = language

    student_data = {
        "full_name": context.user_data.get("register_name"),
        "phone_number": context.user_data.get("register_phone"),
        "current_address": context.user_data.get("register_address"),
        "registration_date": datetime.now(
            ZoneInfo("Africa/Addis_Ababa")
        ).isoformat(),
        "service_start_date": context.user_data.get(
            "register_service_start_date"
        ),
        "service_department": context.user_data.get(
            "register_service_department"
        ) or None,
        "date_of_birth": context.user_data.get(
            "register_date_of_birth"
        ),
        "age_group": context.user_data.get("register_age_group"),
        "student_class": context.user_data.get(
            "register_student_class"
        ),
        "telegram_user_id": None,
        "telegram_chat_id": None,
        "telegram_username": "",
        "profile_photo": None,
        "language": language,
    }

    if not all(
        (
            student_data["full_name"],
            student_data["phone_number"],
            student_data["current_address"],
            student_data["service_start_date"],
            student_data["date_of_birth"],
            student_data["age_group"],
            student_data["student_class"],
        )
    ):
        clear_register_data(context)
        await update.effective_message.reply_text(
            "Registration details expired. Start again with /register."
        )
        return ConversationHandler.END

    try:
        student = create_student(student_data)
    except Exception:
        logger.exception("Unable to manually register student")
        clear_register_data(context)
        await update.effective_message.reply_text(
            "Student registration failed. Please check the database connection."
        )
        return ConversationHandler.END

    clear_register_data(context)

    await update.effective_message.reply_text(
     "Student registered successfully.\n\n"
        f"Student ID: {student.get('formatted_student_id') or student['id']}\n"
        f"Name: {student['name']}"
    )

    return ConversationHandler.END


# =========================================================
# CANCEL COMMAND
# =========================================================

async def cancel(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await admin_only(update):
        return ConversationHandler.END

    for key in (
        "edit_student_id",
        "edit_field",
        "register_name",
        "register_phone",
        "register_address",
        "register_service_start_date",
        "register_date_of_birth",
        "register_service_department",
        "register_age_group",
        "register_student_class",
        "register_language",
        "delete_student_id",
        "delete_student_name",
        "broadcast_message",
        "broadcast_recipients",
        "broadcast_target_label",
    ):
        context.user_data.pop(key, None)

    await update.effective_message.reply_text(
        "Operation cancelled."
    )

    return ConversationHandler.END


# =========================================================
# ADMIN HELP
# =========================================================

async def help_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await admin_only(update):
        return

    await update.effective_message.reply_text(
        "GETE ADMIN COMMANDS\n\n"
        "/start — Open the Mini App and admin panel\n"
        "/admin — Open admin controls\n"
        "/students — List students\n"
        "/search NAME_OR_ID — Search students\n"
        "/edit NAME_OR_ID — Edit student information\n"
        "/delete NAME_OR_ID — Delete after confirmation\n"
        "/export — Download Excel\n"
        "/broadcast — Message all registered students\n"
        "/broadcast NAME_OR_ID — Message one student\n"
        "/cancel — Cancel current operation"
    )


# =========================================================
# ERROR HANDLER
# =========================================================

async def error_handler(
    update: object,
    context: ContextTypes.DEFAULT_TYPE,
):
    logger.error(
        "An error occurred while processing an update.",
        exc_info=context.error,
    )


# =========================================================
# MAIN APPLICATION
# =========================================================

def main():
    application = (
        Application.builder()
        .token(BOT_TOKEN)
        .build()
    )

    # -----------------------------------------------------
    # PRIVATE CHAT GUARD
    # -----------------------------------------------------

    application.add_handler(
        TypeHandler(Update, private_chat_only),
        group=-1,
    )

    # -----------------------------------------------------
    # ADMIN EDIT CONVERSATION
    # -----------------------------------------------------

    edit_handler = ConversationHandler(
        entry_points=[
            CommandHandler("edit", edit_command),
        ],
        states={
            EDIT_FIELD: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    receive_edit_field,
                ),
            ],
            EDIT_VALUE: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    receive_edit_value,
                ),
            ],
        },
        fallbacks=[
            CommandHandler("cancel", cancel),
        ],
        allow_reentry=True,
        per_user=True,
        per_chat=True,
    )

    # -----------------------------------------------------
    # ADMIN BROADCAST CONVERSATION
    # -----------------------------------------------------

    broadcast_handler = ConversationHandler(
        entry_points=[
            CommandHandler("broadcast", broadcast_command),
        ],
        states={
            BROADCAST_MESSAGE: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    receive_broadcast_message,
                ),
            ],
            BROADCAST_CONFIRM: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    confirm_broadcast,
                ),
            ],
        },
        fallbacks=[
            CommandHandler("cancel", cancel),
        ],
        allow_reentry=True,
        per_user=True,
        per_chat=True,
    )

    # -----------------------------------------------------
    # ADMIN DELETE CONVERSATION
    # -----------------------------------------------------

    delete_handler = ConversationHandler(
        entry_points=[
            CommandHandler("delete", delete_command),
        ],
        states={
            DELETE_CONFIRM: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    confirm_delete,
                ),
            ],
        },
        fallbacks=[
            CommandHandler("cancel", cancel),
        ],
        allow_reentry=True,
        per_user=True,
        per_chat=True,
    )

    # -----------------------------------------------------
    # ADMIN MANUAL REGISTRATION CONVERSATION
    # -----------------------------------------------------

    register_handler = ConversationHandler(
        entry_points=[
            CommandHandler("register", register_command),
            CallbackQueryHandler(
                register_command,
                pattern=r"^admin:register$",
            ),
        ],
        states={
            REGISTER_NAME: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    receive_register_name,
                ),
            ],
            REGISTER_PHONE: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    receive_register_phone,
                ),
            ],
            REGISTER_ADDRESS: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    receive_register_address,
                ),
            ],
            REGISTER_SERVICE_START_DATE: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    receive_register_service_start_date,
                ),
            ],
            REGISTER_DATE_OF_BIRTH: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    receive_register_date_of_birth,
                ),
            ],
            REGISTER_SERVICE_DEPARTMENT: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    receive_register_service_department,
                ),
            ],
            REGISTER_AGE_GROUP: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    receive_register_age_group,
                ),
            ],
            REGISTER_STUDENT_CLASS: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    receive_register_student_class,
                ),
            ],
            REGISTER_LANGUAGE: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    receive_register_language,
                ),
            ],
        },
        fallbacks=[
            CommandHandler("cancel", cancel),
        ],
        allow_reentry=True,
        per_user=True,
        per_chat=True,
    )

    # Register conversations first so they can process admin replies.
    application.add_handler(edit_handler, group=0)
    application.add_handler(broadcast_handler, group=0)
    application.add_handler(delete_handler, group=0)
    application.add_handler(register_handler, group=0)

    # -----------------------------------------------------
    # GENERAL COMMANDS
    # -----------------------------------------------------

    application.add_handler(
        CommandHandler("start", start),
        group=1,
    )

    application.add_handler(
        CommandHandler("admin", admin_command),
        group=1,
    )

    application.add_handler(
        CommandHandler("help", help_command),
        group=1,
    )

    application.add_handler(
        CommandHandler("students", students_command),
        group=1,
    )

    application.add_handler(
        CommandHandler("search", search_command),
        group=1,
    )

    application.add_handler(
        CommandHandler("export", export_command),
        group=1,
    )

    # -----------------------------------------------------
    # ADMIN INLINE BUTTONS
    # -----------------------------------------------------

    application.add_handler(
        CallbackQueryHandler(
            admin_menu_callback,
            pattern=r"^admin:(menu|students|export|broadcast|search|edit)$",
        ),
        group=1,
    )

    # -----------------------------------------------------
    # ERROR HANDLER
    # -----------------------------------------------------

    application.add_error_handler(error_handler)

    # -----------------------------------------------------
    # STARTUP INFORMATION
    # -----------------------------------------------------

    print("=" * 55)
    print("GETE REGISTRATION BOT")
    print("Mode: REACT MINI APP + ADMIN CONTROLS")
    print("Student database: Supabase")
    print("Student photos: Supabase Storage (Mini App registration)")
    print(f"Configured administrators: {len(ADMIN_IDS)}")
    print("Student Telegram registration: Disabled")
    print("React Mini App: Enabled")
    print("Admin student management: Enabled")
    print("Admin search/edit/delete: Enabled")
    print("Excel export: Enabled")
    print("Admin broadcast: Enabled")
    print("Private chat only: Enabled")
    print("Status: Running")
    print("=" * 55)

    application.run_polling()


# =========================================================
# ENTRY POINT
# =========================================================

if __name__ == "__main__":
    main()
