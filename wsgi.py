import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# Default production URL for generated links unless overridden by Apache env vars.
os.environ.setdefault("APP_BASE_URL", "https://cachelens.siliconpulse.net")
# Keep DB path absolute when Apache starts from a different working directory.
os.environ.setdefault("DATABASE_URL", "sqlite:////var/www/cachelens/data/cachelens.db")

from app import app as application

