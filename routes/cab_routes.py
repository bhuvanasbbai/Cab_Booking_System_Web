
import math

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    session,
    jsonify
)

from database import get_db

from models.cab_model import get_available_cabs

from models.booking_model import (
    get_passenger_bookings,
    update_booking_status
)

from services.location_service import calculate_distance
from services.fare_service import calculate_fare


cab = Blueprint("cab", __name__)


# --------------------------------
# 1. FIND AVAILABLE CABS
# --------------------------------

@cab.route("/find-cabs", methods=["GET", "POST"])
def find_cabs():

    if "user_id" not in session:
        flash("Please login first.")
        return redirect(url_for("auth.login"))

    if session.get("user_role") != "passenger":
        flash("Only passengers can search for cabs.")
        return redirect(url_for("auth.dashboard"))

    if request.method == "POST":

        pickup_location = request.form.get(
            "pickup_location", ""
        ).strip()

        drop_location = request.form.get(
            "drop_location", ""
        ).strip()

        try:
            pickup_lat = float(request.form.get("pickup_latitude"))
            pickup_lon = float(request.form.get("pickup_longitude"))
            drop_lat = float(request.form.get("drop_latitude"))
            drop_lon = float(request.form.get("drop_longitude"))

            if not all(
                -90 <= value <= 90
                for value in [pickup_lat, drop_lat]
            ):
                raise ValueError()

            if not all(
                -180 <= value <= 180
                for value in [pickup_lon, drop_lon]
            ):
                raise ValueError()

        except (TypeError, ValueError):
            flash("Please capture valid pickup and destination coordinates.")
            return redirect(url_for("cab.find_cabs"))

        if not pickup_location or not drop_location:
            flash("Please enter both pickup and destination locations.")
            return redirect(url_for("cab.find_cabs"))

        trip_distance = calculate_distance(
            pickup_lat, pickup_lon,
            drop_lat, drop_lon
        )

        if trip_distance <= 0:
            flash("Pickup and destination must be different.")
            return redirect(url_for("cab.find_cabs"))

        available_cabs = get_available_cabs()

        results = []

        for cab_item in available_cabs:

            distance_to_pickup = calculate_distance(
                pickup_lat,
                pickup_lon,
                cab_item["latitude"],
                cab_item["longitude"]
            )

            estimated_fare = calculate_fare(
                trip_distance,
                cab_item["rate_per_km"]
            )

            results.append({
                "id": cab_item["id"],
                "category": cab_item["category"],
                "vehicle_number": cab_item["vehicle_number"],
                "rate_per_km": cab_item["rate_per_km"],
                "distance_to_pickup": distance_to_pickup,
                "trip_distance": trip_distance,
                "estimated_fare": estimated_fare
            })

        results.sort(
            key=lambda item: item["distance_to_pickup"]
        )

        return render_template(
            "cab_results.html",
            results=results,
            pickup_location=pickup_location,
            drop_location=drop_location,
            trip_distance=trip_distance,
            pickup_latitude=pickup_lat,
            pickup_longitude=pickup_lon,
            drop_latitude=drop_lat,
            drop_longitude=drop_lon
        )

    return render_template("find_cabs.html")


# --------------------------------
# 2. BOOK A CAB
# --------------------------------

@cab.route("/book-cab", methods=["POST"])
def book_cab():

    if "user_id" not in session:
        flash("Please login first.")
        return redirect(url_for("auth.login"))

    if session.get("user_role") != "passenger":
        flash("Only passengers can book cabs.")
        return redirect(url_for("auth.dashboard"))

    try:
        cab_id = int(request.form.get("cab_id"))

        pickup_location = request.form.get(
            "pickup_location", ""
        ).strip()

        drop_location = request.form.get(
            "drop_location", ""
        ).strip()

        pickup_lat = float(request.form.get("pickup_latitude"))
        pickup_lon = float(request.form.get("pickup_longitude"))
        drop_lat = float(request.form.get("drop_latitude"))
        drop_lon = float(request.form.get("drop_longitude"))

        if not all(
            -90 <= value <= 90
            for value in [pickup_lat, drop_lat]
        ):
            raise ValueError()

        if not all(
            -180 <= value <= 180
            for value in [pickup_lon, drop_lon]
        ):
            raise ValueError()

    except (TypeError, ValueError):
        flash("Invalid booking details.")
        return redirect(url_for("cab.find_cabs"))

    if not pickup_location or not drop_location:
        flash("Please provide pickup and destination.")
        return redirect(url_for("cab.find_cabs"))

    trip_distance = calculate_distance(
        pickup_lat, pickup_lon,
        drop_lat, drop_lon
    )

    if trip_distance <= 0:
        flash("Pickup and destination must be different.")
        return redirect(url_for("cab.find_cabs"))

    db = get_db()

    try:
        db.execute("BEGIN IMMEDIATE")

        selected_cab = db.execute(
            """
            SELECT *
            FROM cabs
            WHERE id = ?
            AND available = 1
            AND driver_id IS NOT NULL
            """,
            (cab_id,)
        ).fetchone()

        if selected_cab is None:
            db.rollback()
            flash("Sorry, this cab is no longer available.")
            return redirect(url_for("cab.find_cabs"))

        fare = calculate_fare(
            trip_distance,
            selected_cab["rate_per_km"]
        )

        cursor = db.execute(
            """
            INSERT INTO bookings (
                passenger_id,
                cab_id,
                pickup_location,
                drop_location,
                pickup_latitude,
                pickup_longitude,
                drop_latitude,
                drop_longitude,
                distance_km,
                fare,
                status,
                payment_status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pending', 'Pending')
            """,
            (
                session["user_id"],
                cab_id,
                pickup_location,
                drop_location,
                pickup_lat,
                pickup_lon,
                drop_lat,
                drop_lon,
                trip_distance,
                fare
            )
        )

        booking_id = cursor.lastrowid

        db.execute(
            "UPDATE cabs SET available = 0 WHERE id = ?",
            (cab_id,)
        )

        db.commit()

        flash("Your cab has been booked successfully!")

        return redirect(
            url_for(
                "payment.pay_for_booking",
                booking_id=booking_id
            )
        )

    except Exception:
        db.rollback()
        raise


