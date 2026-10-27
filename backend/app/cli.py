"""Operator commands. Admins cannot sign up, so the first admin is created here.

    python -m app.cli create-admin --email owner@example.com --name "Owner Name"
    python -m app.cli create-admin --email staff@example.com --name "Staff" --role staff

    python -m app.cli seed-demo    # demo catalog for testing the app (not in prod)

The password is prompted for (or read from stdin with --password-stdin), never passed as an
argument, so it does not end up in shell history.
"""

import argparse
import asyncio
import getpass
import sys

from app import container
from app.core.config import get_settings
from app.core.exceptions import DomainError
from app.core.logging import configure_logging
from app.db.engine import create_engine
from app.db.session import create_sessionmaker


def _read_password(from_stdin: bool) -> str:
    if from_stdin:
        return sys.stdin.readline().rstrip("\r\n")
    password = getpass.getpass("Password: ")
    if password != getpass.getpass("Repeat password: "):
        raise SystemExit("Passwords do not match.")
    return password


async def _create_admin(email: str, name: str, role: str, password: str) -> None:
    settings = get_settings()
    engine = create_engine(
        settings.database_url.get_secret_value(),
        pool_size=1,
        max_overflow=0,
        connect_timeout_seconds=settings.db_connect_timeout_seconds,
    )
    try:
        async with create_sessionmaker(engine)() as session:
            admin = await container.build_admin_account_service(session).create(
                email=email, full_name=name, password=password, role=role
            )
    finally:
        await engine.dispose()
    print(f"Created {admin.role} account {admin.email} (id {admin.id}).")


async def _seed_demo() -> None:
    from app.demo_seed import BEARINGS, seed_demo_catalog

    settings = get_settings()
    if settings.is_prod:
        raise SystemExit("seed-demo is for testing only; refusing to run with ENV=prod.")
    engine = create_engine(
        settings.database_url.get_secret_value(),
        pool_size=1,
        max_overflow=0,
        connect_timeout_seconds=settings.db_connect_timeout_seconds,
    )
    try:
        async with create_sessionmaker(engine)() as session:
            result = await seed_demo_catalog(session)
    finally:
        await engine.dispose()
    print(
        f"Demo catalog ready: {len(BEARINGS)} bearing numbers, "
        f"{result.created_options} options created, {result.existing_options} reset."
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create-admin", help="create an admin panel account")
    create.add_argument("--email", required=True)
    create.add_argument("--name", required=True, help="full name")
    create.add_argument("--role", choices=["admin", "staff"], default="admin")
    create.add_argument("--password-stdin", action="store_true", help="read password from stdin")
    commands.add_parser("seed-demo", help="insert a demo catalog for testing (not in prod)")
    args = parser.parse_args(argv)

    configure_logging("WARNING")
    if args.command == "seed-demo":
        asyncio.run(_seed_demo())
        return
    password = _read_password(args.password_stdin)
    try:
        asyncio.run(_create_admin(args.email, args.name, args.role, password))
    except DomainError as exc:
        raise SystemExit(f"Error: {exc.message}") from exc


if __name__ == "__main__":
    main()
