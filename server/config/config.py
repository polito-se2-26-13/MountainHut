import os
import secrets
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

BASEURL = "/api/"
    #f"sqlite:///{Path(__file__).parent / 'mountainHut.sqlite'}"
ORIGIN = [
    "http://localhost:3000",
    "http://localhost:5173",
]
# route keys
URL_AUTH = "auth"
URL_RESERVATION = "reservations"
URL_SLOT  = "slots"
URL_USER="users"
URL_IMAGE="images"
URL_MENU="menus"

ROUTES = {
    "AUTH": BASEURL + URL_AUTH,
    "RESERVATION": BASEURL + URL_RESERVATION,
    "SLOT":  BASEURL + URL_SLOT,
    "USER":BASEURL+URL_USER,
    "IMAGE":BASEURL+URL_IMAGE,
    "MENU":BASEURL+URL_MENU,
}

# JWT Configuration
TOKEN_LIFESPAN_HOURS = 24
# JWT For forget password
TOKEN_LIFESPAN_HOURS_FORGOT = 24
# from server/.env and never in the code, since anyone who knows it can sign a login for any account;
# without it a random key is made at every start, so the logins end when the server restarts
SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_hex(32)
ALGORITHM = "HS256"
# address of the site in the links of the emails: the one of Docker, unless server/.env gives another (http://localhost:5173 with Vite)
FRONTEND_URL = os.getenv("FRONTEND_URL") or "http://localhost:3000"
# size max image:
MAX_IMAGE_SIZE = 5 * 1024 * 1024  # 5 MB
#size for lecture image
CHUNK_SIZE = 1024 * 1024  # 1 MB
#max pixel image
MAX_IMAGE_PIXELS = 25_000_000
#path for image
UPLOAD_DIR = Path.cwd() / "uploads" / "images"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)