
from database import get_db


def create_payment(
    booking_id,
    amount,
    payment_method="Razorpay",
    gateway_order_id=None
):

    db = get_db()

    cursor = db.execute(
        """
        INSERT INTO payments (
            booking_id,
            amount,
            payment_method,
            gateway_order_id,
            status
        )
        VALUES (?, ?, ?, ?, 'Pending')
        """,
        (
            booking_id,
            amount,
            payment_method,
            gateway_order_id
        )
    )

    db.commit()

    return cursor.lastrowid


def get_payment_by_booking(booking_id):

    db = get_db()

    return db.execute(
        """
        SELECT *
        FROM payments
        WHERE booking_id = ?
        ORDER BY id DESC
        LIMIT 1
        """,
        (booking_id,)
    ).fetchone()


def update_payment_status(
    payment_id,
    status,
    transaction_id=None,
    gateway_payment_id=None
):

    allowed_statuses = [
        "Pending",
        "Success",
        "Failed",
        "Refunded"
    ]

    if status not in allowed_statuses:
        raise ValueError("Invalid payment status.")

    db = get_db()

    payment = db.execute(
        """
        SELECT booking_id
        FROM payments
        WHERE id = ?
        """,
        (payment_id,)
    ).fetchone()

    if payment is None:
        raise ValueError("Payment not found.")

    db.execute(
        """
        UPDATE payments
        SET status = ?,
            transaction_id = ?,
            gateway_payment_id = ?
        WHERE id = ?
        """,
        (
            status,
            transaction_id,
            gateway_payment_id,
            payment_id
        )
    )

    db.execute(
        """
        UPDATE bookings
        SET payment_status = ?
        WHERE id = ?
        """,
        (status, payment["booking_id"])
    )

    db.commit()