# --------------------------------
# 3. BOOKING SUCCESS
# --------------------------------

@cab.route("/booking-success")
def booking_success():

    if "user_id" not in session:
        flash("Please login first.")
        return redirect(url_for("auth.login"))

    if session.get("user_role") != "passenger":
        flash("Access denied.")
        return redirect(url_for("auth.dashboard"))

    return render_template("booking_success.html")


# --------------------------------
# 4. PASSENGER BOOKING HISTORY
# --------------------------------

@cab.route("/my-bookings")
def my_bookings():

    if "user_id" not in session:
        flash("Please login first.")
        return redirect(url_for("auth.login"))

    if session.get("user_role") != "passenger":
        flash("Only passengers can view booking history.")
        return redirect(url_for("auth.dashboard"))

    bookings = get_passenger_bookings(session["user_id"])

    return render_template(
        "booking_history.html",
        bookings=bookings
    )


# --------------------------------
# 5. CANCEL BOOKING
# --------------------------------

@cab.route("/cancel-booking/<int:booking_id>", methods=["POST"])
def cancel_booking(booking_id):

    if "user_id" not in session:
        flash("Please login first.")
        return redirect(url_for("auth.login"))

    if session.get("user_role") != "passenger":
        flash("Only passengers can cancel bookings.")
        return redirect(url_for("auth.dashboard"))

    db = get_db()

    booking = db.execute(
        """
        SELECT *
        FROM bookings
        WHERE id = ?
        AND passenger_id = ?
        """,
        (booking_id, session["user_id"])
    ).fetchone()

    if booking is None:
        flash("Booking not found.")
        return redirect(url_for("cab.my_bookings"))

    if booking["status"] != "Pending":
        flash("Only pending bookings can be cancelled.")
        return redirect(url_for("cab.my_bookings"))

    if booking["payment_status"] != "Pending":
        flash(
            "Please contact support regarding cancellation of a paid booking."
        )
        return redirect(url_for("cab.my_bookings"))

    try:
        update_booking_status(booking_id, "Cancelled")
        flash("Booking cancelled successfully!")

    except ValueError as error:
        flash(str(error))

    return redirect(url_for("cab.my_bookings"))


# --------------------------------
# 6. PASSENGER LIVE TRACKING PAGE
# --------------------------------

@cab.route("/track-booking/<int:booking_id>")
def track_booking(booking_id):

    if "user_id" not in session:
        flash("Please login first.")
        return redirect(url_for("auth.login"))

    if session.get("user_role") != "passenger":
        flash("Only passengers can track bookings.")
        return redirect(url_for("auth.dashboard"))

    db = get_db()

    booking = db.execute(
        """
        SELECT *
        FROM bookings
        WHERE id = ?
        AND passenger_id = ?
        """,
        (booking_id, session["user_id"])
    ).fetchone()

    if booking is None:
        flash("Booking not found.")
        return redirect(url_for("cab.my_bookings"))

    if booking["status"] != "Confirmed":
        flash("Live tracking is available for confirmed rides.")
        return redirect(url_for("cab.my_bookings"))

    return render_template(
        "live_tracking.html",
        booking=booking
    )


# --------------------------------
# 7. GET DRIVER LOCATION AND ETA
# --------------------------------

@cab.route("/api/booking-location/<int:booking_id>")
def booking_location(booking_id):

    if "user_id" not in session:
        return jsonify({
            "success": False,
            "message": "Please login first."
        }), 401

    if session.get("user_role") != "passenger":
        return jsonify({
            "success": False,
            "message": "Access denied."
        }), 403

    db = get_db()

    booking = db.execute(
        """
        SELECT *
        FROM bookings
        WHERE id = ?
        AND passenger_id = ?
        """,
        (booking_id, session["user_id"])
    ).fetchone()

    if booking is None:
        return jsonify({
            "success": False,
            "message": "Booking not found."
        }), 404

    if booking["status"] != "Confirmed":
        return jsonify({
            "success": False,
            "message": "This ride is not currently being tracked.",
            "status": booking["status"]
        }), 400

    latest_location = db.execute(
        """
        SELECT latitude, longitude, recorded_at
        FROM tracking_updates
        WHERE booking_id = ?
        AND driver_id = (
            SELECT driver_id
            FROM cabs
            WHERE id = ?
        )
        ORDER BY id DESC
        LIMIT 1
        """,
        (booking_id, booking["cab_id"])
    ).fetchone()

    if latest_location is None:
        return jsonify({
            "success": False,
            "message": "Waiting for the driver to share GPS location."
        }), 404

    distance_to_pickup = calculate_distance(
        latest_location["latitude"],
        latest_location["longitude"],
        booking["pickup_latitude"],
        booking["pickup_longitude"]
    )

    # Approximate average speed: 25 km per hour.
    average_speed = 25

    eta_minutes = math.ceil(
        (distance_to_pickup / average_speed) * 60
    )

    return jsonify({
        "success": True,
        "latitude": latest_location["latitude"],
        "longitude": latest_location["longitude"],
        "distance_to_pickup": distance_to_pickup,
        "eta_minutes": eta_minutes,
        "recorded_at": latest_location["recorded_at"],
        "message": "Driver location retrieved successfully."
    })

