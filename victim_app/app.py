import logging
import os

from flask import Flask, request, jsonify
from werkzeug.exceptions import HTTPException

import config

LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
os.makedirs(LOG_DIR, exist_ok=True)
logging.basicConfig(
    filename=os.path.join(LOG_DIR, "app.log"),
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

app = Flask(__name__)

USERS = {
    1: {"name": "Asha", "email": "asha@example.com"},
    2: {"name": "Ravi"},  # no email on file
}


@app.route("/")
def home():
    return jsonify(status="ok")


@app.route("/health")
def health():
    # Simulates a database connection check
    if config.DB_PORT != 5432:
        raise ConnectionError(f"Cannot connect to database on port {config.DB_PORT}")
    return jsonify(status="healthy")


@app.route("/divide")
def divide():
    a = float(request.args.get("a", 1))
    b = float(request.args.get("b", 1))
    # BUG 1: no check for b == 0
    return jsonify(result=a / b)


@app.route("/user/<int:user_id>")
def get_user(user_id):
    user = USERS.get(user_id)
    if user is None:
        return jsonify(error="not found"), 404
    # BUG 2: crashes if the user has no email
    return jsonify(name=user["name"], email=user["email"])


@app.errorhandler(Exception)
def handle_error(e):
    # Normal web errors (like 404) are not crashes, so let them through
    if isinstance(e, HTTPException):
        return e
    logging.exception("Unhandled error on %s", request.path)
    return jsonify(error="internal server error"), 500


if __name__ == "__main__":
    # Port 5001 because Macs often use 5000 for AirPlay
    app.run(port=5001)