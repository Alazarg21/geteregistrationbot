
import hashlib
import hmac
import json
import os
import time

from pathlib import Path
from urllib.parse import parse_qsl

from dotenv import load_dotenv
from fastapi import HTTPException


PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()


def get_admin_ids() -> set[str]:
    """Read administrator Telegram IDs without exposing them."""

    value = os.getenv("ADMIN_IDS", "").strip()

    if not value:
        value = os.getenv("ADMIN_ID", "").strip()

    return {
        item.strip()
        for item in value.replace(";", ",").replace(" ", ",").split(",")
        if item.strip()
    }


def validate_telegram_init_data(init_data: str) -> dict:
    """Validate Telegram Mini App initData using the bot token."""

    if not BOT_TOKEN:
        raise HTTPException(
            status_code=500,
            detail="Bot authentication is not configured.",
        )

    if not init_data:
        raise HTTPException(
            status_code=401,
            detail="Telegram authentication data is missing.",
        )

    try:
        parsed_items = parse_qsl(
            init_data,
            keep_blank_values=True,
            strict_parsing=True,
        )

        data = dict(parsed_items)

        # Duplicate fields could make validation ambiguous.
        if len(data) != len(parsed_items):
            raise ValueError("Duplicate fields")

        received_hash = data.pop("hash", None)

        if not received_hash:
            raise ValueError("Missing hash")

        # Telegram's Web App HMAC validation procedure.
        data_check_string = "\n".join(
            f"{key}={value}"
            for key, value in sorted(data.items())
        )

        secret_key = hmac.new(
            key=b"WebAppData",
            msg=BOT_TOKEN.encode("utf-8"),
            digestmod=hashlib.sha256,
        ).digest()

        calculated_hash = hmac.new(
            key=secret_key,
            msg=data_check_string.encode("utf-8"),
            digestmod=hashlib.sha256,
        ).hexdigest()

        if not hmac.compare_digest(calculated_hash, received_hash):
            raise ValueError("Invalid signature")

        # Check that the authentication data is recent.
        auth_date = int(data.get("auth_date", "0"))
        current_time = int(time.time())

        if auth_date <= 0:
            raise ValueError("Invalid authentication date")

        if auth_date > current_time + 30:
            raise ValueError("Authentication date is in the future")

        if current_time - auth_date > 86400:
            raise ValueError("Authentication data has expired")

        # Read the Telegram user information.
        user_json = data.get("user")

        if not user_json:
            raise ValueError("Missing Telegram user")

        user = json.loads(user_json)

        if not isinstance(user, dict) or not user.get("id"):
            raise ValueError("Invalid Telegram user")

        telegram_id = str(user["id"])

        return {
            "id": telegram_id,
            "first_name": user.get("first_name", ""),
            "last_name": user.get("last_name", ""),
            "username": user.get("username"),
            "language_code": user.get("language_code"),
            "is_admin": telegram_id in get_admin_ids(),
        }

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=401,
            detail="Telegram authentication failed. Open the Mini App again through Telegram.",
        )
