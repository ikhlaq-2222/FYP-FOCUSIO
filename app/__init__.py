import os
import secrets
import logging
from logging.handlers import RotatingFileHandler
from flask import Flask
from werkzeug.security import generate_password_hash
from app.extensions import db, mail
from config import Config

def create_app():
    app = Flask(__name__, static_folder="../static", template_folder="templates")
    app.config.from_object(Config)
    
    # Configure logging
    if not os.path.exists('logs'):
        os.mkdir('logs')
    file_handler = RotatingFileHandler('logs/focusio.log', maxBytes=102400, backupCount=10)
    file_handler.setFormatter(logging.Formatter(
        '%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]'
    ))
    file_handler.setLevel(logging.INFO)
    app.logger.addHandler(file_handler)
    app.logger.setLevel(logging.INFO)
    app.logger.info('Focusio startup initialized')
    
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    os.makedirs(os.path.join(app.config["UPLOAD_FOLDER"], "avatars"), exist_ok=True)
    os.makedirs(app.static_folder, exist_ok=True)
    
    db.init_app(app)
    mail.init_app(app)
    
    from app.routes.main import main_bp
    from app.routes.auth import auth_bp
    from app.routes.users import users_bp
    from app.routes.tasks import tasks_bp
    from app.routes.notes import notes_bp
    from app.routes.files import files_bp
    from app.routes.ai import ai_bp
    from app.routes.admin import admin_bp
    from app.routes.contacts import contacts_bp
    from app.routes.finance import finance_bp
    
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(users_bp)
    app.register_blueprint(tasks_bp)
    app.register_blueprint(notes_bp)
    app.register_blueprint(files_bp)
    app.register_blueprint(ai_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(contacts_bp)
    app.register_blueprint(finance_bp)
    
    with app.app_context():
        db.create_all()
        _init_db_defaults()
        
    return app

def _init_db_defaults():
    from app.models import AdminAccount, FAQ
    
    if not AdminAccount.query.first():
        db.session.add(AdminAccount(
            username="admin",
            password_hash=generate_password_hash("Admin@2024!"),
            session_token=secrets.token_hex(32)
        ))
        db.session.commit()
        print("✅ Admin created — password: Admin@2024!")

    if FAQ.query.count() == 0:
        faqs = [
            FAQ(question="Hello / Assalamualaikum! What is Focusio?", category="general", order_num=1,
                answer="Focusio is a smart dashboard for tasks, notes, and productivity."),
            FAQ(question="Is Focusio free to use?", category="general", order_num=2,
                answer="Yes, basic version is completely free."),
            FAQ(question="Who can use Focusio?", category="general", order_num=3,
                answer="Students, freelancers, and teams can use it."),
            FAQ(question="Is Focusio beginner friendly?", category="general", order_num=4,
                answer="Yes, it is very easy to use."),
            FAQ(question="Can I use Focusio daily?", category="general", order_num=5,
                answer="Yes, it is designed for daily productivity use."),
            FAQ(question="How do I create a task?", category="tasks", order_num=6,
                answer="Go to Tasks → New Task → fill details and save."),
            FAQ(question="Can I edit or delete tasks?", category="tasks", order_num=7,
                answer="Yes, tasks can be edited or deleted anytime."),
            FAQ(question="What is task priority?", category="tasks", order_num=8,
                answer="Priority shows importance: Low, Medium, High."),
            FAQ(question="Can I set deadlines for tasks?", category="tasks", order_num=9,
                answer="Yes, you can set due dates for tasks."),
            FAQ(question="Can I assign multiple users?", category="tasks", order_num=10,
                answer="Yes, multiple users can be assigned to one task."),
            FAQ(question="Can I search tasks?", category="tasks", order_num=11,
                answer="Yes, you can search tasks by title."),
            FAQ(question="How do I create notes?", category="notes", order_num=12,
                answer="Go to Notes → Add Note."),
            FAQ(question="Can I edit notes later?", category="notes", order_num=13,
                answer="Yes, notes can be edited anytime."),
            FAQ(question="Can I organize notes?", category="notes", order_num=14,
                answer="Yes, you can use tags or categories."),
            FAQ(question="How does AI work in Focusio?", category="ai", order_num=15,
                answer="AI gives smart suggestions for tasks and productivity."),
            FAQ(question="Is AI automatic or manual?", category="ai", order_num=16,
                answer="Both automatic suggestions and manual input are supported."),
            FAQ(question="What can AI help with?", category="ai", order_num=17,
                answer="Study plans, task suggestions, and summaries."),
            FAQ(question="How do I create an account?", category="account", order_num=18,
                answer="Click Sign Up and fill your details."),
            FAQ(question="How do I reset password?", category="account", order_num=19,
                answer="Use Forgot Password option."),
            FAQ(question="Can I logout from all devices?", category="account", order_num=20,
                answer="Yes, logout from settings."),
            FAQ(question="How can I stay productive?", category="productivity", order_num=21,
                answer="Use Pomodoro technique and task prioritization."),
            FAQ(question="Does Focusio track progress?", category="productivity", order_num=22,
                answer="Yes, dashboard shows progress and completed tasks."),
            FAQ(question="What does dashboard show?", category="dashboard", order_num=23,
                answer="Tasks, alerts, deadlines, and stats."),
            FAQ(question="Can I track progress?", category="dashboard", order_num=24,
                answer="Yes, completed and pending tasks are shown."),
            FAQ(question="How is my data protected?", category="security", order_num=25,
                answer="Using JWT authentication and secure APIs."),
            FAQ(question="Is Google login safe?", category="security", order_num=26,
                answer="Yes, OAuth is secure and widely used."),
            FAQ(question="Can I change password?", category="settings", order_num=27,
                answer="Yes, from settings page."),
            FAQ(question="Can I upload files?", category="files", order_num=28,
                answer="Yes, PDF, images, and documents are supported."),
            FAQ(question="Why is system not loading?", category="errors", order_num=29,
                answer="Check internet or refresh page."),
            FAQ(question="What if something breaks?", category="errors", order_num=30,
                answer="Logout and login again or contact support.")
        ]
        db.session.add_all(faqs)
        db.session.commit()
        print("✅ FAQs inserted successfully")
