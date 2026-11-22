
from database import get_db


RATES = {
    "Mini": 10,
    "Sedan": 15,
    "SUV": 20
}


def get_available_cabs():
    db = get_db()

    return db.execute(
        """
        SELECT *
        FROM cabs
        WHERE available = 1
        AND driver_id IS NOT NULL
        AND latitude IS NOT NULL
        AND longitude IS NOT NULL
        ORDER BY id
        """
    ).fetchall()


def get_cab_by_id(cab_id):
    db = get_db()

    return db.execute(
        "SELECT * FROM cabs WHERE id = ?",
        (cab_id,)
    ).fetchone()


def create_driver_cab(
    driver_id,
    category,
    vehicle_number,
    latitude=None,
    longitude=None
):
    db = get_db()

    if category not in RATES:
        raise ValueError("Invalid cab category.")

    if not vehicle_number.strip():
        raise ValueError("Vehicle number is required.")

    driver = db.execute(
        "SELECT id FROM users WHERE id = ? AND role = 'driver'",
        (driver_id,)
    ).fetchone()

    if driver is None:
        raise ValueError("Driver account not found.")

    has_location = latitude is not None and longitude is not None

    if has_location:
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            raise ValueError("Invalid GPS coordinates.")

    available = 1 if has_location else 0

    try:
        db.execute("BEGIN IMMEDIATE")

        db.execute(
            """
            UPDATE users
            SET vehicle_number = ?, vehicle_category = ?
            WHERE id = ? AND role = 'driver'
            """,
            (vehicle_number, category, driver_id)
        )

        existing_cab = db.execute(
            "SELECT id FROM cabs WHERE driver_id = ?",
            (driver_id,)
        ).fetchone()

        if existing_cab:
            db.execute(
                """
                UPDATE cabs
                SET category = ?,
                    vehicle_number = ?,
                    rate_per_km = ?,
                    available = ?,
                    latitude = ?,
                    longitude = ?
                WHERE driver_id = ?
                """,
                (
                    category,
                    vehicle_number,
                    RATES[category],
                    available,
                    latitude,
                    longitude,
                    driver_id
                )
            )
        else:
            db.execute(
                """
                INSERT INTO cabs (
                    driver_id, category, vehicle_number,
                    rate_per_km, available, latitude, longitude
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    driver_id,
                    category,
                    vehicle_number,
                    RATES[category],
                    available,
                    latitude,
                    longitude
                )
            )

        db.commit()

    except Exception:
        db.rollback()
        raise


def update_cab_availability(cab_id, available):
    db = get_db()

    cab = get_cab_by_id(cab_id)

    if cab is None:
        raise ValueError("Cab not found.")

    if available and (
        cab["latitude"] is None or cab["longitude"] is None
    ):
        raise ValueError("Share your GPS location before becoming available.")

    db.execute(
        "UPDATE cabs SET available = ? WHERE id = ?",
        (1 if available else 0, cab_id)
    )

    db.commit()


def update_cab_location(cab_id, latitude, longitude):
    db = get_db()

    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError("Invalid GPS coordinates.")

    db.execute(
        """
        UPDATE cabs
        SET latitude = ?, longitude = ?
        WHERE id = ?
        """,
        (latitude, longitude, cab_id)
    )

    db.commit()


def get_cab_by_driver(driver_id):
    db = get_db()

    return db.execute(
        """
        SELECT *
        FROM cabs
        WHERE driver_id = ?
        ORDER BY id DESC
        LIMIT 1
        """,
        (driver_id,)
    ).fetchone()
