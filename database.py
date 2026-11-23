

import sqlite3
from flask import current_app, g


def get_db():

    if "db" not in g:

        g.db = sqlite3.connect(
            current_app.config["DATABASE"],
            timeout=10
        )

        g.db.row_factory = sqlite3.Row

        g.db.execute("PRAGMA foreign_keys = ON")
        g.db.execute("PRAGMA journal_mode = WAL")
        g.db.execute("PRAGMA busy_timeout = 10000")

    return g.db


def close_db(error=None):

    db = g.pop("db", None)

    if db is not None:
        db.close()


def add_missing_columns(db, table, columns):

    existing = {
        row["name"]
        for row in db.execute(
            f"PRAGMA table_info({table})"
        ).fetchall()
    }

    for column_name, column_definition in columns.items():

        if column_name not in existing:

            db.execute(
                f"ALTER TABLE {table} ADD COLUMN "
                f"{column_name} {column_definition}"
            )


def init_db():

    db = get_db()

    db.executescript("""

    CREATE TABLE IF NOT EXISTS users (

        id INTEGER PRIMARY KEY AUTOINCREMENT,

        name TEXT NOT NULL,

        email TEXT NOT NULL UNIQUE,

        phone TEXT NOT NULL,

        password_hash TEXT NOT NULL,

        role TEXT NOT NULL
        CHECK(role IN ('passenger', 'driver')),

        vehicle_number TEXT,

        vehicle_category TEXT,

        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP

    );


    CREATE TABLE IF NOT EXISTS cabs (

        id INTEGER PRIMARY KEY AUTOINCREMENT,

        driver_id INTEGER,

        category TEXT NOT NULL,

        rate_per_km REAL NOT NULL CHECK(rate_per_km >= 0),

        available INTEGER DEFAULT 1,

        latitude REAL,

        longitude REAL,

        vehicle_number TEXT,

        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

        FOREIGN KEY(driver_id) REFERENCES users(id)

    );


    CREATE TABLE IF NOT EXISTS bookings (

        id INTEGER PRIMARY KEY AUTOINCREMENT,

        passenger_id INTEGER NOT NULL,

        cab_id INTEGER NOT NULL,

        pickup_location TEXT NOT NULL,

        drop_location TEXT NOT NULL,

        pickup_latitude REAL,

        pickup_longitude REAL,

        drop_latitude REAL,

        drop_longitude REAL,

        distance_km REAL NOT NULL,

        fare REAL NOT NULL,

        status TEXT DEFAULT 'Pending',

        payment_status TEXT DEFAULT 'Pending',

        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

        FOREIGN KEY(passenger_id) REFERENCES users(id),

        FOREIGN KEY(cab_id) REFERENCES cabs(id)

    );


    CREATE TABLE IF NOT EXISTS payments (

        id INTEGER PRIMARY KEY AUTOINCREMENT,

        booking_id INTEGER NOT NULL,

        amount REAL NOT NULL,

        payment_method TEXT,

        transaction_id TEXT,

        gateway_order_id TEXT,

        gateway_payment_id TEXT,

        status TEXT DEFAULT 'Pending',

        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

        FOREIGN KEY(booking_id) REFERENCES bookings(id)

    );


    CREATE TABLE IF NOT EXISTS tracking_updates (

        id INTEGER PRIMARY KEY AUTOINCREMENT,

        booking_id INTEGER NOT NULL,

        driver_id INTEGER NOT NULL,

        latitude REAL NOT NULL,

        longitude REAL NOT NULL,

        recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

        FOREIGN KEY(booking_id) REFERENCES bookings(id),

        FOREIGN KEY(driver_id) REFERENCES users(id)

    );

    """)

    # Add fields to databases created by earlier versions.

    add_missing_columns(
        db,
        "cabs",
        {
            "driver_id": "INTEGER",
            "latitude": "REAL",
            "longitude": "REAL",
            "vehicle_number": "TEXT"
        }
    )

    add_missing_columns(
        db,
        "bookings",
        {
            "pickup_latitude": "REAL",
            "pickup_longitude": "REAL",
            "drop_latitude": "REAL",
            "drop_longitude": "REAL",
            "payment_status": "TEXT DEFAULT 'Pending'"
        }
    )

    add_missing_columns(
        db,
        "payments",
        {
            "gateway_order_id": "TEXT",
            "gateway_payment_id": "TEXT"
        }
    )

    db.executescript("""

    CREATE INDEX IF NOT EXISTS idx_users_email
    ON users(email);

    CREATE INDEX IF NOT EXISTS idx_cabs_available
    ON cabs(available);

    CREATE INDEX IF NOT EXISTS idx_cabs_location
    ON cabs(latitude, longitude);

    CREATE INDEX IF NOT EXISTS idx_bookings_passenger
    ON bookings(passenger_id);

    CREATE INDEX IF NOT EXISTS idx_bookings_cab
    ON bookings(cab_id);

    CREATE INDEX IF NOT EXISTS idx_payments_booking
    ON payments(booking_id);

    CREATE INDEX IF NOT EXISTS idx_tracking_booking
    ON tracking_updates(booking_id, recorded_at);

    """)

    seed_cabs(db)

    db.commit()


def seed_cabs(db):

    cab_count = db.execute(
        "SELECT COUNT(*) FROM cabs"
    ).fetchone()[0]

    if cab_count == 0:

        sample_cabs = [
            ("Mini", 10),
            ("Mini", 10),
            ("Sedan", 15),
            ("Sedan", 15),
            ("SUV", 20),
            ("SUV", 20)
        ]

        db.executemany(
            """
            INSERT INTO cabs (category, rate_per_km)
            VALUES (?, ?)
            """,
            sample_cabs
        )

    sample_locations = [
        (12.9716, 77.5946),
        (12.9750, 77.6000),
        (12.9650, 77.5900),
        (12.9800, 77.5850),
        (12.9600, 77.6050),
        (12.9850, 77.6100)
    ]

    cabs = db.execute(
        """
        SELECT id FROM cabs
        WHERE latitude IS NULL OR longitude IS NULL
        """
    ).fetchall()

    for cab, location in zip(cabs, sample_locations):

        db.execute(
            """
            UPDATE cabs
            SET latitude = ?, longitude = ?
            WHERE id = ?
            """,
            (location[0], location[1], cab["id"])
        )


def backup_database(destination):

    import shutil

    db = get_db()

    destination = str(destination)

    with sqlite3.connect(destination) as backup_connection:
        db.backup(backup_connection)


def restore_database(source):

    import os

    source = str(source)

    if not os.path.exists(source):
        raise FileNotFoundError("Backup database not found.")

    db = get_db()

    with sqlite3.connect(source) as backup_connection:
        backup_connection.backup(db)

    db.commit()

