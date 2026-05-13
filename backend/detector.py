from datetime import datetime, timedelta
from models import db, Log, BlockedIP
from config import Config


def is_ip_blocked(ip: str, domain_id: int) -> bool:
    """Return True if the IP is currently blocked for that domain."""
    cutoff = datetime.utcnow() - timedelta(seconds=Config.BF_BLOCK_DURATION)
    block = (BlockedIP.query
             .filter_by(ip=ip, domain_id=domain_id, active=True)
             .filter(BlockedIP.timestamp >= cutoff)
             .first())
    if block:
        return True

    # Auto-deactivate stale blocks
    stale = (BlockedIP.query
             .filter_by(ip=ip, domain_id=domain_id, active=True)
             .filter(BlockedIP.timestamp < cutoff)
             .all())
    for s in stale:
        s.active = False
    if stale:
        db.session.commit()
    return False


def record_attempt(ip: str, username: str, status: str, domain_id: int) -> str:
    """Store the attempt and run detection. Returns 'ALLOW' or 'BLOCK'."""
    # Already blocked?
    if is_ip_blocked(ip, domain_id):
        log = Log(ip=ip, username=username, status="failed", domain_id=domain_id)
        db.session.add(log)
        db.session.commit()
        return "BLOCK"

    # Persist this attempt
    log = Log(ip=ip, username=username, status=status, domain_id=domain_id)
    db.session.add(log)
    db.session.commit()

    if status != "failed":
        return "ALLOW"

    # Count failures in the window
    window_start = datetime.utcnow() - timedelta(seconds=Config.BF_WINDOW_SECONDS)
    fails = (Log.query
             .filter_by(ip=ip, domain_id=domain_id, status="failed")
             .filter(Log.timestamp >= window_start)
             .count())

    if fails >= Config.BF_MAX_FAILS:
        block = BlockedIP(ip=ip, domain_id=domain_id, active=True)
        db.session.add(block)
        db.session.commit()
        return "BLOCK"

    return "ALLOW"


def unblock_ip(ip: str, domain_id: int) -> int:
    rows = BlockedIP.query.filter_by(ip=ip, domain_id=domain_id, active=True).all()
    for r in rows:
        r.active = False
    db.session.commit()
    return len(rows)
