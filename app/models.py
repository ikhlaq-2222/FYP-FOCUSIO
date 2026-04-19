from datetime import datetime
from app.extensions import db

class User(db.Model):
    __tablename__ = "users"
    id            = db.Column(db.Integer, primary_key=True)
    username      = db.Column(db.String(80),  unique=True, nullable=False)
    email         = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=True)
    first_name    = db.Column(db.String(80),  default="")
    last_name     = db.Column(db.String(80),  default="")
    phone         = db.Column(db.String(30),  default="")
    date_of_birth = db.Column(db.String(20),  default="")
    gender        = db.Column(db.String(20))
    occupation    = db.Column(db.String(100))
    address       = db.Column(db.String(200))
    city          = db.Column(db.String(100))
    country       = db.Column(db.String(100))
    
    # Account status
    is_active     = db.Column(db.Boolean, default=False)
    email_verified= db.Column(db.Boolean, default=False)
    phone_verified= db.Column(db.Boolean, default=False)
    is_suspended  = db.Column(db.Boolean, default=False)
    
    tasks         = db.relationship('Task', backref='owner', lazy=True, cascade="all, delete-orphan")
    bio           = db.Column(db.Text,        default="")
    google_id     = db.Column(db.String(120), unique=True, nullable=True)
    avatar_url    = db.Column(db.String(500), default="")
    dark_mode     = db.Column(db.Boolean, default=True)
    created_at    = db.Column(db.DateTime, default=datetime.utcnow)

class OTPVerification(db.Model):
    __tablename__ = "otp_verifications"
    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    type       = db.Column(db.String(20), nullable=False) # 'email' or 'phone'
    code_hash  = db.Column(db.String(256), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    attempts   = db.Column(db.Integer, default=0)
    verified   = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class SystemConfig(db.Model):
    __tablename__ = 'system_config'
    key   = db.Column(db.String(50), primary_key=True)
    value = db.Column(db.String(255), nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class Task(db.Model):
    __tablename__ = "tasks"
    id               = db.Column(db.Integer, primary_key=True)
    user_id          = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    title            = db.Column(db.String(200), nullable=False)
    description      = db.Column(db.Text, default="")
    priority         = db.Column(db.String(20), default="medium")
    status           = db.Column(db.String(20), default="pending")
    category         = db.Column(db.String(50), default="general")
    due_date         = db.Column(db.String(20), default="")
    tags             = db.Column(db.String(200), default="")
    is_collaborative = db.Column(db.Boolean, default=False)
    reminder_sent    = db.Column(db.Boolean, default=False)
    created_at       = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at       = db.Column(db.DateTime, default=datetime.utcnow)

class TaskAssignment(db.Model):
    __tablename__ = "task_assignments"
    id          = db.Column(db.Integer, primary_key=True)
    task_id     = db.Column(db.Integer, db.ForeignKey("tasks.id"))
    assigned_to = db.Column(db.Integer, db.ForeignKey("users.id"))
    assigned_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    created_at  = db.Column(db.DateTime, default=datetime.utcnow)

class Note(db.Model):
    __tablename__ = "notes"
    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    title      = db.Column(db.String(200), nullable=False)
    content    = db.Column(db.Text, default="")
    category   = db.Column(db.String(50), default="general")
    color      = db.Column(db.String(20), default="#3B82F6")
    pinned     = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow)

class File(db.Model):
    __tablename__ = "files"
    id            = db.Column(db.Integer, primary_key=True)
    user_id       = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    filename      = db.Column(db.String(255), nullable=False)
    original_name = db.Column(db.String(255), nullable=False)
    file_size     = db.Column(db.Integer, default=0)
    file_type     = db.Column(db.String(50), default="")
    uploaded_at   = db.Column(db.DateTime, default=datetime.utcnow)

class Contact(db.Model):
    __tablename__ = "contacts"
    id            = db.Column(db.Integer, primary_key=True)
    user_id       = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    name          = db.Column(db.String(100), nullable=False)
    relationship  = db.Column(db.String(50), default="friend") # friend, family, colleague, other
    phone         = db.Column(db.String(50), default="")
    email         = db.Column(db.String(150), default="")
    birthday      = db.Column(db.String(20), default="")
    notes         = db.Column(db.Text, default="")
    created_at    = db.Column(db.DateTime, default=datetime.utcnow)

class Expense(db.Model):
    __tablename__ = "expenses"
    id            = db.Column(db.Integer, primary_key=True)
    user_id       = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    amount        = db.Column(db.Float, nullable=False)
    description   = db.Column(db.String(200), nullable=False)
    category      = db.Column(db.String(50), default="general")
    date          = db.Column(db.DateTime, default=datetime.utcnow)

class Budget(db.Model):
    __tablename__ = "budgets"
    id            = db.Column(db.Integer, primary_key=True)
    user_id       = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, unique=True)
    amount        = db.Column(db.Float, default=0.0)

class AILog(db.Model):
    __tablename__ = "ai_logs"
    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    feature    = db.Column(db.String(50))
    prompt     = db.Column(db.Text)
    response   = db.Column(db.Text)
    provider   = db.Column(db.String(30), default="demo")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class AdminLog(db.Model):
    __tablename__ = "admin_logs"
    id         = db.Column(db.Integer, primary_key=True)
    action     = db.Column(db.String(200))
    detail     = db.Column(db.Text, default="")
    ip_address = db.Column(db.String(50), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class AdminAccount(db.Model):
    __tablename__ = "admin_account"
    id              = db.Column(db.Integer, primary_key=True)
    username        = db.Column(db.String(80), unique=True, nullable=False)
    password_hash   = db.Column(db.String(256), nullable=False)
    failed_attempts = db.Column(db.Integer, default=0)
    locked_until    = db.Column(db.DateTime, nullable=True)
    session_token   = db.Column(db.String(64), nullable=True)
    last_login      = db.Column(db.DateTime, nullable=True)
    last_login_ip   = db.Column(db.String(50), default="")

class PasswordReset(db.Model):
    __tablename__ = "password_resets"
    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    token      = db.Column(db.String(100), unique=True, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    used       = db.Column(db.Boolean, default=False)

class FAQ(db.Model):
    __tablename__ = "faqs"
    id         = db.Column(db.Integer, primary_key=True)
    question   = db.Column(db.String(500), nullable=False)
    answer     = db.Column(db.Text, nullable=False)
    category   = db.Column(db.String(100), default="general")
    order_num  = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow)

class ChatMessage(db.Model):
    __tablename__ = "chat_messages"
    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    role       = db.Column(db.String(20))
    message    = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Notification(db.Model):
    __tablename__ = "notifications"
    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    title      = db.Column(db.String(200), nullable=False)
    message    = db.Column(db.Text, default="")
    type       = db.Column(db.String(30), default="info")
    read       = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
