import argparse

from pydantic import ValidationError

from app.core.config import Settings
from app.core.database import Database
from app.core.errors import AppError
from app.schemas.iam import UserCreate
from app.services.administration import bootstrap


def main():
    parser = argparse.ArgumentParser(description="PILAR administration")
    parser.add_argument("command", choices=["bootstrap-admin"])
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", required=True)
    args = parser.parse_args()
    database = Database(Settings())
    try:
        payload = UserCreate(email=args.email, display_name=args.name)
        with database.sessions() as session:
            bootstrap(session, str(payload.email), payload.display_name)
        print("Administrator awal berhasil disiapkan. Masuk melalui Google Account terdaftar.")
    except (AppError, ValidationError) as exc:
        parser.exit(1, (exc.message if isinstance(exc, AppError) else "Input tidak valid.") + "\n")
    finally:
        database.dispose()


if __name__ == "__main__":
    main()
