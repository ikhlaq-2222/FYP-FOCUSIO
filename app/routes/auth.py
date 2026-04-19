from flask import Blueprint, request, jsonify, session
import re, urllib.request, urllib.parse, json, secrets
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash, check_password_hash
from app.extensions import db
from app.models import User, Notification, PasswordReset, OTPVerification
from app.utils.decorators import login_required
from app.utils.helpers import log_admin, check_deadlines, notify, uid, send_email_otp, send_sms_otp
from config import Config

auth_bp = Blueprint("auth", __name__)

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

@auth_bp.route("/api/check-username")
def check_username():
    uname = request.args.get("username", "").strip()
    if len(uname) < 3: return jsonify({"available": None})
    if not re.match(r'^[a-zA-Z0-9_]+$', uname):
        return jsonify({"available": False, "reason": "Only letters, numbers and underscores"})
    return jsonify({"available": not bool(User.query.filter_by(username=uname).first())})

@auth_bp.route("/api/register", methods=["POST"])
def register():
    d = request.get_json() or {}
    username = d.get("username","").strip()
    email    = d.get("email","").strip().lower()
    password = d.get("password","")
    phone    = d.get("phone","").strip()

    if not username or not email or not password or not phone:
        return jsonify({"error": "Username, email, password and phone are required"}), 400
    if len(username) < 3 or len(username) > 30:
        return jsonify({"error": "Username must be 3-30 characters"}), 400
    if not re.match(r'^[a-zA-Z0-9_]+$', username):
        return jsonify({"error": "Username: letters, numbers and underscores only"}), 400
    if "@" not in email or "." not in email.split("@")[-1]:
        return jsonify({"error": "Please enter a valid email address"}), 400
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters"}), 400
    if User.query.filter_by(username=username).first():
        return jsonify({"error": "Username is already taken"}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({"error": "An account with this email already exists"}), 400

    user = User(
        username=username, email=email,
        password_hash=generate_password_hash(password),
        phone=phone,
        first_name=d.get("first_name","").strip(),
        last_name=d.get("last_name","").strip(),
        address=d.get("address","").strip(),
        city=d.get("city","").strip(),
        country=d.get("country","").strip(),
        date_of_birth=d.get("date_of_birth",""),
        gender=d.get("gender",""),
        occupation=d.get("occupation","").strip(),
        is_active=False
    )
    db.session.add(user)
    db.session.flush()

    import random
    email_otp = str(random.randint(100000, 999999))
    phone_otp = str(random.randint(100000, 999999))
    
    db.session.add(OTPVerification(
        user_id=user.id, type="email",
        code_hash=generate_password_hash(email_otp),
        expires_at=datetime.utcnow() + timedelta(minutes=5)
    ))
    db.session.add(OTPVerification(
        user_id=user.id, type="phone",
        code_hash=generate_password_hash(phone_otp),
        expires_at=datetime.utcnow() + timedelta(minutes=5)
    ))
    
    db.session.commit()
    log_admin("Register", f"New user pending verification: {username} <{email}>")
    
    send_email_otp(email, email_otp)
    send_sms_otp(phone, phone_otp)
    
    return jsonify({
        "message": "Verification required. OTPs sent to email and phone.",
        "registered": False,
        "requires_verification": True,
        "user_id": user.id
    }), 202

@auth_bp.route("/api/verify-otp", methods=["POST"])
def verify_otp():
    d = request.get_json() or {}
    user_id = d.get("user_id")
    v_type = d.get("type")
    otp = d.get("otp", "").strip()
    
    if not user_id or not v_type or not otp:
        return jsonify({"error": "Missing parameters"}), 400
        
    user = User.query.get(user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404

    # Check if already verified to prevent false failures
    if (v_type == "email" and user.email_verified) or (v_type == "phone" and user.phone_verified):
        if user.email_verified or user.phone_verified:
            user.is_active = True
            db.session.commit()
            return jsonify({"message": f"{v_type.capitalize()} already verified. Account activated successfully!", "activated": True})
        return jsonify({"message": f"{v_type.capitalize()} already verified.", "activated": False})
        
    record = OTPVerification.query.filter_by(user_id=user_id, type=v_type, verified=False).order_by(OTPVerification.id.desc()).first()
    if not record:
        return jsonify({"error": "No pending verification found"}), 404
        
    if datetime.utcnow() > record.expires_at:
        return jsonify({"error": "OTP expired. Please request a new one."}), 400
        
    if record.attempts >= 3:
        return jsonify({"error": "Max attempts reached. Please request a new OTP."}), 429
        
    if not check_password_hash(record.code_hash, otp):
        record.attempts += 1
        db.session.commit()
        return jsonify({"error": "Invalid OTP code"}), 400
        
    record.verified = True
    user = User.query.get(user_id)
    if v_type == "email":
        user.email_verified = True
    else:
        user.phone_verified = True
        
    db.session.commit()
    
    if user.email_verified or user.phone_verified:
        user.is_active = True
        db.session.add(Notification(
            user_id=user.id,
            title="Welcome to Focusio! 🎉",
            message=f"Hi {user.username}! Your account is fully verified. Start by creating your first task.",
            type="success"
        ))
        db.session.commit()
        return jsonify({"message": f"{v_type.capitalize()} verified. Account activated successfully!", "activated": True})
        
    return jsonify({"message": f"{v_type.capitalize()} verified successfully.", "activated": False})

@auth_bp.route("/api/resend-otp", methods=["POST"])
def resend_otp():
    d = request.get_json() or {}
    user_id = d.get("user_id")
    v_type = d.get("type")
    
    user = User.query.get(user_id)
    if not user: return jsonify({"error": "User not found"}), 404
    
    if v_type == "email" and user.email_verified: return jsonify({"error": "Email already verified"}), 400
    if v_type == "phone" and user.phone_verified: return jsonify({"error": "Phone already verified"}), 400
    
    last_record = OTPVerification.query.filter_by(user_id=user_id, type=v_type).order_by(OTPVerification.id.desc()).first()
    if last_record and (datetime.utcnow() - last_record.created_at).total_seconds() < 60:
        return jsonify({"error": "Please wait 60 seconds before requesting a new OTP"}), 429
        
    OTPVerification.query.filter_by(user_id=user_id, type=v_type, verified=False).delete()
    
    import random
    otp = str(random.randint(100000, 999999))
    db.session.add(OTPVerification(
        user_id=user.id, type=v_type,
        code_hash=generate_password_hash(otp),
        expires_at=datetime.utcnow() + timedelta(minutes=5)
    ))
    db.session.commit()
    
    if v_type == "email":
        send_email_otp(user.email, otp)
    else:
        send_sms_otp(user.phone, otp)
        
    return jsonify({"message": "New OTP sent"})

@auth_bp.route("/api/login", methods=["POST"])
def login():
    d    = request.get_json() or {}
    user = User.query.filter(
        (User.username == d.get("username","").strip()) |
        (User.email    == d.get("username","").strip().lower())
    ).first()
    if not user or not user.password_hash:
        return jsonify({"error": "Invalid username/email or password"}), 401
    if not check_password_hash(user.password_hash, d.get("password","")):
        return jsonify({"error": "Invalid username/email or password"}), 401

    if user.is_suspended:
        return jsonify({"error": "Account is suspended"}), 403

    if not user.is_active:
        if user.email_verified or user.phone_verified or user.google_id:
            user.is_active = True
            db.session.commit()
        else:
            return jsonify({"error": "Account not verified", "requires_verification": True, "user_id": user.id}), 403

    session.permanent  = True
    session["user_id"] = user.id
    session["username"]= user.username
    log_admin("Login", f"User: {user.username}")
    try:
        check_deadlines(user.id)
    except Exception:
        pass
    return jsonify(_user_dict(user))

@auth_bp.route("/api/logout", methods=["POST"])
def logout():
    uname = session.get("username","")
    session.clear()
    log_admin("Logout", f"User: {uname}")
    return jsonify({"message": "Logged out"})

@auth_bp.route("/api/auth/google/token", methods=["POST"])
def google_token():
    d          = request.get_json(force=True, silent=True) or {}
    credential = d.get("credential","").strip()
    if not credential:
        return jsonify({"error": "No Google credential received"}), 400
    try:
        url = "https://oauth2.googleapis.com/tokeninfo?id_token=" + urllib.parse.quote(credential, safe="")
        req = urllib.request.Request(url, headers={"Accept":"application/json"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            info = json.loads(resp.read())
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8","replace")
        print(f"[Google] tokeninfo HTTP {e.code}: {body}")
        return jsonify({"error": f"Google rejected token (HTTP {e.code}). Ensure your Client ID has localhost as an Authorized Origin in Google Cloud Console."}), 401
    except Exception as e:
        print(f"[Google] error: {e}")
        return jsonify({"error": f"Google sign-in failed: {str(e)}"}), 500

    if "error" in info:
        return jsonify({"error": "Invalid Google token: " + info.get("error","")}), 401
    ev = info.get("email_verified", False)
    if str(ev).lower() != "true":
        return jsonify({"error": "Google email not verified"}), 401

    if Config.GOOGLE_CLIENT_ID and info.get("aud") not in [Config.GOOGLE_CLIENT_ID, "951746425911-h9cm5gc4lg82lbk3cok0gdvqtbc9qdc0.apps.googleusercontent.com"]:
        return jsonify({"error": "Token audience mismatch. Check your Google Client ID."}), 401

    google_id   = info.get("sub","")
    email       = info.get("email","").strip().lower()
    given_name  = info.get("given_name","")
    family_name = info.get("family_name","")
    full_name   = info.get("name", email.split("@")[0])
    avatar_url  = info.get("picture","")

    if not google_id or not email:
        return jsonify({"error": "Incomplete Google profile"}), 400

    try:
        user = User.query.filter_by(google_id=google_id).first()
        if not user:
            user = User.query.filter_by(email=email).first()
            if user:
                user.google_id  = google_id
                user.avatar_url = user.avatar_url or avatar_url
                if not user.first_name: user.first_name = given_name
                if not user.last_name:  user.last_name  = family_name
                user.email_verified = True
                if user.phone_verified or user.google_id:
                    user.is_active = True
            else:
                base = re.sub(r"[^a-zA-Z0-9_]","",full_name)[:20] or "user"
                uname, c = base, 1
                while User.query.filter_by(username=uname).first():
                    uname = f"{base}{c}"; c += 1
                user = User(username=uname, email=email, google_id=google_id,
                            avatar_url=avatar_url, first_name=given_name, last_name=family_name,
                            email_verified=True, is_active=True)
                db.session.add(user)
                db.session.flush()
                db.session.add(Notification(user_id=user.id, title="Welcome to Focusio! 🎉",
                    message=f"Hi {uname}! Signed in via Google.", type="success"))
                log_admin("GoogleRegister", f"New: {email}")
        db.session.commit()
        session.permanent  = True
        session["user_id"] = user.id
        session["username"]= user.username
        log_admin("GoogleLogin", f"User: {user.username}")
        try: check_deadlines(user.id)
        except: pass
        return jsonify({**_user_dict(user), "message": "Signed in with Google"})
    except Exception as e:
        db.session.rollback()
        print(f"[Google] DB error: {e}")
        return jsonify({"error": f"Server error: {str(e)}"}), 500

@auth_bp.route("/api/auth/google/status")
def google_status():
    return jsonify({"enabled": bool(Config.GOOGLE_CLIENT_ID), "client_id": Config.GOOGLE_CLIENT_ID})

@auth_bp.route("/api/forgot-password", methods=["POST"])
def forgot_password():
    d    = request.get_json() or {}
    user = User.query.filter(
        (User.username == d.get("username","").strip()) &
        (User.email    == d.get("email","").strip().lower())
    ).first()
    if not user:
        return jsonify({"error": "No account found with that username and email"}), 404
    PasswordReset.query.filter_by(user_id=user.id, used=False).delete()
    token = secrets.token_urlsafe(32)
    db.session.add(PasswordReset(user_id=user.id, token=token,
                                  expires_at=datetime.utcnow()+timedelta(hours=1)))
    db.session.commit()
    log_admin("ForgotPassword", f"User: {user.username}")
    return jsonify({"message": "Reset token generated", "reset_token": token,
                    "note": "Use this token within 1 hour to reset your password."})

@auth_bp.route("/api/reset-password", methods=["POST"])
def reset_password():
    d     = request.get_json() or {}
    token = d.get("token","").strip()
    newpw = d.get("new_password","")
    if len(newpw) < 6:
        return jsonify({"error": "Password must be at least 6 characters"}), 400
    reset = PasswordReset.query.filter_by(token=token, used=False).first()
    if not reset:
        return jsonify({"error": "Invalid or already used token"}), 400
    if datetime.utcnow() > reset.expires_at:
        return jsonify({"error": "Token expired (1 hour limit)"}), 400
    user = User.query.get(reset.user_id)
    user.password_hash = generate_password_hash(newpw)
    reset.used = True
    notify(user.id, "Password Reset ✅", "Your password was successfully reset.", "success")
    db.session.commit()
    return jsonify({"message": "Password reset successfully! You can now log in."})

@auth_bp.route("/api/change-password", methods=["POST"])
@login_required
def change_password():
    d    = request.get_json() or {}
    user = User.query.get(uid())
    if not user.password_hash or not check_password_hash(user.password_hash, d.get("old_password","")):
        return jsonify({"error": "Current password is incorrect"}), 400
    newpw = d.get("new_password","")
    if len(newpw) < 6:
        return jsonify({"error": "New password must be at least 6 characters"}), 400
    user.password_hash = generate_password_hash(newpw)
    notify(uid(), "Password Changed 🔐", "Your password was updated.", "success")
    db.session.commit()
    return jsonify({"message": "Password changed successfully"})
