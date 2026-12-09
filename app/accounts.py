"""Create a local CleanFlow account with a password provided at the terminal."""

from argparse import ArgumentParser
from getpass import getpass
from sqlite3 import IntegrityError

from pydantic import ValidationError

from . import main


def create_account(email: str, name: str, password: str, role: str) -> None:
    main.require_local()
    email = email.strip().lower()
    name = name.strip()
    main.Login(email=email, password=password)
    if "@" not in email or not 2 <= len(name) <= 80 or len(password) < 12:
        raise ValueError("Enter a valid email, a display name, and a password of 12–128 characters")
    with main.db() as conn:
        conn.execute("INSERT INTO users(email,name,password_hash,role) VALUES(?,?,?,?)", (
            email, name, main.password_hash(password), role,
        ))


def cli() -> None:
    args_parser = ArgumentParser(description=__doc__)
    args_parser.add_argument("--email", required=True)
    args_parser.add_argument("--name", required=True)
    args_parser.add_argument("--role", choices=("admin", "manager", "client"), required=True)
    args = args_parser.parse_args()
    if main.DEMO:
        args_parser.error("Account creation is available in local mode only")
    password = getpass("New password (12–128 characters): ")
    if password != getpass("Confirm password: "):
        args_parser.error("Passwords differ")
    main.init_db()
    try:
        create_account(args.email, args.name, password, args.role)
    except IntegrityError:
        args_parser.error("Email already exists")
    except (ValueError, ValidationError):
        args_parser.error("Enter a valid email, a display name, and a password of 12–128 characters")
    print("Local account created")


if __name__ == "__main__":
    cli()
