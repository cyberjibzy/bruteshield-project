from datetime import datetime, timedelta
from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from sqlalchemy import func
from models import db, User, Domain, APIKey, Log, BlockedIP
from detector import unblock_ip

dash_bp = Blueprint("dashboard", __name__, url_prefix="/dashboard")


def _admin_required():
    return current_user.is_authenticated and current_user.is_admin()


# ---------- Domains ----------

@dash_bp.route("/domains", methods=["GET"])
@login_required
def list_domains():
    domains = Domain.query.filter_by(user_id=current_user.id).all()
    return jsonify([
        {"id": d.id, "name": d.name, "api_key": d.api_key.key if d.api_key else None}
        for d in domains
    ])


@dash_bp.route("/domains", methods=["POST"])
@login_required
def create_domain():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "name required"}), 400
    domain = Domain(name=name, user_id=current_user.id)
    db.session.add(domain)
    db.session.flush()
    api_key = APIKey(key=APIKey.generate(), domain_id=domain.id)
    db.session.add(api_key)
    db.session.commit()
    return jsonify({"id": domain.id, "name": domain.name, "api_key": api_key.key})


@dash_bp.route("/domains/<int:domain_id>", methods=["DELETE"])
@login_required
def delete_domain(domain_id):
    d = Domain.query.get_or_404(domain_id)
    if d.user_id != current_user.id and not current_user.is_admin():
        return jsonify({"error": "forbidden"}), 403
    db.session.delete(d)
    db.session.commit()
    return jsonify({"message": "deleted"})


# ---------- Stats ----------

def _user_domain_ids():
    if current_user.is_admin():
        return [d.id for d in Domain.query.all()]
    return [d.id for d in Domain.query.filter_by(user_id=current_user.id).all()]


@dash_bp.route("/stats", methods=["GET"])
@login_required
def stats():
    domain_ids = _user_domain_ids()
    if not domain_ids:
        return jsonify({"total": 0, "failed": 0, "success": 0, "blocked": 0, "timeline": []})

    total = Log.query.filter(Log.domain_id.in_(domain_ids)).count()
    failed = Log.query.filter(Log.domain_id.in_(domain_ids), Log.status == "failed").count()
    success = Log.query.filter(Log.domain_id.in_(domain_ids), Log.status == "success").count()
    blocked = BlockedIP.query.filter(BlockedIP.domain_id.in_(domain_ids), BlockedIP.active == True).count()

    # Timeline: last 24 hours grouped per hour
    since = datetime.utcnow() - timedelta(hours=24)
    rows = (db.session.query(
                func.strftime("%Y-%m-%d %H:00", Log.timestamp).label("hour"),
                Log.status,
                func.count(Log.id))
            .filter(Log.domain_id.in_(domain_ids), Log.timestamp >= since)
            .group_by("hour", Log.status)
            .all())
    timeline_map = {}
    for hour, status, count in rows:
        bucket = timeline_map.setdefault(hour, {"hour": hour, "failed": 0, "success": 0})
        bucket[status] = count
    timeline = sorted(timeline_map.values(), key=lambda x: x["hour"])

    return jsonify({"total": total, "failed": failed, "success": success,
                    "blocked": blocked, "timeline": timeline})


@dash_bp.route("/logs", methods=["GET"])
@login_required
def logs():
    domain_ids = _user_domain_ids()
    limit = min(int(request.args.get("limit", 100)), 500)
    rows = (Log.query
            .filter(Log.domain_id.in_(domain_ids))
            .order_by(Log.timestamp.desc())
            .limit(limit).all())
    return jsonify([{
        "id": r.id, "ip": r.ip, "username": r.username, "status": r.status,
        "timestamp": r.timestamp.isoformat(), "domain_id": r.domain_id
    } for r in rows])


@dash_bp.route("/blocked", methods=["GET"])
@login_required
def blocked():
    domain_ids = _user_domain_ids()
    rows = (BlockedIP.query
            .filter(BlockedIP.domain_id.in_(domain_ids), BlockedIP.active == True)
            .order_by(BlockedIP.timestamp.desc()).all())
    return jsonify([{
        "id": r.id, "ip": r.ip, "domain_id": r.domain_id,
        "timestamp": r.timestamp.isoformat()
    } for r in rows])


@dash_bp.route("/unblock", methods=["POST"])
@login_required
def unblock():
    data = request.get_json(silent=True) or {}
    ip = data.get("ip"); domain_id = data.get("domain_id")
    if not ip or not domain_id:
        return jsonify({"error": "ip and domain_id required"}), 400
    d = Domain.query.get_or_404(domain_id)
    if d.user_id != current_user.id and not current_user.is_admin():
        return jsonify({"error": "forbidden"}), 403
    n = unblock_ip(ip, domain_id)
    return jsonify({"unblocked": n})


# ---------- Admin ----------

@dash_bp.route("/admin/users", methods=["GET"])
@login_required
def admin_users():
    if not _admin_required():
        return jsonify({"error": "admin only"}), 403
    return jsonify([{
        "id": u.id, "email": u.email, "role": u.role,
        "domains": len(u.domains),
        "created_at": u.created_at.isoformat()
    } for u in User.query.all()])


@dash_bp.route("/admin/domains", methods=["GET"])
@login_required
def admin_domains():
    if not _admin_required():
        return jsonify({"error": "admin only"}), 403
    return jsonify([{
        "id": d.id, "name": d.name, "user_id": d.user_id,
        "owner": d.owner.email,
        "api_key": d.api_key.key if d.api_key else None
    } for d in Domain.query.all()])
