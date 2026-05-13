import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "change-this-in-production-please")
    SQLALCHEMY_DATABASE_URI = "sqlite:///" + os.path.join(BASE_DIR, "bruteforce.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Brute-force detection rules
    BF_WINDOW_SECONDS = 60      # time window
    BF_MAX_FAILS = 5            # max failed attempts in window before block
    BF_BLOCK_DURATION = 600     # seconds an IP stays blocked (10 minutes)
