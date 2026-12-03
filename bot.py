
import os
import re
import shutil
import logging
import asyncio
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from openpyxl import Workbook, load_workbook
from openpyxl.drawing.image import Image as ExcelImage
from openpyxl.utils import get_column_letter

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

DATA_DIR = Path(
    os.getenv("DATA_DIR", str(BASE_DIR))
).expanduser().resolve()

DATA_DIR.mkdir(parents=True, exist_ok=True)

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


# ---------------------------------------------------------
# FILE CONFIGURATION
# ---------------------------------------------------------

EXCEL_FILE = DATA_DIR / "students.xlsx"
PHOTO_DIR = DATA_DIR / "student_photos"


BASE_HEADERS = [
    "Student ID",
    "Full Name",
    "Phone Number",
    "Current Address",
    "Registration Date",
]

TELEGRAM_HEADERS = [
    "Telegram User ID",
    "Telegram Chat ID",
    "Telegram Username",
    "Profile Photo",
    "Language",
]

HEADERS = BASE_HEADERS + TELEGRAM_HEADERS


# ---------------------------------------------------------
# CONVERSATION STATES
# ---------------------------------------------------------

EDIT_FIELD, EDIT_VALUE, BROADCAST_MESSAGE, BROADCAST_CONFIRM = range(4)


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


# =========================================================
# EXCEL HELPERS
# =========================================================

def header_map(sheet):
    result = {}

    for column in range(1, sheet.max_column + 1):
        value = sheet.cell(1, column).value

        if value is not None:
            result[str(value).strip()] = column

    return result


def ensure_excel():
    """
    Create the workbook if missing.
    Add missing Telegram columns without deleting existing records.
    """

    if not EXCEL_FILE.exists():

        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Students"

        sheet.append(HEADERS)
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions

        workbook.save(EXCEL_FILE)
        workbook.close()

        logger.info("Created Excel workbook.")

        return

    workbook = load_workbook(EXCEL_FILE)

    try:
        if "Students" in workbook.sheetnames:
            sheet = workbook["Students"]
        else:
            sheet = workbook.active
            sheet.title = "Students"

        if sheet.cell(1, 1).value is None:

            for column, header in enumerate(BASE_HEADERS, start=1):
                sheet.cell(1, column, header)

        elif str(sheet.cell(1, 1).value).strip() != "Student ID":

            raise RuntimeError(
                "Unexpected Excel headers. Back up and inspect students.xlsx."
            )

        mapping = header_map(sheet)

        for header in BASE_HEADERS:
            if header not in mapping:
                raise RuntimeError(
                    f"Required Excel header is missing: {header}"
                )

        changed = False

        for header in TELEGRAM_HEADERS:
            if header not in mapping:
                column = sheet.max_column + 1
                sheet.cell(1, column, header)
                changed = True

        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions

        if changed:
            workbook.save(EXCEL_FILE)

    finally:
        workbook.close()


def as_int(value):
    try:
        return int(value)

    except (TypeError, ValueError):
        try:
            return int(float(value))

        except (TypeError, ValueError):
            return None


def read_students():
    ensure_excel()

    workbook = load_workbook(
        EXCEL_FILE,
        read_only=True,
        data_only=True,
    )

    try:
        sheet = workbook["Students"]
        mapping = header_map(sheet)

        students = []

        for row_number in range(2, sheet.max_row + 1):

            student_id = as_int(
                sheet.cell(
                    row_number,
                    mapping["Student ID"],
                ).value
            )

            if student_id is None:
                continue

            def cell(header):
                column = mapping.get(header)

                return (
                    sheet.cell(row_number, column).value
                    if column else None
                )

            language = str(
                cell("Language") or "ti"
            ).lower()

            if language not in {"en", "am", "ti"}:
                language = "ti"

            photo_record = cell("Profile Photo")

            students.append({
                "id": student_id,
                "name": str(cell("Full Name") or ""),
                "phone": str(cell("Phone Number") or ""),
                "address": str(cell("Current Address") or ""),
                "date": str(cell("Registration Date") or ""),
                "telegram_user_id": as_int(
                    cell("Telegram User ID")
                ),
                "chat_id": as_int(
                    cell("Telegram Chat ID")
                ),
                "telegram_username": str(
                    cell("Telegram Username") or "Not set"
                ),
                "photo_status": (
                    "Embedded in Excel"
                    if photo_record == "Embedded in Excel"
                    else "Photo path saved"
                    if photo_record
                    else "No photo"
                ),
                "language": language,
            })

        return students

    finally:
        workbook.close()


