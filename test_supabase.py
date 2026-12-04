import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv(".env", override=True)

url = os.getenv("SUPABASE_URL")
key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")

if not url or not key:
    raise RuntimeError("Supabase environment variables are missing.")

try:
    supabase = create_client(url, key)

    result = (
        supabase
        .table("students")
        .select("student_id")
        .limit(1)
        .execute()
    )

    print("SUPABASE CONNECTION: SUCCESS")
    print("Students table: ACCESSIBLE")
    print("Existing records returned:", len(result.data))

except Exception as error:
    print("SUPABASE CONNECTION: FAILED")
    print("Error type:", type(error).__name__)
    print("Error:", str(error))
