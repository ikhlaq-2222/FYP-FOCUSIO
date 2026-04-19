from functools import wraps
from flask import session, jsonify
from datetime import datetime
from config import Config

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return jsonify({"error": "Authentication required. Please log in."}), 401
        return f(*args, **kwargs)
    return decorated

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("admin"):
            return jsonify({"error": "Admin access required"}), 403
        last = session.get("admin_last_active")
        if last:
            elapsed = (datetime.utcnow() - datetime.fromisoformat(last)).total_seconds()
            if elapsed > Config.ADMIN_TIMEOUT * 60:
                session.clear()
                return jsonify({"error": "Admin session expired", "expired": True}), 401
        session["admin_last_active"] = datetime.utcnow().isoformat()
        return f(*args, **kwargs)
    return decorated