def get_student(student_id):
    return next(
        (
            student
            for student in read_students()
            if student["id"] == student_id
        ),
        None,
    )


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
        "/edit ID — Edit student details\n"
        "/delete ID — Delete a student\n"
        "/export — Download Excel workbook\n"
        "/broadcast — Send an announcement\n",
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
            "/edit ID\n"
            "/delete ID\n"
            "/export\n"
            "/broadcast",
            reply_markup=admin_menu_keyboard(),
        )

    elif action == "students":
        await send_students(query.message)

    elif action == "export":
        await send_export(query.message)

    elif action == "broadcast":
        await query.message.reply_text(
            "To prepare an announcement, send:\n\n"
            "/broadcast\n\n"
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
            "/edit STUDENT_ID\n\n"
            "Delete a student using:\n"
            "/delete STUDENT_ID"
        )


# =========================================================
# STUDENT LIST
# =========================================================

def format_student_admin(student):
    return (
        f"ID: {student['id']}\n"
        f"Name: {student['name']}\n"
        f"Phone: {student['phone']}\n"
        f"Address: {student['address']}\n"
        f"Telegram: {student['telegram_username']}\n"
        f"Language: {student['language']}\n"
        f"Photo: {student['photo_status']}\n"
        f"Registered: {student['date']}\n"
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

    query = " ".join(context.args).strip().casefold()

    if not query:
        await update.effective_message.reply_text(
            "Enter a search term.\n\n"
            "Example:\n/search Mekelle"
        )
        return

    matches = []

    for student in read_students():

        searchable = (
            f"{student['id']} "
            f"{student['name']} "
            f"{student['phone']} "
            f"{student['address']} "
            f"{student['date']} "
            f"{student['telegram_username']} "
            f"{student['language']}"
        ).casefold()

        if query in searchable:
            matches.append(student)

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
    columns = {
        "name": "Full Name",
        "phone": "Phone Number",
        "address": "Current Address",
    }

    if field not in columns:
        return False

    ensure_excel()

    workbook = load_workbook(EXCEL_FILE)

    try:
        sheet = workbook["Students"]
        mapping = header_map(sheet)

        for row_number in range(2, sheet.max_row + 1):

            current_id = as_int(
                sheet.cell(
                    row_number,
                    mapping["Student ID"],
                ).value
            )

            if current_id == student_id:

                sheet.cell(
                    row_number,
                    mapping[columns[field]],
                    value,
                )

                workbook.save(EXCEL_FILE)

                return True

        return False

    finally:
        workbook.close()


async def edit_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await admin_only(update):
        return ConversationHandler.END

    if not context.args or not context.args[0].isdigit():

        await update.effective_message.reply_text(
            "Usage:\n/edit STUDENT_ID\n\n"
            "Example:\n/edit 1"
        )

        return ConversationHandler.END

    student_id = int(context.args[0])

    student = get_student(student_id)

    if not student:
        await update.effective_message.reply_text(
            "Student ID not found."
        )
        return ConversationHandler.END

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
            "Edit session expired. Start again with /edit ID."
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
            "Close students.xlsx in Excel, then try again."
        )

        return ConversationHandler.END

    except Exception:

        logger.exception("Unable to update student")

        await update.effective_message.reply_text(
            "The update failed. Please check the Excel file."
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
# DELETE STUDENT
# =========================================================

def remove_student(student_id):
    ensure_excel()

    workbook = load_workbook(EXCEL_FILE)

    try:
        sheet = workbook["Students"]
        mapping = header_map(sheet)

        target_row = None

        for row_number in range(2, sheet.max_row + 1):

            current_id = as_int(
                sheet.cell(
                    row_number,
                    mapping["Student ID"],
                ).value
            )

            if current_id == student_id:
                target_row = row_number
                break

        if target_row is None:
            return False

        # Preserve other images and adjust their row positions.
        remaining_images = []

        for image in sheet._images:

            origin = getattr(image.anchor, "_from", None)

            if origin is None:
                remaining_images.append(image)
                continue

            image_row = origin.row + 1

            if image_row == target_row:
                continue

            if image_row > target_row:
                origin.row -= 1

            remaining_images.append(image)

        sheet._images = remaining_images

        sheet.delete_rows(target_row, 1)
        sheet.auto_filter.ref = sheet.dimensions

        workbook.save(EXCEL_FILE)

        return True

    finally:
        workbook.close()


async def delete_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await admin_only(update):
        return

    if not context.args or not context.args[0].isdigit():

        await update.effective_message.reply_text(
            "Usage:\n/delete STUDENT_ID\n\n"
            "Example:\n/delete 1"
        )

        return

    student_id = int(context.args[0])

    student = get_student(student_id)

    if not student:

        await update.effective_message.reply_text(
            "Student ID not found."
        )

        return

    try:
        deleted = remove_student(student_id)

    except PermissionError:

        await update.effective_message.reply_text(
            "Close students.xlsx in Excel, then try again."
        )

        return

    except Exception:

        logger.exception("Unable to delete student")

        await update.effective_message.reply_text(
            "The deletion failed. Please check the Excel file."
        )

        return

    await update.effective_message.reply_text(
        f"Student {student_id} ({student['name']}) was deleted."
        if deleted
        else "Student ID not found."
    )


# =========================================================
# EXPORT EXCEL
# =========================================================

async def send_export(message):
    backup = BASE_DIR / (
        "students_export_"
        + datetime.now().strftime("%Y%m%d_%H%M%S")
        + ".xlsx"
    )

    try:
        ensure_excel()

        shutil.copy2(EXCEL_FILE, backup)

        with backup.open("rb") as file:

            await message.reply_document(
                document=file,
                filename=backup.name,
                caption=(
                    "ናይ ዳግማዊት አክሱም ጌቴሴማኒ "
                    "ኣባል መመዝገቢ - Student Register"
                ),
            )

    except Exception:

        logger.exception("Unable to export Excel workbook")

        await message.reply_text(
            "Export failed. Check that students.xlsx exists "
            "and is not locked."
        )

    finally:

        if backup.exists():
            backup.unlink()


async def export_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await admin_only(update):
        return

    await send_export(update.effective_message)


# =========================================================
# ADMIN BROADCAST
# =========================================================

async def broadcast_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not await admin_only(update):
        return ConversationHandler.END

    students = read_students()

    recipients = sorted({
        student["chat_id"]
        for student in students
        if student.get("chat_id") is not None
    })

    if not recipients:

        await update.effective_message.reply_text(
            "There are no registered students with saved Telegram chat IDs."
        )

        return ConversationHandler.END

    context.user_data.pop("broadcast_message", None)

    context.user_data["broadcast_recipient_count"] = len(recipients)

    await update.effective_message.reply_text(
        "BROADCAST PREPARATION\n\n"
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

    recipients = context.user_data.get(
        "broadcast_recipient_count",
        0,
    )

    await update.effective_message.reply_text(
        "BROADCAST PREVIEW\n\n"
        f"{announcement}\n\n"
        f"Recipients: {recipients}\n\n"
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
        context.user_data.pop("broadcast_recipient_count", None)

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

    if not announcement:

        await update.effective_message.reply_text(
            "Broadcast expired. Start again with /broadcast."
        )

        return ConversationHandler.END

    recipients = sorted({
        student["chat_id"]
        for student in read_students()
        if student.get("chat_id") is not None
    })

    if not recipients:

        await update.effective_message.reply_text(
            "No saved student chat IDs were found."
        )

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
    context.user_data.pop("broadcast_recipient_count", None)

    await update.effective_message.reply_text(
        "BROADCAST COMPLETE\n\n"
        f"Successful: {sent}\n"
        f"Failed: {failed}\n"
        f"Total recipients: {len(recipients)}\n\n"
        "Students who blocked the bot may not receive messages."
    )

    logger.info(
        "Broadcast completed: %s sent, %s failed",
        sent,
        failed,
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
        "broadcast_message",
        "broadcast_recipient_count",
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
        "/search WORD — Search students\n"
        "/edit ID — Edit student information\n"
        "/delete ID — Delete student\n"
        "/export — Download Excel\n"
        "/broadcast — Send announcement\n"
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

    ensure_excel()
    PHOTO_DIR.mkdir(parents=True, exist_ok=True)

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

    # Register conversations first so they can process admin replies.
    application.add_handler(edit_handler, group=0)
    application.add_handler(broadcast_handler, group=0)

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
        CommandHandler("delete", delete_command),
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
    print(f"Excel: {EXCEL_FILE}")
    print(f"Photos: {PHOTO_DIR}")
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
