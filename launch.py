"""Start the existing Muscle Planet Flask project with saved local settings."""
import os
from getpass import getpass
from pathlib import Path

import mysql.connector

ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / "instance" / "database.env"
DEFAULTS = {
    "DB_HOST": "127.0.0.1",
    "DB_PORT": "3306",
    "DB_USER": "gym_app",
    "DB_NAME": "gym_management",
}


def load_settings():
    """Ask once for the database password, then reuse the saved settings."""
    first_launch = not CONFIG.exists()
    if first_launch:
        print("First-time setup (only required once).")
        password = getpass("Enter the MySQL password for gym_app: ")
        if not password:
            raise ValueError("The database password cannot be empty.")
        settings = {**DEFAULTS, "DB_PASSWORD": password}
    else:
        settings = dict(DEFAULTS)
        for line in CONFIG.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.partition("=")
            if sep and key in (*DEFAULTS, "DB_PASSWORD"):
                settings[key] = value
        if not settings.get("DB_PASSWORD"):
            raise ValueError("Saved password is missing. Delete instance/database.env and run again.")

    # Make sure the existing MySQL installation is reachable before saving.
    connection = mysql.connector.connect(
        host=settings["DB_HOST"],
        port=int(settings["DB_PORT"]),
        user=settings["DB_USER"],
        password=settings["DB_PASSWORD"],
        database=settings["DB_NAME"],
        connection_timeout=5,
    )
    connection.close()

    if first_launch:
        CONFIG.parent.mkdir(parents=True, exist_ok=True)
        # The original project's .gitignore already excludes instance/.
        fd = os.open(CONFIG, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            for key, value in settings.items():
                file.write(f"{key}={value}\n")
        print("Database settings saved locally.")
    return settings


def main():
    try:
        os.environ.update(load_settings())
    except (mysql.connector.Error, ValueError, OSError) as error:
        print(f"Could not start Muscle Planet: {error}")
        print("Check that MySQL Server is running and the database password is correct.")
        print("To change saved credentials, delete instance/database.env and try again.")
        return 1

    # Import the existing Flask application after the settings are loaded.
    from app import app
    print("\nMuscle Planet is starting. Open http://127.0.0.1:5000 in your browser.")
    app.run(host="127.0.0.1", port=5000)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
