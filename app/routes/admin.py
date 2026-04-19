import io, csv, secrets
from datetime import datetime, timedelta
from flask import Blueprint, request, jsonify, session, make_response
from werkzeug.security import check_password_hash, generate_password_hash
from app.extensions import db
from app.models import AdminAccount, AdminLog, User, Task, Note, File, AILog, FAQ, ChatMessage, Notification, PasswordReset, TaskAssignment
from app.utils.decorators import admin_required, login_required
from app.utils.helpers import log_admin, notify, uid
from config import Config

admin_bp = Blueprint("admin", __name__)

@admin_bp.route("/api/admin/login", methods=["POST"])
def admin_login():
    d     = request.get_json() or {}
    ip    = request.remote_addr
    admin = AdminAccount.query.filter_by(username="admin").first()
    if not admin: return jsonify({"error": "Admin not configured"}), 500

    if admin.locked_until and datetime.utcnow() < admin.locked_until:
        mins = int((admin.locked_until - datetime.utcnow()).total_seconds() // 60) + 1
        return jsonify({"error": f"Locked. Try again in {mins} minute(s)."}), 429

    if d.get("username") != "admin" or not check_password_hash(admin.password_hash, d.get("password","")):
        admin.failed_attempts += 1
        if admin.failed_attempts >= Config.MAX_ATTEMPTS:
            admin.locked_until = datetime.utcnow() + timedelta(minutes=Config.LOCKOUT_MINS)
        db.session.add(AdminLog(action="AdminLoginFail", detail=f"Attempt #{admin.failed_attempts}", ip_address=ip))
        db.session.commit()
        if admin.locked_until: return jsonify({"error": f"Too many failures. Locked {Config.LOCKOUT_MINS} mins."}), 429
        return jsonify({"error": f"Invalid credentials. {Config.MAX_ATTEMPTS-admin.failed_attempts} attempt(s) left."}), 401

    admin.failed_attempts = 0; admin.locked_until = None
    admin.last_login = datetime.utcnow(); admin.last_login_ip = ip
    admin.session_token = secrets.token_hex(32)
    db.session.add(AdminLog(action="AdminLogin", detail=f"from {ip}", ip_address=ip))
    db.session.commit()
    session["admin"] = True
    session["admin_last_active"] = datetime.utcnow().isoformat()
    session["admin_session_token"] = admin.session_token
    return jsonify({"message": "Admin logged in",
                    "last_login": admin.last_login.strftime("%Y-%m-%d %H:%M")})

@admin_bp.route("/api/admin/logout", methods=["POST"])
def admin_logout():
    db.session.add(AdminLog(action="AdminLogout", ip_address=request.remote_addr))
    db.session.commit()
    session.pop("admin", None); session.pop("admin_last_active", None)
    return jsonify({"message": "ok"})

@admin_bp.route("/api/admin/stats")
@admin_required
def admin_stats():
    users   = User.query.all()
    logs    = AdminLog.query.order_by(AdminLog.created_at.desc()).limit(50).all()
    ai_logs = AILog.query.order_by(AILog.created_at.desc()).limit(30).all()
    return jsonify({
        "summary": {
            "total_users":  User.query.count(),
            "total_tasks":  Task.query.count(),
            "total_notes":  Note.query.count(),
            "total_files":  File.query.count(),
            "total_ai":     AILog.query.count(),
            "total_faqs":   FAQ.query.count(),
            "google_users": User.query.filter(User.google_id.isnot(None)).count()
        },
        "users": [{
            "id":u.id,"username":u.username,"email":u.email,
            "first_name":u.first_name or "","last_name":u.last_name or "",
            "google":bool(u.google_id),
            "tasks":Task.query.filter_by(user_id=u.id).count(),
            "notes":Note.query.filter_by(user_id=u.id).count(),
            "files":File.query.filter_by(user_id=u.id).count(),
            "ai_uses":AILog.query.filter_by(user_id=u.id).count(),
            "joined":u.created_at.strftime("%Y-%m-%d")
        } for u in users],
        "logs": [{"action":l.action,"detail":l.detail,"ip":l.ip_address or "—",
                  "time":l.created_at.strftime("%Y-%m-%d %H:%M")} for l in logs],
        "ai_logs": [{"feature":a.feature,"user_id":a.user_id,"prompt":a.prompt[:60],
                     "provider":a.provider,"time":a.created_at.strftime("%Y-%m-%d %H:%M")} for a in ai_logs]
    })

@admin_bp.route("/api/admin/delete-user/<int:user_id>", methods=["DELETE"])
@admin_required
def admin_delete_user(user_id):
    user = User.query.get(user_id)
    if not user: return jsonify({"error": "User not found"}), 404

    username = user.username
    for task in Task.query.filter_by(user_id=user_id).all():
        TaskAssignment.query.filter_by(task_id=task.id).delete()

    TaskAssignment.query.filter(
        (TaskAssignment.assigned_to==user_id)|(TaskAssignment.assigned_by==user_id)
    ).delete(synchronize_session=False)

    for model in [Task, Note, File, AILog, ChatMessage, Notification, PasswordReset]:
        model.query.filter_by(user_id=user_id).delete()

    db.session.delete(user)
    db.session.commit()
    log_admin("DeleteUser", f"Admin erased account: {username} (ID: {user_id})")
    return jsonify({"message": f"Account '{username}' permanently erased", "erased": True})

@admin_bp.route("/api/admin/notify", methods=["POST"])
@admin_required
def admin_notify():
    d       = request.get_json() or {}
    user_id = d.get("user_id")
    title   = d.get("title","").strip()
    message = d.get("message","").strip()
    ntype   = d.get("type","info")
    if not title or not message: return jsonify({"error": "Title and message required"}), 400
    if user_id == "all":
        users = User.query.all()
        for u in users: notify(u.id, title, message, ntype)
        log_admin("NotifyAll", f"'{title}'")
        return jsonify({"message": f"Sent to {len(users)} users"})
    user = User.query.get(int(user_id))
    if not user: return jsonify({"error": "User not found"}), 404
    notify(user.id, title, message, ntype)
    log_admin("NotifyUser", f"To: {user.username}")
    return jsonify({"message": f"Sent to {user.username}"})

@admin_bp.route("/api/admin/change-password", methods=["POST"])
@admin_required
def admin_change_user_pw():
    d    = request.get_json() or {}
    user = User.query.get(d.get("user_id"))
    if not user: return jsonify({"error": "User not found"}), 404
    newpw = d.get("new_password","")
    if len(newpw) < 6: return jsonify({"error": "Min 6 characters"}), 400
    user.password_hash = generate_password_hash(newpw)
    notify(user.id, "Password Changed by Admin 🔐", "An administrator reset your password.", "warning")
    db.session.commit()
    log_admin("AdminChangePw", f"User: {user.username}")
    return jsonify({"message": f"Password changed for {user.username}"})

@admin_bp.route("/api/admin/security-status")
@admin_required
def admin_security():
    admin = AdminAccount.query.filter_by(username="admin").first()
    last  = session.get("admin_last_active")
    secs  = None
    if last:
        elapsed = (datetime.utcnow() - datetime.fromisoformat(last)).total_seconds()
        secs    = max(0, int(Config.ADMIN_TIMEOUT*60 - elapsed))
    return jsonify({
        "last_login": admin.last_login.strftime("%Y-%m-%d %H:%M") if admin and admin.last_login else "Never",
        "last_login_ip": admin.last_login_ip if admin else "",
        "failed_attempts": admin.failed_attempts if admin else 0,
        "is_locked": bool(admin and admin.locked_until and datetime.utcnow() < admin.locked_until),
        "session_timeout_minutes": Config.ADMIN_TIMEOUT,
        "session_expires_in_sec": secs
    })

@admin_bp.route("/api/admin/change-admin-password", methods=["POST"])
@admin_required
def admin_change_own_pw():
    d     = request.get_json() or {}
    admin = AdminAccount.query.filter_by(username="admin").first()
    if not check_password_hash(admin.password_hash, d.get("old_password","")):
        return jsonify({"error": "Current password incorrect"}), 400
    newpw   = d.get("new_password","")
    confirm = d.get("confirm_password","")
    if len(newpw) < 8: return jsonify({"error": "Min 8 characters"}), 400
    if newpw != confirm: return jsonify({"error": "Passwords do not match"}), 400
    admin.password_hash = generate_password_hash(newpw)
    admin.session_token = secrets.token_hex(32)
    session["admin_session_token"] = admin.session_token
    db.session.commit()
    log_admin("AdminChangedOwnPw")
    return jsonify({"message": "Admin password changed"})

@admin_bp.route("/api/admin/export/csv")
@admin_required
def export_csv():
    out = io.StringIO()
    w   = csv.writer(out)
    w.writerow(["=== FOCUSIO SYSTEM REPORT ===", f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}"])
    w.writerow([])
    w.writerow(["=== USERS ==="])
    w.writerow(["ID","Username","First Name","Last Name","Email","Phone","Google","Tasks","Notes","Files","AI Uses","Joined"])
    for u in User.query.all():
        w.writerow([u.id,u.username,u.first_name or "",u.last_name or "",u.email,u.phone or "",
                    bool(u.google_id),Task.query.filter_by(user_id=u.id).count(),
                    Note.query.filter_by(user_id=u.id).count(),
                    File.query.filter_by(user_id=u.id).count(),
                    AILog.query.filter_by(user_id=u.id).count(),
                    u.created_at.strftime("%Y-%m-%d")])
    w.writerow([])
    w.writerow(["=== TASKS ==="])
    w.writerow(["ID","Owner","Title","Priority","Status","Category","Due","Created"])
    for t in Task.query.all():
        u = User.query.get(t.user_id)
        w.writerow([t.id,u.username if u else "?",t.title,t.priority,t.status,
                    t.category,t.due_date or "",t.created_at.strftime("%Y-%m-%d")])
    out.seek(0)
    resp = make_response(out.getvalue())
    resp.headers["Content-Disposition"] = f"attachment; filename=focusio_report_{datetime.now().strftime('%Y%m%d')}.csv"
    resp.headers["Content-Type"] = "text/csv"
    log_admin("ExportCSV")
    return resp

@admin_bp.route("/api/admin/export/pdf")
@admin_required
def export_pdf():
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib import colors
        from reportlab.lib.units import cm
        from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer,
                                        Table, TableStyle, HRFlowable, PageBreak)
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
        from io import BytesIO
        import html
        def esc(txt): return html.escape(str(txt or ""))

        buf = BytesIO()
        doc = SimpleDocTemplate(
            buf, pagesize=A4,
            rightMargin=1.8*cm, leftMargin=1.8*cm,
            topMargin=2*cm, bottomMargin=2*cm
        )

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle('CustomTitle', parent=styles['Title'],
            fontSize=22, textColor=colors.HexColor('#1E3A5F'),
            spaceAfter=4, fontName='Helvetica-Bold')
        sub_style = ParagraphStyle('SubTitle', parent=styles['Normal'],
            fontSize=10, textColor=colors.HexColor('#64748B'), spaceAfter=2)
        section_style = ParagraphStyle('Section', parent=styles['Heading1'],
            fontSize=13, textColor=colors.HexColor('#1E40AF'),
            spaceBefore=16, spaceAfter=8, fontName='Helvetica-Bold',
            borderPad=4)
        body_style = ParagraphStyle('Body', parent=styles['Normal'],
            fontSize=9, textColor=colors.HexColor('#374151'),
            leading=14, spaceAfter=4)
        cell_style = ParagraphStyle('Cell', parent=styles['Normal'],
            fontSize=8, textColor=colors.HexColor('#1F2937'), leading=11)

        now_str = datetime.now().strftime("%B %d, %Y at %H:%M")
        story = []

        story.append(Paragraph("⚡ Focusio", title_style))
        story.append(Paragraph("AI-Powered Productivity Management System", sub_style))
        story.append(Paragraph(f"System Report · Generated {now_str}", sub_style))
        story.append(HRFlowable(width="100%", thickness=2,
                                color=colors.HexColor('#3B82F6'), spaceAfter=14))

        total_users  = User.query.count()
        total_tasks  = Task.query.count()
        done_tasks   = Task.query.filter_by(status="completed").count()
        total_notes  = Note.query.count()
        total_files  = File.query.count()
        total_ai     = AILog.query.count()
        google_users = User.query.filter(User.google_id.isnot(None)).count()
        rate = round(done_tasks / total_tasks * 100) if total_tasks else 0

        story.append(Paragraph("📊 System Overview", section_style))
        summary_data = [
            ["Metric", "Count", "Metric", "Count"],
            ["Total Users", str(total_users), "Google Users", str(google_users)],
            ["Total Tasks", str(total_tasks), "Completed Tasks", f"{done_tasks} ({rate}%)"],
            ["Total Notes", str(total_notes), "Files Uploaded", str(total_files)],
            ["AI Interactions", str(total_ai), "Active Features", "7"],
        ]
        col_w = [4.8*cm, 2.8*cm, 4.8*cm, 2.8*cm]
        t = Table(summary_data, colWidths=col_w)
        t.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1E40AF')),
            ('TEXTCOLOR',  (0,0), (-1,0), colors.white),
            ('FONTNAME',   (0,0), (-1,0), 'Helvetica-Bold'),
            ('FONTSIZE',   (0,0), (-1,0), 9),
            ('BACKGROUND', (0,1), (-1,-1), colors.HexColor('#F8FAFC')),
            ('ROWBACKGROUNDS', (0,1), (-1,-1),
             [colors.HexColor('#F8FAFC'), colors.HexColor('#EFF6FF')]),
            ('FONTNAME',   (0,1), (0,-1), 'Helvetica-Bold'),
            ('FONTNAME',   (2,1), (2,-1), 'Helvetica-Bold'),
            ('FONTSIZE',   (0,1), (-1,-1), 9),
            ('GRID',       (0,0), (-1,-1), 0.5, colors.HexColor('#CBD5E1')),
            ('PADDING',    (0,0), (-1,-1), 7),
            ('VALIGN',     (0,0), (-1,-1), 'MIDDLE'),
        ]))
        story.append(t)
        story.append(Spacer(1, 10))

        story.append(Paragraph("👥 Registered Users", section_style))
        users = User.query.order_by(User.created_at.desc()).all()
        user_data = [["#", "Username", "Full Name", "Email", "Tasks", "Notes", "Google", "Joined"]]
        for i, u in enumerate(users, 1):
            full = f"{u.first_name or ''} {u.last_name or ''}".strip() or "—"
            user_data.append([
                str(i),
                Paragraph(esc(u.username), cell_style),
                Paragraph(esc(full), cell_style),
                Paragraph(esc(u.email), cell_style),
                str(Task.query.filter_by(user_id=u.id).count()),
                str(Note.query.filter_by(user_id=u.id).count()),
                "✓" if u.google_id else "✗",
                u.created_at.strftime("%Y-%m-%d")
            ])
        uw = [0.6*cm, 2.6*cm, 3*cm, 4.2*cm, 1.2*cm, 1.2*cm, 1.4*cm, 2.4*cm]
        ut = Table(user_data, colWidths=uw, repeatRows=1)
        ut.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1E40AF')),
            ('TEXTCOLOR',  (0,0), (-1,0), colors.white),
            ('FONTNAME',   (0,0), (-1,0), 'Helvetica-Bold'),
            ('FONTSIZE',   (0,0), (-1,0), 8),
            ('ROWBACKGROUNDS', (0,1), (-1,-1),
             [colors.HexColor('#FFFFFF'), colors.HexColor('#F0F9FF')]),
            ('FONTSIZE',   (0,1), (-1,-1), 8),
            ('GRID',       (0,0), (-1,-1), 0.4, colors.HexColor('#CBD5E1')),
            ('PADDING',    (0,0), (-1,-1), 5),
            ('VALIGN',     (0,0), (-1,-1), 'MIDDLE'),
            ('ALIGN',      (4,0), (6,-1), 'CENTER'),
        ]))
        story.append(ut)
        story.append(Spacer(1, 10))

        story.append(PageBreak())
        story.append(Paragraph("📋 All Tasks", section_style))
        tasks = Task.query.order_by(Task.created_at.desc()).limit(50).all()
        task_data = [["#", "Title", "Owner", "Priority", "Status", "Category", "Due Date", "Created"]]
        for i, t in enumerate(tasks, 1):
            owner = User.query.get(t.user_id)
            task_data.append([
                str(i),
                Paragraph(esc(t.title[:40]), cell_style),
                owner.username if owner else "?",
                t.priority.upper(),
                t.status.replace("_"," ").title(),
                t.category,
                t.due_date or "—",
                t.created_at.strftime("%Y-%m-%d")
            ])
        tw = [0.6*cm, 4*cm, 2.2*cm, 1.6*cm, 1.8*cm, 1.6*cm, 1.8*cm, 2*cm]
        tt = Table(task_data, colWidths=tw, repeatRows=1)
        tt.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#065F46')),
            ('TEXTCOLOR',  (0,0), (-1,0), colors.white),
            ('FONTNAME',   (0,0), (-1,0), 'Helvetica-Bold'),
            ('FONTSIZE',   (0,0), (-1,0), 8),
            ('ROWBACKGROUNDS', (0,1), (-1,-1),
             [colors.HexColor('#FFFFFF'), colors.HexColor('#F0FDF4')]),
            ('FONTSIZE',   (0,1), (-1,-1), 8),
            ('GRID',       (0,0), (-1,-1), 0.4, colors.HexColor('#D1FAE5')),
            ('PADDING',    (0,0), (-1,-1), 5),
            ('VALIGN',     (0,0), (-1,-1), 'MIDDLE'),
        ]))
        story.append(tt)
        if Task.query.count() > 50:
            story.append(Paragraph(f"* Showing first 50 of {Task.query.count()} tasks", body_style))
        story.append(Spacer(1, 10))

        story.append(Paragraph("📝 Notes Summary", section_style))
        notes = Note.query.order_by(Note.updated_at.desc()).limit(30).all()
        note_data = [["#", "Title", "Owner", "Category", "Words", "Updated"]]
        for i, n in enumerate(notes, 1):
            owner = User.query.get(n.user_id)
            wc = len(n.content.split()) if n.content else 0
            note_data.append([
                str(i),
                Paragraph(esc(n.title[:45]), cell_style),
                owner.username if owner else "?",
                n.category,
                str(wc),
                n.updated_at.strftime("%Y-%m-%d")
            ])
        nw = [0.6*cm, 5.5*cm, 2.5*cm, 2*cm, 1.5*cm, 2.5*cm]
        nt = Table(note_data, colWidths=nw, repeatRows=1)
        nt.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#4C1D95')),
            ('TEXTCOLOR',  (0,0), (-1,0), colors.white),
            ('FONTNAME',   (0,0), (-1,0), 'Helvetica-Bold'),
            ('FONTSIZE',   (0,0), (-1,0), 8),
            ('ROWBACKGROUNDS', (0,1), (-1,-1),
             [colors.HexColor('#FFFFFF'), colors.HexColor('#F5F3FF')]),
            ('FONTSIZE',   (0,1), (-1,-1), 8),
            ('GRID',       (0,0), (-1,-1), 0.4, colors.HexColor('#DDD6FE')),
            ('PADDING',    (0,0), (-1,-1), 5),
            ('VALIGN',     (0,0), (-1,-1), 'MIDDLE'),
        ]))
        story.append(nt)

        story.append(PageBreak())
        story.append(Paragraph("📜 Recent Activity Logs", section_style))
        logs = AdminLog.query.order_by(AdminLog.created_at.desc()).limit(40).all()
        log_data = [["#", "Action", "Detail", "IP Address", "Time"]]
        for i, l in enumerate(logs, 1):
            log_data.append([
                str(i),
                l.action,
                Paragraph(esc(l.detail[:60]), cell_style),
                l.ip_address or "—",
                l.created_at.strftime("%Y-%m-%d %H:%M")
            ])
        lw = [0.6*cm, 3*cm, 5.5*cm, 2.5*cm, 3.4*cm]
        lt = Table(log_data, colWidths=lw, repeatRows=1)
        lt.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#78350F')),
            ('TEXTCOLOR',  (0,0), (-1,0), colors.white),
            ('FONTNAME',   (0,0), (-1,0), 'Helvetica-Bold'),
            ('FONTSIZE',   (0,0), (-1,0), 8),
            ('ROWBACKGROUNDS', (0,1), (-1,-1),
             [colors.HexColor('#FFFFFF'), colors.HexColor('#FFFBEB')]),
            ('FONTSIZE',   (0,1), (-1,-1), 8),
            ('GRID',       (0,0), (-1,-1), 0.4, colors.HexColor('#FDE68A')),
            ('PADDING',    (0,0), (-1,-1), 5),
            ('VALIGN',     (0,0), (-1,-1), 'MIDDLE'),
        ]))
        story.append(lt)

        story.append(Spacer(1, 20))
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#94A3B8')))
        story.append(Paragraph(
            f"Focusio FYP Report · {now_str} · Confidential — Admin Use Only",
            ParagraphStyle('Footer', parent=styles['Normal'],
                fontSize=8, textColor=colors.HexColor('#94A3B8'),
                alignment=TA_CENTER, spaceBefore=6)
        ))

        doc.build(story)
        buf.seek(0)

        resp = make_response(buf.read())
        resp.headers["Content-Type"] = "application/pdf"
        resp.headers["Content-Disposition"] = (
            f"attachment; filename=focusio_report_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf"
        )
        log_admin("ExportPDF", f"Generated by admin at {datetime.now().strftime('%H:%M')}")
        return resp

    except ImportError:
        return jsonify({"error": "ReportLab not installed. Run: pip install reportlab"}), 500
    except Exception as e:
        print(f"PDF generation error: {e}")
        import traceback; traceback.print_exc()
        return jsonify({"error": f"PDF generation failed: {str(e)}"}), 500

