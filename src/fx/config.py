import os

from dotenv import load_dotenv

load_dotenv()


def api_token() -> str:
    token = os.getenv("FX_API_TOKEN")
    if not token:
        raise RuntimeError("FX_API_TOKEN is not set")
    return token
