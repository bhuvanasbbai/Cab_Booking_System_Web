
import os

from flask import Flask, render_template

from config import Config
from database import get_db, close_db, init_db

from routes.auth_routes import auth
from routes.cab_routes import cab
from routes.driver_routes import driver
from routes.payment_routes import payment


def create_app():

    app = Flask(__name__)

    app.config.from_object(Config)

    # Register application blueprints
    app.register_blueprint(auth)
    app.register_blueprint(cab)
    app.register_blueprint(driver)
    app.register_blueprint(payment)

    # Create database directory if it does not exist
    os.makedirs(
        os.path.dirname(app.config["DATABASE"]),
        exist_ok=True
    )

    # Close database connection after each request
    app.teardown_appcontext(close_db)

    # Initialize database
    with app.app_context():
        init_db()

    @app.route("/")
    def home():
        return render_template("index.html")

    @app.route("/health")
    def health():
        return {"status": "running"}

    return app


app = create_app()


if __name__ == "__main__":

    app.run(
        debug=True,
        host="127.0.0.1",
        port=5000
    )
