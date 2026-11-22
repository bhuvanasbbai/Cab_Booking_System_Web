
from flask import (
    Blueprint, render_template, request,
    redirect, url_for, flash, session
)

from database import get_db

from models.payment_model import (
    create_payment,
    get_payment_by_booking,
    update_payment_status
)

import uuid


payment = Blueprint("payment", __name__)


# --------------------------------
# 1. MAKE PAYMENT
# --------------------------------

@payment.route("/payment/<int:booking_id>", methods=["GET", "POST"])
def pay_for_booking(booking_id):

    if "user_id" not in session:
        flash("Please login first.")
        return redirect(url_for("auth.login"))

    if session.get("user_role") != "passenger":
        flash("Only passengers can make payments.")
        return redirect(url_for("auth.dashboard"))

    db = get_db()

    booking = db.execute(
        """
        SELECT *
        FROM bookings
        WHERE id = ? AND passenger_id = ?
        """,
        (booking_id, session["user_id"])
    ).fetchone()

    if booking is None:
        flash("Booking not found.")
        return redirect(url_for("cab.my_bookings"))

    if booking["status"] == "Cancelled":
        flash("Payment is not available for cancelled bookings.")
        return redirect(url_for("cab.my_bookings"))

    if booking["payment_status"] == "Success":
        flash("This booking has already been paid.")
        return redirect(
            url_for("payment.payment_receipt", booking_id=booking_id)
        )

    if request.method == "POST":

        payment_method = request.form.get("payment_method")
        payment_result = request.form.get("payment_result")

        allowed_methods = ["UPI", "Card", "Wallet"]

        if payment_method not in allowed_methods:
            flash("Please select a valid payment method.")
            return redirect(
                url_for("payment.pay_for_booking", booking_id=booking_id)
            )

        if payment_result not in ["Success", "Failed"]:
            flash("Invalid payment result.")
            return redirect(
                url_for("payment.pay_for_booking", booking_id=booking_id)
            )

        # Always create a NEW payment attempt.
        payment_id = create_payment(
            booking_id,
            booking["fare"],
            payment_method
        )

        transaction_id = "SIM" + uuid.uuid4().hex[:12].upper()

        update_payment_status(
            payment_id,
            payment_result,
            transaction_id
        )

        if payment_result == "Success":
            flash("Simulated payment successful!")
        else:
            flash("Simulated payment failed. You can try again.")

        return redirect(
            url_for(
                "payment.payment_receipt",
                booking_id=booking_id
            )
        )

    return render_template(
        "payment.html",
        booking=booking
    )


# --------------------------------
# 2. PAYMENT RECEIPT
# --------------------------------

@payment.route("/payment-receipt/<int:booking_id>")
def payment_receipt(booking_id):

    if "user_id" not in session:
        flash("Please login first.")
        return redirect(url_for("auth.login"))

    if session.get("user_role") != "passenger":
        flash("Access denied.")
        return redirect(url_for("auth.dashboard"))

    db = get_db()

    booking = db.execute(
        """
        SELECT *
        FROM bookings
        WHERE id = ? AND passenger_id = ?
        """,
        (booking_id, session["user_id"])
    ).fetchone()

    if booking is None:
        flash("Booking not found.")
        return redirect(url_for("cab.my_bookings"))

    payment_details = get_payment_by_booking(booking_id)

    return render_template(
        "payment_receipt.html",
        booking=booking,
        payment=payment_details
    )


# --------------------------------
# 3. PASSENGER PAYMENT HISTORY
# --------------------------------

@payment.route("/payment-history")
def payment_history():

    if "user_id" not in session:
        flash("Please login first.")
        return redirect(url_for("auth.login"))

    if session.get("user_role") != "passenger":
        flash("Access denied.")
        return redirect(url_for("auth.dashboard"))

    db = get_db()

    payments = db.execute(
        """
        SELECT
            p.*,
            b.pickup_location,
            b.drop_location,
            b.distance_km,
            b.fare
        FROM payments p
        JOIN bookings b
            ON p.booking_id = b.id
        WHERE b.passenger_id = ?
        ORDER BY p.created_at DESC, p.id DESC
        """,
        (session["user_id"],)
    ).fetchall()

    return render_template(
        "payment_history.html",
        payments=payments
    )
