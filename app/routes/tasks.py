from flask import Blueprint, request, jsonify, make_response
from datetime import datetime, timedelta
import hashlib
from app.extensions import db
from app.models import Task, TaskAssignment, User
from app.utils.decorators import login_required
from app.utils.helpers import uid, notify

tasks_bp = Blueprint("tasks", __name__)

@tasks_bp.route("/api/tasks", methods=["GET"])
@login_required
def get_tasks():
    u        = uid()
    status   = request.args.get("status","all")
    priority = request.args.get("priority","all")
    category = request.args.get("category","all")
    search   = request.args.get("search","").lower()

    q = Task.query.filter_by(user_id=u)
    if status   != "all": q = q.filter_by(status=status)
    if priority != "all": q = q.filter_by(priority=priority)
    if category != "all": q = q.filter_by(category=category)
    if search:
        q = q.filter(Task.title.ilike(f"%{search}%") | Task.description.ilike(f"%{search}%"))

    own = q.order_by(Task.created_at.desc()).all()

    collab = []
    for a in TaskAssignment.query.filter_by(assigned_to=u).all():
        t = Task.query.get(a.task_id)
        if t and (status=="all" or t.status==status) and (priority=="all" or t.priority==priority):
            owner = User.query.get(t.user_id)
            collab.append({
                "id":t.id,"title":t.title,"description":t.description,
                "priority":t.priority,"status":t.status,"due_date":t.due_date or "",
                "category":t.category,"tags":t.tags or "",
                "created_at":t.created_at.strftime("%Y-%m-%d"),
                "updated_at":t.updated_at.strftime("%Y-%m-%d"),
                "is_collaborative":True, "owner": owner.username if owner else "?"
            })

    result = [{
        "id":t.id,"title":t.title,"description":t.description,
        "priority":t.priority,"status":t.status,"due_date":t.due_date or "",
        "category":t.category,"tags":t.tags or "",
        "created_at":t.created_at.strftime("%Y-%m-%d"),
        "updated_at":t.updated_at.strftime("%Y-%m-%d"),
        "is_collaborative":t.is_collaborative,"owner":"you"
    } for t in own] + collab

    return jsonify(result)

@tasks_bp.route("/api/tasks", methods=["POST"])
@login_required
def create_task():
    d = request.get_json() or {}
    if not d.get("title","").strip():
        return jsonify({"error": "Task title is required"}), 400
    task = Task(
        user_id=uid(), title=d["title"].strip(),
        description=d.get("description",""),
        priority=d.get("priority","medium"),
        status=d.get("status","pending"),
        category=d.get("category","general"),
        due_date=d.get("due_date",""),
        tags=d.get("tags","")
    )
    db.session.add(task)
    db.session.commit()
    if task.priority == "high":
        notify(uid(), "High Priority Task ⚠️", f"'{task.title}' marked as high priority.", "warning")
    if task.due_date:
        try:
            due = datetime.strptime(task.due_date, "%Y-%m-%d").date()
            days = (due - datetime.utcnow().date()).days
            if 0 <= days <= 2:
                notify(uid(), f"⏰ Deadline Soon: {task.title[:40]}",
                       f"Due {'today' if days==0 else f'in {days} day(s)'}!", "error")
        except: pass
    return jsonify({"message": "Task created", "id": task.id}), 201

@tasks_bp.route("/api/tasks/<int:tid>", methods=["PUT"])
@login_required
def update_task(tid):
    task = Task.query.filter_by(id=tid, user_id=uid()).first()
    if not task: return jsonify({"error": "Task not found"}), 404
    d          = request.get_json() or {}
    old_status = task.status
    for field in ["title","description","priority","status","category","due_date","tags","is_collaborative"]:
        if field in d: setattr(task, field, d[field])
    task.updated_at = datetime.utcnow()
    db.session.commit()
    if old_status != "completed" and task.status == "completed":
        notify(uid(), "Task Completed! 🏆", f"Great job finishing '{task.title}'!", "success")
        for a in TaskAssignment.query.filter_by(task_id=tid).all():
            if a.assigned_to != uid():
                notify(a.assigned_to, "Assigned Task Completed!", f"'{task.title}' was marked complete.", "success")
    return jsonify({"message": "Task updated"})

@tasks_bp.route("/api/tasks/<int:tid>", methods=["DELETE"])
@login_required
def delete_task(tid):
    task = Task.query.filter_by(id=tid, user_id=uid()).first()
    if not task: return jsonify({"error": "Task not found"}), 404
    TaskAssignment.query.filter_by(task_id=tid).delete()
    db.session.delete(task)
    db.session.commit()
    return jsonify({"message": "Task deleted"})

@tasks_bp.route("/api/tasks/<int:tid>/assign", methods=["POST"])
@login_required
def assign_task(tid):
    task = Task.query.filter_by(id=tid, user_id=uid()).first()
    if not task: return jsonify({"error": "Task not found or not yours"}), 404
    d      = request.get_json() or {}
    target = User.query.filter_by(username=d.get("username","").strip()).first()
    if not target: return jsonify({"error": f"User not found"}), 404
    if target.id == uid(): return jsonify({"error": "Cannot assign to yourself"}), 400
    if TaskAssignment.query.filter_by(task_id=tid, assigned_to=target.id).first():
        return jsonify({"error": "Already assigned"}), 400
    task.is_collaborative = True
    db.session.add(TaskAssignment(task_id=tid, assigned_to=target.id, assigned_by=uid()))
    me = User.query.get(uid())
    notify(target.id, "New Task Assigned 📋", f"'{task.title}' assigned by {me.username}.", "info")
    db.session.commit()
    return jsonify({"message": f"Assigned to {target.username}"})

