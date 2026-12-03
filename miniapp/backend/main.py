
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from openpyxl import load_workbook

from auth import validate_telegram_init_data


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(
    os.getenv("DATA_DIR", str(PROJECT_ROOT))
).expanduser().resolve()
EXCEL_FILE = DATA_DIR / "students.xlsx"

app = FastAPI(
    title="Gete Registration Mini App API",
    description="Backend API for the Gete Telegram Registration Mini App",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def home():
    return {
        "message": "Gete Registration API",
        "status": "running",
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "service": "Gete Registration API",
    }


@app.get("/api/workbook/status")
def workbook_status():

    if not EXCEL_FILE.exists():
        raise HTTPException(
            status_code=500,
            detail="Student workbook was not found.",
        )

    try:
        workbook = load_workbook(EXCEL_FILE, data_only=True)

        if "Students" not in workbook.sheetnames:
            workbook.close()
            raise HTTPException(
                status_code=500,
                detail="Students worksheet was not found.",
            )

        worksheet = workbook["Students"]

        headers = [
            cell.value
            for cell in worksheet[1]
            if cell.value is not None
        ]

        result = {
            "workbook": EXCEL_FILE.name,
            "worksheet": worksheet.title,
            "status": "connected",
            "student_count": max(0, worksheet.max_row - 1),
            "column_count": len(headers),
            "headers": headers,
            "embedded_image_count": len(worksheet._images),
        }

        workbook.close()
        return result

    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Could not read workbook: {type(error).__name__}",
        )


@app.post("/api/auth/telegram")
def telegram_login(
    init_data: str = Header(
        default="",
        alias="X-Telegram-Init-Data",
    ),
):
    """
    Authenticate a Mini App user using Telegram's signed initData.
    """

    user = validate_telegram_init_data(init_data)

    return {
        "authenticated": True,
        "user": user,
    }
