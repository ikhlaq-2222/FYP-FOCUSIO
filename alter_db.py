import sqlite3
import os

db_path = 'instance/focusio.db'
if os.path.exists(db_path):
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    try:
        c.execute("ALTER TABLE users ADD COLUMN is_active BOOLEAN DEFAULT 0")
        c.execute("ALTER TABLE users ADD COLUMN email_verified BOOLEAN DEFAULT 0")
        c.execute("ALTER TABLE users ADD COLUMN phone_verified BOOLEAN DEFAULT 0")
        conn.commit()
        print("Database schema updated.")
    except Exception as e:
        print("Error updating DB (might already exist):", e)
    conn.close()
    
# Create missing tables (OTPVerification)
from app import create_app
from app.extensions import db
app = create_app()
with app.app_context():
    db.create_all()
    print("Missing tables created.")
