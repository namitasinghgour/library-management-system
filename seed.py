# Run: python seed.py
from app import create_app
from extensions import db
from models import User

app = create_app()
with app.app_context():
    if not User.query.filter_by(username="admin").first():
        u = User(username="admin")
        u.set_password("admin123")  # change after first login
        db.session.add(u)
        db.session.commit()
        print("✅ Admin user created: username=admin, password=admin123")
    else:
        print("ℹ️ Admin user already exists.")
