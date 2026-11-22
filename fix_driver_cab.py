
from app import app
from database import get_db
from models.cab_model import create_driver_cab


with app.app_context():

    db = get_db()

    drivers = db.execute(
        """
        SELECT *
        FROM users
        WHERE name = ? COLLATE NOCASE
        AND role = 'driver'
        """,
        ("arun",)
    ).fetchall()

    if len(drivers) == 0:
        print("Driver account not found.")

    elif len(drivers) > 1:
        print("Multiple drivers named arun found.")
        print("No changes made. We need to identify the correct account.")

    else:
        driver = drivers[0]

        if not driver["vehicle_number"] or not driver["vehicle_category"]:
            print("Vehicle details are missing.")
            print("Update the driver's profile first.")

        else:
            create_driver_cab(
                driver["id"],
                driver["vehicle_category"],
                driver["vehicle_number"]
            )

            print("Cab record created or updated successfully.")
