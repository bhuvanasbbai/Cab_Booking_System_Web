
from database import get_db
from werkzeug.security import generate_password_hash, check_password_hash


def create_user(
    name, email, phone, password, role,
    vehicle_number=None, vehicle_category=None
):
    db = get_db()

    password_hash = generate_password_hash(password)

    cursor = db.execute(
        """
        INSERT INTO users (
            name, email, phone, password_hash,
            role, vehicle_number, vehicle_category
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            name,
            email.lower(),
            phone,
            password_hash,
            role,
            vehicle_number,
            vehicle_category
        )
    )

    db.commit()

    return cursor.lastrowid


def get_user_by_email(email):
    db = get_db()

    return db.execute(
        "SELECT * FROM users WHERE email = ?",
        (email.lower(),)
    ).fetchone()


def verify_user(email, password, role):
    user = get_user_by_email(email)

    if user is None or user["role"] != role:
        return None

    if check_password_hash(user["password_hash"], password):
        return user

    return None


def get_user_by_id(user_id):
    db = get_db()

    return db.execute(
        "SELECT * FROM users WHERE id = ?",
        (user_id,)
    ).fetchone()


def update_user(
    user_id, name, phone,
    vehicle_number=None, vehicle_category=None
):
    db = get_db()

    db.execute(
        """
        UPDATE users
        SET name = ?,
            phone = ?,
            vehicle_number = ?,
            vehicle_category = ?
        WHERE id = ?
        """,
        (name, phone, vehicle_number, vehicle_category, user_id)
    )

    db.commit()


