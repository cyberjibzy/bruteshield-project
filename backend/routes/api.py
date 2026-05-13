from flask import Blueprint, request, jsonify
from models import db, APIKey
from detector import record_attempt

api_bp = Blueprint("api", __name__, url_prefix="/api")


def _client_ip(req) -> str:
    fwd = req.headers.get("X-Forwarded-For")
    if fwd:
        return fwd.split(",")[0].strip()
    return req.remote_addr or "0.0.0.0"


@api_bp.route("/login_attempt", methods=["POST"])
def login_attempt():
    """
    External integration endpoint.

    Headers: X-API-Key: <key>
    Body JSON: { "username": "...", "status": "success|failed", "ip": "optional" }

    Returns: { "action": "ALLOW" } or { "action": "BLOCK" }
    """
    api_key = request.headers.get("X-API-Key") or request.args.get("api_key")
    if not api_key:
        return jsonify({"error": "missing API key"}), 401

    key_row = APIKey.query.filter_by(key=api_key).first()
    if not key_row:
        return jsonify({"error": "invalid API key"}), 401

    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()[:255]
    status = (data.get("status") or "failed").lower()
    if status not in ("success", "failed"):
        status = "failed"
    ip = (data.get("ip") or _client_ip(request))[:64]

    action = record_attempt(ip=ip, username=username, status=status, domain_id=key_row.domain_id)
    return jsonify({"action": action})
