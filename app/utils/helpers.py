from flask import session, request
from datetime import datetime, timedelta
from app.extensions import db, mail
from flask_mail import Message
from twilio.rest import Client
from app.models import AdminLog, Notification, Task
from config import Config

def uid():
    return session.get("user_id")

def allowed_file(fn):
    return "." in fn and fn.rsplit(".", 1)[1].lower() in Config.ALLOWED_EXT

def allowed_img(fn):
    return "." in fn and fn.rsplit(".", 1)[1].lower() in Config.ALLOWED_IMG

def log_admin(action, detail=""):
    ip = request.remote_addr if request else "system"
    db.session.add(AdminLog(action=action, detail=detail, ip_address=ip))
    db.session.commit()

def notify(user_id, title, message, ntype="info"):
    db.session.add(Notification(user_id=user_id, title=title, message=message, type=ntype))
    db.session.commit()

def send_email_otp(email, code):
    try:
        msg = Message("Focusio Verification Code", recipients=[email])
        msg.body = f"Your Focusio verification code is: {code}\nThis code expires in 5 minutes."
        mail.send(msg)
        return True
    except Exception as e:
        print(f"Mail error: {e}")
        print(f"Mock Email to {email}: {code}")
        return False

def send_sms_otp(phone, code):
    if not Config.TWILIO_ACCOUNT_SID or not Config.TWILIO_AUTH_TOKEN:
        print(f"Mock SMS to {phone}: {code}")
        return True
    try:
        client = Client(Config.TWILIO_ACCOUNT_SID, Config.TWILIO_AUTH_TOKEN)
        client.messages.create(
            body=f"Your Focusio verification code is: {code}. Expires in 5 min.",
            from_=Config.TWILIO_PHONE_NUMBER,
            to=phone
        )
        return True
    except Exception as e:
        print(f"Twilio error: {e}")
        return False

def check_deadlines(user_id):
    today    = datetime.utcnow().date()
    tasks    = Task.query.filter(
        Task.user_id == user_id,
        Task.status  != "completed",
        Task.due_date != "",
        Task.due_date.isnot(None)
    ).all()
    for t in tasks:
        try:
            due = datetime.strptime(t.due_date, "%Y-%m-%d").date()
            days_left = (due - today).days
            
            # Handle Overdue Tasks
            if days_left < 0:
                if not getattr(t, 'reminder_sent', False):
                    notify(user_id, "Overdue Task! 🚨", f"'{t.title[:30]}' was due {abs(days_left)} day(s) ago.", "error")
                    t.reminder_sent = True
                    db.session.commit()
            
            # Handle Upcoming Tasks (Due today or within 2 days)
            elif 0 <= days_left <= 2:
                existing = Notification.query.filter(
                    Notification.user_id == user_id,
                    Notification.title.like(f"%{t.title[:25]}%"),
                    Notification.type   == "error",
                    Notification.created_at >= datetime.utcnow().replace(hour=0, minute=0, second=0)
                ).first()
                if not existing:
                    label = "today" if days_left == 0 else f"in {days_left} day{'s' if days_left > 1 else ''}"
                    notify(user_id, f"⏰ Deadline: {t.title[:40]}",
                           f"Due {label} ({t.due_date}) · Priority: {t.priority}", "error")
        except Exception:
            pass
