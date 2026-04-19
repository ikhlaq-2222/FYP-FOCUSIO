import os, uuid
from flask import Blueprint, request, jsonify, session, current_app
from app.extensions import db
from app.models import User, Task, Note, File, AILog, Notification, TaskAssignment
from app.utils.decorators import login_required
from app.utils.helpers import uid, allowed_img, check_deadlines

users_bp = Blueprint("users", __name__)

def _user_dict(u):
    return {
        "user_id": u.id, "username": u.username, "email": u.email,
        "first_name": u.first_name or "", "last_name": u.last_name or "",
        "phone": u.phone or "", "address": u.address or "",
        "city": u.city or "", "country": u.country or "",
        "date_of_birth": u.date_of_birth or "", "gender": u.gender or "",
        "occupation": u.occupation or "", "bio": u.bio or "",
        "dark_mode": u.dark_mode, "avatar_url": u.avatar_url or "",
        "google_linked": bool(u.google_id),
        "created_at": u.created_at.strftime("%Y-%m-%d")
    }

@users_bp.route("/api/me")
def me():
    if "user_id" not in session:
        return jsonify({"logged_in": False})
    user = User.query.get(session["user_id"])
    if not user:
        session.clear()
        return jsonify({"logged_in": False})
    return jsonify({**_user_dict(user), "logged_in": True})

@users_bp.route("/api/preferences", methods=["PUT"])
@login_required
def update_preferences():
    d    = request.get_json() or {}
    user = User.query.get(uid())
    fields = ["dark_mode","first_name","last_name","phone","address","city","country",
              "date_of_birth","gender","occupation","bio"]
    for f in fields:
        if f in d:
            val = d[f]
            if isinstance(val, str): val = val.strip()
            setattr(user, f, val)
    db.session.commit()
    return jsonify({"message": "Profile saved successfully", **_user_dict(user)})

@users_bp.route("/api/upload-avatar", methods=["POST"])
@login_required
def upload_avatar():
    if "avatar" not in request.files:
        return jsonify({"error": "No file provided"}), 400
    f = request.files["avatar"]
    if not f.filename or not allowed_img(f.filename):
        return jsonify({"error": "Invalid image. Use PNG, JPG, GIF or WebP."}), 400
    ext    = f.filename.rsplit(".",1)[1].lower()
    fname  = f"avatar_{uid()}_{uuid.uuid4().hex[:8]}.{ext}"
    path   = os.path.join(current_app.config["UPLOAD_FOLDER"], "avatars", fname)
    f.save(path)
    user = User.query.get(uid())
    if user.avatar_url and user.avatar_url.startswith("/uploads/avatars/"):
        old = user.avatar_url.lstrip("/")
        if os.path.exists(old):
            try: os.remove(old)
            except: pass
    user.avatar_url = f"/uploads/avatars/{fname}"
    db.session.commit()
    return jsonify({"message": "Avatar updated", "url": user.avatar_url})

@users_bp.route("/api/dashboard")
@login_required
def dashboard():
    from datetime import datetime, timedelta
    u = uid()
    total   = Task.query.filter_by(user_id=u).count()
    pending = Task.query.filter_by(user_id=u, status="pending").count()
    done    = Task.query.filter_by(user_id=u, status="completed").count()
    inprog  = Task.query.filter_by(user_id=u, status="in_progress").count()
    notes   = Note.query.filter_by(user_id=u).count()
    files   = File.query.filter_by(user_id=u).count()
    ai_uses = AILog.query.filter_by(user_id=u).count()
    high    = Task.query.filter_by(user_id=u, priority="high").count()
    medium  = Task.query.filter_by(user_id=u, priority="medium").count()
    low     = Task.query.filter_by(user_id=u, priority="low").count()
    unread  = Notification.query.filter_by(user_id=u, read=False).count()
    collab  = TaskAssignment.query.filter_by(assigned_to=u).count()

    recent_tasks = Task.query.filter_by(user_id=u).order_by(Task.created_at.desc()).limit(6).all()
    recent_notes = Note.query.filter_by(user_id=u).order_by(Note.updated_at.desc()).limit(5).all()

    try: check_deadlines(u)
    except: pass

    today     = datetime.utcnow().date()
    two_days  = today + timedelta(days=2)
    all_tasks = Task.query.filter(Task.user_id==u, Task.status!="completed",
                                   Task.due_date!="", Task.due_date.isnot(None)).all()
    deadline_tasks = []
    for t in all_tasks:
        try:
            due = datetime.strptime(t.due_date, "%Y-%m-%d").date()
            if today <= due <= two_days:
                deadline_tasks.append({"id":t.id,"title":t.title,"due_date":t.due_date,
                                       "priority":t.priority,"status":t.status})
        except: pass

    return jsonify({
        "stats": {
            "total_tasks":total,"pending":pending,"completed":done,"in_progress":inprog,
            "notes":notes,"files":files,"ai_uses":ai_uses,"high":high,"medium":medium,"low":low,
            "unread_notifications":unread,"collaborative_tasks":collab
        },
        "recent_tasks": [{"id":t.id,"title":t.title,"priority":t.priority,
                           "status":t.status,"due_date":t.due_date or ""} for t in recent_tasks],
        "recent_notes": [{"id":n.id,"title":n.title,"category":n.category} for n in recent_notes],
        "deadline_tasks": deadline_tasks
    })

@users_bp.route("/api/users/search")
@login_required
def search_users():
    q = request.args.get("q","").strip()
    if len(q) < 2: return jsonify([])
    users = User.query.filter(User.username.ilike(f"%{q}%"), User.id != uid()).limit(10).all()
    return jsonify([{"id":u.id,"username":u.username} for u in users])

@users_bp.route("/api/notifications")
@login_required
def get_notifications():
    try: check_deadlines(uid())
    except: pass
    notifs = Notification.query.filter_by(user_id=uid()).order_by(Notification.created_at.desc()).limit(40).all()
    return jsonify([{"id":n.id,"title":n.title,"message":n.message,"type":n.type,"read":n.read,
                     "created_at":n.created_at.strftime("%Y-%m-%d %H:%M")} for n in notifs])

@users_bp.route("/api/notifications/<int:nid>/read", methods=["PUT"])
@login_required
def read_notif(nid):
    n = Notification.query.filter_by(id=nid, user_id=uid()).first()
    if n: n.read = True; db.session.commit()
    return jsonify({"message": "ok"})

@users_bp.route("/api/notifications/read-all", methods=["PUT"])
@login_required
def read_all_notifs():
    Notification.query.filter_by(user_id=uid(), read=False).update({"read": True})
    db.session.commit()
    return jsonify({"message": "ok"})

@users_bp.route("/api/notifications/<int:nid>", methods=["DELETE"])
@login_required
def delete_notif(nid):
    n = Notification.query.filter_by(id=nid, user_id=uid()).first()
    if n: db.session.delete(n); db.session.commit()
    return jsonify({"message": "ok"})
