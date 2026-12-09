"""Saffron & Sage food ordering app. Run with: python app.py"""
from flask import Flask
from config import Config
from backend.models import close_db
from backend.food import pages, api


def create_app():
    app = Flask(__name__, template_folder="frontend/templates", static_folder="frontend/static")
    app.config.from_object(Config)
    app.teardown_appcontext(close_db)
    app.register_blueprint(pages)
    app.register_blueprint(api)
    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=app.config["DEBUG"])