@admin_bp.route("/api/user/export/pdf")
@login_required
def user_export_pdf():
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib import colors
        from reportlab.lib.units import cm
        from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer,
                                        Table, TableStyle, HRFlowable)
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.enums import TA_CENTER
        from io import BytesIO
        import html
        def esc(txt): return html.escape(str(txt or ""))

        u    = uid()
        user = User.query.get(u)
        buf  = BytesIO()
        doc  = SimpleDocTemplate(buf, pagesize=A4,
                                 rightMargin=2*cm, leftMargin=2*cm,
                                 topMargin=2*cm, bottomMargin=2*cm)
        styles = getSampleStyleSheet()
        now_str = datetime.now().strftime("%B %d, %Y at %H:%M")

        title_style = ParagraphStyle('T', parent=styles['Title'],
            fontSize=20, textColor=colors.HexColor('#1E3A5F'), fontName='Helvetica-Bold')
        sub_style   = ParagraphStyle('S', parent=styles['Normal'],
            fontSize=10, textColor=colors.HexColor('#64748B'))
        section_style = ParagraphStyle('Sec', parent=styles['Heading2'],
            fontSize=12, textColor=colors.HexColor('#1E40AF'),
            spaceBefore=14, spaceAfter=7, fontName='Helvetica-Bold')
        cell_style  = ParagraphStyle('Cell', parent=styles['Normal'],
            fontSize=8, textColor=colors.HexColor('#1F2937'), leading=11)
        footer_style = ParagraphStyle('F', parent=styles['Normal'],
            fontSize=8, textColor=colors.HexColor('#94A3B8'), alignment=TA_CENTER)

        tasks  = Task.query.filter_by(user_id=u).all()
        notes  = Note.query.filter_by(user_id=u).all()
        files  = File.query.filter_by(user_id=u).all()
        total  = len(tasks)
        done   = sum(1 for t in tasks if t.status == "completed")
        pending = sum(1 for t in tasks if t.status == "pending")
        inprog = sum(1 for t in tasks if t.status == "in_progress")
        rate   = round(done/total*100) if total else 0
        full_name = f"{user.first_name or ''} {user.last_name or ''}".strip() or user.username

        story = []

        story.append(Paragraph("⚡ Focusio — Personal Report", title_style))
        story.append(Paragraph(f"{full_name}  ·  {user.email}", sub_style))
        story.append(Paragraph(f"Generated: {now_str}", sub_style))
        story.append(HRFlowable(width="100%", thickness=2,
                                color=colors.HexColor('#3B82F6'), spaceAfter=12))

        story.append(Paragraph("📊 My Productivity Overview", section_style))
        stats_data = [
            ["Total Tasks", "Completed", "Pending", "In Progress", "Completion Rate", "Notes"],
            [str(total), str(done), str(pending), str(inprog), f"{rate}%", str(len(notes))]
        ]
        st = Table(stats_data, colWidths=[2.7*cm]*6)
        st.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1E40AF')),
            ('TEXTCOLOR',  (0,0), (-1,0), colors.white),
            ('FONTNAME',   (0,0), (-1,0), 'Helvetica-Bold'),
            ('FONTSIZE',   (0,0), (-1,0), 8),
            ('BACKGROUND', (0,1), (-1,1), colors.HexColor('#EFF6FF')),
            ('FONTNAME',   (0,1), (-1,1), 'Helvetica-Bold'),
            ('FONTSIZE',   (0,1), (-1,1), 14),
            ('TEXTCOLOR',  (0,1), (-1,1), colors.HexColor('#1E40AF')),
            ('GRID',       (0,0), (-1,-1), 0.5, colors.HexColor('#BFDBFE')),
            ('PADDING',    (0,0), (-1,-1), 8),
            ('ALIGN',      (0,0), (-1,-1), 'CENTER'),
        ]))
        story.append(st)
        story.append(Spacer(1, 10))

        story.append(Paragraph("📋 My Tasks", section_style))
        if tasks:
            task_data = [["#", "Title", "Priority", "Status", "Category", "Due Date"]]
            for i, t in enumerate(sorted(tasks, key=lambda x: x.created_at, reverse=True), 1):
                task_data.append([
                    str(i),
                    Paragraph(esc(t.title[:50]), cell_style),
                    t.priority.upper(),
                    t.status.replace("_"," ").title(),
                    t.category,
                    t.due_date or "—"
                ])
            tw = [0.7*cm, 5.5*cm, 1.8*cm, 2.2*cm, 1.8*cm, 2.2*cm]
            tt = Table(task_data, colWidths=tw, repeatRows=1)
            tt.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#065F46')),
                ('TEXTCOLOR',  (0,0), (-1,0), colors.white),
                ('FONTNAME',   (0,0), (-1,0), 'Helvetica-Bold'),
                ('FONTSIZE',   (0,0), (-1,0), 8),
                ('ROWBACKGROUNDS', (0,1), (-1,-1),
                 [colors.HexColor('#FFFFFF'), colors.HexColor('#F0FDF4')]),
                ('FONTSIZE',   (0,1), (-1,-1), 8),
                ('GRID',       (0,0), (-1,-1), 0.4, colors.HexColor('#D1FAE5')),
                ('PADDING',    (0,0), (-1,-1), 5),
                ('VALIGN',     (0,0), (-1,-1), 'MIDDLE'),
            ]))
            story.append(tt)
        else:
            story.append(Paragraph("No tasks yet.", cell_style))
        story.append(Spacer(1, 10))

        story.append(Paragraph("📝 My Notes", section_style))
        if notes:
            note_data = [["#", "Title", "Category", "Words", "Last Updated"]]
            for i, n in enumerate(sorted(notes, key=lambda x: x.updated_at, reverse=True), 1):
                wc = len(n.content.split()) if n.content else 0
                note_data.append([str(i), Paragraph(esc(n.title[:55]), cell_style),
                                   n.category, str(wc), n.updated_at.strftime("%Y-%m-%d")])
            nw = [0.7*cm, 6.5*cm, 2.5*cm, 1.5*cm, 3*cm]
            nt = Table(note_data, colWidths=nw, repeatRows=1)
            nt.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#4C1D95')),
                ('TEXTCOLOR',  (0,0), (-1,0), colors.white),
                ('FONTNAME',   (0,0), (-1,0), 'Helvetica-Bold'),
                ('FONTSIZE',   (0,0), (-1,0), 8),
                ('ROWBACKGROUNDS', (0,1), (-1,-1),
                 [colors.HexColor('#FFFFFF'), colors.HexColor('#F5F3FF')]),
                ('FONTSIZE',   (0,1), (-1,-1), 8),
                ('GRID',       (0,0), (-1,-1), 0.4, colors.HexColor('#DDD6FE')),
                ('PADDING',    (0,0), (-1,-1), 5),
                ('VALIGN',     (0,0), (-1,-1), 'MIDDLE'),
            ]))
            story.append(nt)
        else:
            story.append(Paragraph("No notes yet.", cell_style))

        story.append(Spacer(1, 20))
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#CBD5E1')))
        story.append(Paragraph(
            f"Focusio Personal Report · {full_name} · {now_str}",
            footer_style
        ))

        doc.build(story)
        buf.seek(0)
        resp = make_response(buf.read())
        resp.headers["Content-Type"] = "application/pdf"
        resp.headers["Content-Disposition"] = (
            f"attachment; filename=my_report_{user.username}_{datetime.now().strftime('%Y%m%d')}.pdf"
        )
        log_admin("UserExportPDF", f"User: {user.username}")
        return resp

    except ImportError:
        return jsonify({"error": "ReportLab not installed. Run: pip install reportlab"}), 500
    except Exception as e:
        print(f"User PDF error: {e}")
        return jsonify({"error": f"PDF generation failed: {str(e)}"}), 500
