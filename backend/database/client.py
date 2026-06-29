import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import HTTPException
from supabase import Client, create_client
 
env_path = Path(r"C:\Users\DELL\Desktop\ai project\ai-agent-platform\backend\.env")
load_dotenv(dotenv_path=env_path, override=True)

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

print(f"[DB] URL: {SUPABASE_URL}")
print(f"[DB] KEY loaded: {bool(SUPABASE_KEY)}")

supabase: Client | None = None

if SUPABASE_URL and SUPABASE_KEY:
    try:
        supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
        print("[DB] Client created OK")
    except Exception as e:
        print(f"[DB] Init failed: {e}")


def get_client() -> Client:
    if supabase is None:
        raise HTTPException(status_code=503, detail="Database not available")
    return supabase


async def test_connection() -> bool:
    try:
        get_client().table("agent_runs").select("id").limit(1).execute()
        print("[DB] Connection test passed")
        return True
    except Exception as e:
        print(f"[DB] Test failed: {e}")
        return False
