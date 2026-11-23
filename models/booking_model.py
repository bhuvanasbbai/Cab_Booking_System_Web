
from database import get_db


def create_booking(
    passenger_id,
    cab_id,
    pickup_location,
    drop_location,
    pickup_latitude,
    pickup_longitude,
    drop_latitude,
    drop_longitude,
    distance_km,
    fare
):

    db = get_db()

    try:
        db.execute("BEGIN IMMEDIATE")

        cab = db.execute(
            """
            SELECT * FROM cabs
            WHERE id = ? AND available = 1
            """,
            (cab_id,)
        ).fetchone()

        if cab is None:
            raise ValueError("This cab is no longer available.")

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
                passenger_id,
                cab_id,
                pickup_location,
                drop_location,
                pickup_latitude,
                pickup_longitude,
                drop_latitude,
                drop_longitude,
                distance_km,
                fare
            )
        )

        booking_id = cursor.lastrowid

        db.execute(
            "UPDATE cabs SET available = 0 WHERE id = ?",
            (cab_id,)
        )

        db.commit()
        return booking_id

    except Exception:
        db.rollback()
        raise


def get_booking_by_id(booking_id):

    db = get_db()

    return db.execute(
        """
        SELECT
            b.*,
            c.category,
            c.vehicle_number,
            c.driver_id,
            u.name AS passenger_name,
            u.phone AS passenger_phone
        FROM bookings b
        JOIN cabs c ON b.cab_id = c.id
        JOIN users u ON b.passenger_id = u.id
        WHERE b.id = ?
        """,
        (booking_id,)
    ).fetchone()


def get_passenger_bookings(passenger_id):

    db = get_db()

    return db.execute(
        """
        SELECT
            b.*,
            c.category,
            c.vehicle_number,
            c.driver_id,
            u.name AS driver_name,
            u.phone AS driver_phone
        FROM bookings b
        JOIN cabs c ON b.cab_id = c.id
        LEFT JOIN users u ON c.driver_id = u.id
        WHERE b.passenger_id = ?
        ORDER BY b.created_at DESC
        """,
        (passenger_id,)
    ).fetchall()


def get_driver_bookings(driver_id):

    db = get_db()

    return db.execute(
        """
        SELECT
            b.*,
            c.category,
            c.vehicle_number,
            u.name AS passenger_name,
            u.phone AS passenger_phone
        FROM bookings b
        JOIN cabs c ON b.cab_id = c.id
        JOIN users u ON b.passenger_id = u.id
        WHERE c.driver_id = ?
        ORDER BY b.created_at DESC
        """,
        (driver_id,)
    ).fetchall()


def update_booking_status(booking_id, status):

    allowed_statuses = [
        "Pending",
        "Confirmed",
        "Cancelled",
        "Completed"
    ]

    if status not in allowed_statuses:
        raise ValueError("Invalid booking status.")

    db = get_db()

    try:
        db.execute("BEGIN IMMEDIATE")

        booking = db.execute(
            "SELECT * FROM bookings WHERE id = ?",
            (booking_id,)
        ).fetchone()

        if booking is None:
            raise ValueError("Booking not found.")

        if booking["status"] in ["Cancelled", "Completed"]:
            raise ValueError(
                "This booking can no longer be changed."
            )

        # A ride can be completed only after successful payment.
        if status == "Completed":

            if booking["status"] != "Confirmed":
                raise ValueError(
                    "Only confirmed rides can be completed."
                )

            if booking["payment_status"] != "Success":
                raise ValueError(
                    "Payment must be successful before completing the ride."
                )

        db.execute(
            "UPDATE bookings SET status = ? WHERE id = ?",
            (status, booking_id)
        )

        if status in ["Cancelled", "Completed"]:
            db.execute(
                "UPDATE cabs SET available = 1 WHERE id = ?",
                (booking["cab_id"],)
            )

        db.commit()

    except Exception:
        db.rollback()
        raise

