from app import app
from extensions import db
from models.user import User
from flask_bcrypt import Bcrypt

bcrypt = Bcrypt()

with app.app_context():

    email = "admin@smartpark.com"

    existing_admin = User.query.filter_by(email=email).first()

    if existing_admin:
        print("Admin already exists.")

    else:

        admin = User(

            name="Administrator",

            email=email,

            phone="9999999999",

            password=bcrypt.generate_password_hash("Admin@123").decode("utf-8"),

            role="Admin"

        )

        db.session.add(admin)
        db.session.commit()

        print("Admin account created successfully!")