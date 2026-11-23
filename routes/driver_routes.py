
from flask import (
    Blueprint,
    render_template,
    redirect,
    url_for,
    flash,
    session,
    request,
    jsonify
)

from database import get_db

from models.booking_model import (
    get_driver_bookings,
    get_booking_by_id,
    update_booking_status
)

from models.cab_model import (
    get_cab_by_driver,
    update_cab_location,
    update_cab_availability
)

driver = Blueprint("driver", __name__)


# --------------------------------
# 1. DISPLAY DRIVER BOOKINGS
# --------------------------------

@driver.route("/driver/rides")
def driver_rides():

    if "user_id" not in session:
        flash("Please login first.")
        return redirect(url_for("auth.login"))

    if session.get("user_role") != "driver":
        flash("Only drivers can access this page.")
        return redirect(url_for("auth.dashboard"))

    bookings = get_driver_bookings(session["user_id"])

    return render_template(
        "driver_rides.html",
        bookings=bookings
    )


# --------------------------------
# 2. ACCEPT, REJECT OR COMPLETE RIDE
# --------------------------------

@driver.route("/driver/update-ride/<int:booking_id>", methods=["POST"])
def update_ride(booking_id):

    if "user_id" not in session:
        flash("Please login first.")
        return redirect(url_for("auth.login"))

    if session.get("user_role") != "driver":
        flash("Access denied.")
        return redirect(url_for("auth.dashboard"))

    booking = get_booking_by_id(booking_id)

    if booking is None or booking["driver_id"] != session["user_id"]:
        flash("Booking not found or access denied.")
        return redirect(url_for("driver.driver_rides"))

    status = request.form.get("status")

    if status not in ("Confirmed", "Cancelled", "Completed"):
        flash("Invalid ride action.")
        return redirect(url_for("driver.driver_rides"))

    # Only pending rides can be accepted or rejected.
    if status in ("Confirmed", "Cancelled") and booking["status"] != "Pending":
        flash("Only pending rides can be accepted or rejected.")
        return redirect(url_for("driver.driver_rides"))

    # A ride can be completed only if it is confirmed
    # and payment has been successful.
    if status == "Completed":

        if booking["status"] != "Confirmed":
            flash("Only confirmed rides can be completed.")
            return redirect(url_for("driver.driver_rides"))

        if booking["payment_status"] != "Success":
            flash("Payment must be successful before completing the ride.")
            return redirect(url_for("driver.driver_rides"))

    try:
        update_booking_status(booking_id, status)

        if status == "Confirmed":
            flash("Ride accepted successfully!")

        elif status == "Cancelled":
            flash("Ride rejected successfully!")

        elif status == "Completed":
            flash("Ride completed successfully!")

    except ValueError as error:
        flash(str(error))

    return redirect(url_for("driver.driver_rides"))


# --------------------------------
# 3. MANUAL GPS LOCATION UPDATE
# --------------------------------

@driver.route("/driver/update-location", methods=["POST"])
def update_location():

    if "user_id" not in session:
        flash("Please login first.")
        return redirect(url_for("auth.login"))

    if session.get("user_role") != "driver":
        flash("Only drivers can update their location.")
        return redirect(url_for("auth.dashboard"))

    cab = get_cab_by_driver(session["user_id"])

    if cab is None:
        flash("No cab is registered to your account.")
        return redirect(url_for("auth.dashboard"))

    try:
        latitude = float(request.form.get("latitude"))
        longitude = float(request.form.get("longitude"))

        if not (-90 <= latitude <= 90):
            raise ValueError("Invalid latitude.")

        if not (-180 <= longitude <= 180):
            raise ValueError("Invalid longitude.")

        update_cab_location(
            cab["id"],
            latitude,
            longitude
        )

        update_cab_availability(
            cab["id"],
            1
        )

        flash("GPS location saved! Your cab is now Available.")

    except (ValueError, TypeError) as error:
        flash(str(error))

    return redirect(url_for("auth.dashboard"))


# --------------------------------
# 4. CONTINUOUS GPS LOCATION API
# --------------------------------

@driver.route("/driver/api/update-location", methods=["POST"])
def update_live_location():

    if "user_id" not in session:
        return jsonify({
            "success": False,
            "message": "Please login first."
        }), 401

    if session.get("user_role") != "driver":
        return jsonify({
            "success": False,
            "message": "Only drivers can share GPS."
        }), 403

    data = request.get_json(silent=True) or {}

    try:
        latitude = float(data.get("latitude"))
        longitude = float(data.get("longitude"))

        if not (-90 <= latitude <= 90):
            raise ValueError("Invalid latitude.")

        if not (-180 <= longitude <= 180):
            raise ValueError("Invalid longitude.")

        cab = get_cab_by_driver(session["user_id"])

        if cab is None:
            return jsonify({
                "success": False,
                "message": "No cab is registered."
            }), 404

        # Update the latest cab location.
        update_cab_location(
            cab["id"],
            latitude,
            longitude
        )

        db = get_db()

        # Find all confirmed bookings assigned
        # to this driver.
        bookings = db.execute(
            """
            SELECT b.id
            FROM bookings b
            JOIN cabs c ON b.cab_id = c.id
            WHERE c.driver_id = ?
            AND b.status = 'Confirmed'
            """,
            (session["user_id"],)
        ).fetchall()

        # Save GPS update for each active ride.
        for booking in bookings:

            db.execute(
                """
                INSERT INTO tracking_updates (
                    booking_id,
                    driver_id,
                    latitude,
                    longitude
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    booking["id"],
                    session["user_id"],
                    latitude,
                    longitude
                )
            )

        db.commit()

        return jsonify({
            "success": True,
            "message": "Live GPS location updated.",
            "latitude": latitude,
            "longitude": longitude,
            "tracking_count": len(bookings)
        })

    except (ValueError, TypeError) as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 400


# --------------------------------
# 5. CHANGE CAB AVAILABILITY
# --------------------------------

@driver.route("/driver/toggle-availability", methods=["POST"])
def toggle_availability():

    if "user_id" not in session:
        flash("Please login first.")
        return redirect(url_for("auth.login"))

    if session.get("user_role") != "driver":
        flash("Access denied.")
        return redirect(url_for("auth.dashboard"))

    cab = get_cab_by_driver(session["user_id"])

    if cab is None:
        flash("No cab is registered to your account.")
        return redirect(url_for("auth.dashboard"))

    try:
        new_status = int(request.form.get("available"))

        if new_status not in (0, 1):
            raise ValueError("Invalid availability selection.")

        update_cab_availability(
            cab["id"],
            new_status
        )

        if new_status == 1:
            flash("Your cab is now Available.")
        else:
            flash("Your cab is now Unavailable.")

    except ValueError as error:
        flash(str(error))

    return redirect(url_for("auth.dashboard"))
