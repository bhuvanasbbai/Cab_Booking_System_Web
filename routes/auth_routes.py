
from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    session
)

import sqlite3

from models.user_model import (
    create_user,
    verify_user,
    get_user_by_email,
    get_user_by_id,
    update_user
)

from models.cab_model import (
    create_driver_cab,
    get_cab_by_driver
)

auth = Blueprint("auth", __name__)


@auth.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        role = request.form.get("role", "")

        vehicle_number = request.form.get(
            "vehicle_number", ""
        ).strip().upper()

        vehicle_category = request.form.get(
            "vehicle_category", ""
        ).strip()

        if not name or not email or not phone or not password:
            flash("Please fill in all required fields.")
            return redirect(url_for("auth.register"))

        if len(phone) != 10 or not phone.isdigit():
            flash("Enter a valid 10-digit phone number.")
            return redirect(url_for("auth.register"))

        if len(password) < 8:
            flash("Password must contain at least 8 characters.")
            return redirect(url_for("auth.register"))

        if role not in ("passenger", "driver"):
            flash("Please select a valid account type.")
            return redirect(url_for("auth.register"))

        if role == "driver":

            if not vehicle_number or not vehicle_category:
                flash("Drivers must enter vehicle details.")
                return redirect(url_for("auth.register"))

            if vehicle_category not in ("Mini", "Sedan", "SUV"):
                flash("Please select a valid vehicle category.")
                return redirect(url_for("auth.register"))

        if get_user_by_email(email):
            flash("An account with this email already exists.")
            return redirect(url_for("auth.register"))

        try:

            user_id = create_user(
                name,
                email,
                phone,
                password,
                role,
                vehicle_number if role == "driver" else None,
                vehicle_category if role == "driver" else None
            )

            if role == "driver":

                create_driver_cab(
                    user_id,
                    vehicle_category,
                    vehicle_number
                )

            flash("Registration successful. Please log in.")
            return redirect(url_for("auth.login"))

        except sqlite3.IntegrityError:
            flash("This email or vehicle registration could not be saved.")

        except ValueError as error:
            flash(str(error))

        return redirect(url_for("auth.register"))

    return render_template("register.html")


@auth.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "")

        if role not in ("passenger", "driver"):
            flash("Select passenger or driver.")
            return redirect(url_for("auth.login"))

        user = verify_user(email, password, role)

        if user:

            session.clear()

            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["user_role"] = user["role"]

            session.permanent = True

            flash("Login successful.")

            return redirect(url_for("auth.dashboard"))

        flash("Invalid email, password or account type.")

    return render_template("login.html")


@auth.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        flash("Please log in first.")
        return redirect(url_for("auth.login"))

    if session.get("user_role") == "driver":

        cab = get_cab_by_driver(session["user_id"])

        return render_template(
            "driver_dashboard.html",
            cab=cab
        )

    if session.get("user_role") == "passenger":
        return render_template("passenger_dashboard.html")

    session.clear()
    flash("Please log in again.")
    return redirect(url_for("auth.login"))


@auth.route("/logout", methods=["GET", "POST"])
def logout():

    session.clear()

    flash("You have logged out successfully.")

    return redirect(url_for("auth.login"))


@auth.route("/profile", methods=["GET", "POST"])
def profile():

    if "user_id" not in session:
        flash("Please log in first.")
        return redirect(url_for("auth.login"))

    user = get_user_by_id(session["user_id"])

    if user is None:
        session.clear()
        flash("User account not found. Please log in again.")
        return redirect(url_for("auth.login"))

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()

        vehicle_number = request.form.get(
            "vehicle_number", ""
        ).strip().upper()

        vehicle_category = request.form.get(
            "vehicle_category", ""
        ).strip()

        if not name or len(phone) != 10 or not phone.isdigit():
            flash("Enter a valid name and 10-digit phone number.")
            return redirect(url_for("auth.profile"))

        if user["role"] == "driver":

            if not vehicle_number or not vehicle_category:
                flash("Please enter your vehicle details.")
                return redirect(url_for("auth.profile"))

            if vehicle_category not in ("Mini", "Sedan", "SUV"):
                flash("Please select a valid vehicle category.")
                return redirect(url_for("auth.profile"))

            try:
                create_driver_cab(
                    user["id"],
                    vehicle_category,
                    vehicle_number
                )

            except ValueError as error:
                flash(str(error))
                return redirect(url_for("auth.profile"))

        else:
            vehicle_number = None
            vehicle_category = None

        update_user(
            session["user_id"],
            name,
            phone,
            vehicle_number,
            vehicle_category
        )

        session["user_name"] = name

        flash("Profile updated successfully!")
        return redirect(url_for("auth.profile"))

    return render_template("profile.html", user=user)