@tasks_bp.route("/api/tasks/<int:tid>/assignees")
@login_required
def get_assignees(tid):
    task = Task.query.filter_by(id=tid, user_id=uid()).first()
    if not task: return jsonify({"error": "Not found"}), 404
    result = []
    for a in TaskAssignment.query.filter_by(task_id=tid).all():
        u = User.query.get(a.assigned_to)
        result.append({"user_id":a.assigned_to, "username":u.username if u else "?",
                        "assigned_at":a.created_at.strftime("%Y-%m-%d")})
    return jsonify(result)

@tasks_bp.route("/api/tasks/<int:tid>/unassign/<int:user_id>", methods=["DELETE"])
@login_required
def unassign(tid, user_id):
    task = Task.query.filter_by(id=tid, user_id=uid()).first()
    if not task: return jsonify({"error": "Not found"}), 404
    a = TaskAssignment.query.filter_by(task_id=tid, assigned_to=user_id).first()
    if a: db.session.delete(a)
    if not TaskAssignment.query.filter_by(task_id=tid).count(): task.is_collaborative = False
    db.session.commit()
    return jsonify({"message": "Removed"})

@tasks_bp.route("/api/tasks/reminders")
@login_required
def get_reminders():
    u     = uid()
    today = datetime.utcnow().date()
    groups = {"overdue":[], "due_today":[], "due_soon":[]}

    tasks = Task.query.filter(Task.user_id==u, Task.status!="completed",
                               Task.due_date!="", Task.due_date.isnot(None)).all()
    for a in TaskAssignment.query.filter_by(assigned_to=u).all():
        t = Task.query.get(a.task_id)
        if t and t.status != "completed" and t.due_date and t not in tasks:
            tasks.append(t)

    for t in tasks:
        try:
            due  = datetime.strptime(t.due_date, "%Y-%m-%d").date()
            days = (due - today).days
            entry = {"id":t.id,"title":t.title,"priority":t.priority,
                     "due_date":t.due_date,"days_left":days,"is_mine":t.user_id==u,
                     "category":t.category}
            if days < 0:
                entry["label"] = f"Overdue by {abs(days)} day{'s' if abs(days)>1 else ''}"
                groups["overdue"].append(entry)
            elif days == 0:
                entry["label"] = "Due Today!"
                groups["due_today"].append(entry)
            elif days <= 3:
                entry["label"] = f"Due in {days} day{'s' if days>1 else ''}"
                groups["due_soon"].append(entry)
        except: pass

    db.session.commit()
    return jsonify(groups)

def generate_cal_token(user):
    return f"{user.id}-{hashlib.md5(user.password_hash.encode()).hexdigest()[:10]}"

@tasks_bp.route("/api/tasks/calendar_url")
@login_required
def get_calendar_url():
    user = User.query.get(uid())
    if not user: return jsonify({"error": "User not found"}), 404
    token = generate_cal_token(user)
    # Return the full URL for live sync
    url = request.host_url.rstrip("/") + f"/api/calendar/feed/{token}.ics"
    return jsonify({"url": url})

@tasks_bp.route("/api/calendar/feed/<string:token>.ics")
def calendar_feed(token):
    try:
        user_id_str, hash_str = token.split("-", 1)
        user = User.query.get(int(user_id_str))
        if not user or generate_cal_token(user) != token:
            return "Unauthorized", 401
    except Exception:
        return "Invalid token format", 400

    tasks = Task.query.filter_by(user_id=user.id).filter(Task.due_date != "", Task.due_date.isnot(None)).all()
    
    ics_lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Focusio//Task Management System//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:Focusio Tasks"
    ]
    
    for t in tasks:
        try:
            due = datetime.strptime(t.due_date, "%Y-%m-%d")
            end = due + timedelta(days=1)
            
            status = "COMPLETED" if t.status == "completed" else "NEEDS-ACTION"
            
            ics_lines.extend([
                "BEGIN:VEVENT",
                f"UID:task-{t.id}@focusio",
                f"DTSTAMP:{datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')}",
                f"DTSTART;VALUE=DATE:{due.strftime('%Y%m%d')}",
                f"DTEND;VALUE=DATE:{end.strftime('%Y%m%d')}",
                f"SUMMARY:{t.title}",
                f"DESCRIPTION:{t.description or 'No description'} (Priority: {t.priority})",
                f"STATUS:{status}",
                "END:VEVENT"
            ])
        except Exception:
            continue
            
    ics_lines.append("END:VCALENDAR")
    ics_content = "\r\n".join(ics_lines) + "\r\n"
    
    response = make_response(ics_content)
    # Remove Content-Disposition attachment so it acts as a live feed instead of a file download
    response.headers["Content-Type"] = "text/calendar; charset=utf-8"
    return response
