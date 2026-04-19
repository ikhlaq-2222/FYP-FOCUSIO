import os

with open('app/routes/auth.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Imports
content = content.replace(
    'from app.models import User, Notification, PasswordReset',
    'from app.models import User, Notification, PasswordReset, OTPVerification'
)
content = content.replace(
    'from app.utils.helpers import log_admin, check_deadlines, notify, uid',
    'from app.utils.helpers import log_admin, check_deadlines, notify, uid, send_email_otp, send_sms_otp'
)

# 2. Register Route Replacement
# We will use regex to replace the register function entirely.
import re
register_pattern = re.compile(r'@auth_bp\.route\("/api/register", methods=\["POST"\]\)\ndef register\(\):.*?return jsonify\(\{.*?\}\), 201', re.DOTALL)

new_register = """@auth_bp.route("/api/register", methods=["POST"])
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
        
    record = OTPVerification.query.filter_by(user_id=user_id, type=v_type, verified=False).order_by(OTPVerification.id.desc()).first()
    if not record:
        return jsonify({"error": "No pending verification found"}), 404
        
    if datetime.utcnow() > record.expires_at:
        return jsonify({"error": "OTP expired"}), 400
        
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
    
    if user.email_verified and user.phone_verified:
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
        
    return jsonify({"message": "New OTP sent"})"""

content = register_pattern.sub(new_register, content, count=1)

# 3. Modify Login
login_pattern = re.compile(r'if not check_password_hash\(user\.password_hash, d\.get\("password",""\)\):\n.*?return jsonify\(\{"error": "Invalid username/email or password"\}\), 401')

new_login = """if not check_password_hash(user.password_hash, d.get("password","")):
        return jsonify({"error": "Invalid username/email or password"}), 401
    if not user.is_active:
        return jsonify({"error": "Account not verified", "requires_verification": True, "user_id": user.id}), 403"""

content = login_pattern.sub(new_login, content, count=1)

with open('app/routes/auth.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Auth modifications complete")
