"""Administration commands.

    python -m app.manage migrate
    python -m app.manage create-user --email lan@acme.vn --name "Lan Pham" --role approver --department Finance
    python -m app.manage set-role --email lan@acme.vn --role procurement
    python -m app.manage disable-user --email lan@acme.vn
    python -m app.manage enable-user --email lan@acme.vn
    python -m app.manage reset-password --email lan@acme.vn
    python -m app.manage set-budget --code PRODUCT --budget 420000000 --name Product
    python -m app.manage list-users
    python -m app.manage list-budgets

Passwords are asked for interactively, or read from standard input with --password-stdin
(for scripts: `printf '%s' "$PASSWORD" | python -m app.manage create-user ... --password-stdin`).
They are never taken from the command line, where they would end up in shell history.
"""

import argparse
import getpass
import sys
from decimal import Decimal, InvalidOperation

from sqlalchemy import select

from .database import SessionLocal
from .migrate import run_migrations
from .models import CostCenter, Role, User
from .schemas import EMAIL_PATTERN
from .security import hash_password, revoke_tokens

MIN_PASSWORD = 10


class CommandError(Exception):
    pass


def _read_password(args) -> str:
    if args.password_stdin:
        password = sys.stdin.readline().rstrip("\r\n")
    else:
        password = getpass.getpass("Password: ")
        if getpass.getpass("Repeat password: ") != password:
            raise CommandError("Passwords do not match.")
    if len(password) < MIN_PASSWORD:
        raise CommandError(f"Password must be at least {MIN_PASSWORD} characters.")
    return password


def _user(db, email: str) -> User:
    user = db.execute(select(User).where(User.email == email.strip().lower())).scalar_one_or_none()
    if user is None:
        raise CommandError(f"No user with email {email}.")
    return user


def cmd_migrate(_args) -> str:
    run_migrations()
    return "Database is up to date."


def cmd_create_user(args) -> str:
    email = args.email.strip().lower()
    if not EMAIL_PATTERN.match(email):
        raise CommandError("Enter a valid email address.")
    with SessionLocal() as db:
        if db.execute(select(User.id).where(User.email == email)).first():
            raise CommandError(f"A user with email {email} already exists.")
        password = _read_password(args)
        db.add(User(name=args.name.strip(), email=email, password_hash=hash_password(password),
                    role=Role(args.role), department=args.department.strip()))  # fmt: skip
        db.commit()
    return f"Created {args.role} {email}."


def cmd_set_role(args) -> str:
    with SessionLocal() as db:
        user = _user(db, args.email)
        user.role = Role(args.role)
        revoke_tokens(user)
        db.commit()
    return f"{args.email} is now {args.role}. Existing sessions were signed out."


def cmd_disable_user(args) -> str:
    with SessionLocal() as db:
        user = _user(db, args.email)
        user.is_active = False
        revoke_tokens(user)
        db.commit()
    return f"Disabled {args.email} and signed out all of its sessions."


def cmd_enable_user(args) -> str:
    with SessionLocal() as db:
        _user(db, args.email).is_active = True
        db.commit()
    return f"Enabled {args.email}."


def cmd_reset_password(args) -> str:
    with SessionLocal() as db:
        user = _user(db, args.email)
        user.password_hash = hash_password(_read_password(args))
        revoke_tokens(user)
        db.commit()
    return f"Password reset for {args.email}. Existing sessions were signed out."


def cmd_set_budget(args) -> str:
    code = args.code.strip().upper()
    try:
        budget = Decimal(args.budget)
    except InvalidOperation:
        raise CommandError("Budget must be a number.") from None
    if budget < 0:
        raise CommandError("Budget cannot be negative.")
    with SessionLocal() as db:
        center = db.get(CostCenter, code)
        if center is None:
            db.add(CostCenter(code=code, name=args.name or code, annual_budget=budget))
        else:
            center.annual_budget = budget
            if args.name:
                center.name = args.name
        db.commit()
    return f"Budget for {code} set to {budget:,.0f} VND."


def cmd_list_users(_args) -> str:
    with SessionLocal() as db:
        users = db.execute(select(User).order_by(User.email)).scalars().all()
        return (
            "\n".join(
                f"{u.email:<40} {u.role.value:<12} {'active' if u.is_active else 'disabled':<9} {u.name} ({u.department})"
                for u in users
            )
            or "No users."
        )


def cmd_list_budgets(_args) -> str:
    with SessionLocal() as db:
        centers = db.execute(select(CostCenter).order_by(CostCenter.code)).scalars().all()
        return "\n".join(f"{c.code:<20} {c.annual_budget:>20,.0f} VND  {c.name}" for c in centers) or "No cost centers."


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.manage", description="Procurement API administration")
    sub = parser.add_subparsers(dest="command", required=True)
    roles = [role.value for role in Role]

    sub.add_parser("migrate", help="apply database migrations").set_defaults(func=cmd_migrate)

    p = sub.add_parser("create-user", help="create an account with any role")
    p.add_argument("--email", required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--role", required=True, choices=roles)
    p.add_argument("--department", required=True)
    p.add_argument("--password-stdin", action="store_true")
    p.set_defaults(func=cmd_create_user)

    p = sub.add_parser("set-role", help="change an account's role")
    p.add_argument("--email", required=True)
    p.add_argument("--role", required=True, choices=roles)
    p.set_defaults(func=cmd_set_role)

    for name, func, text in (
        ("disable-user", cmd_disable_user, "block sign-in and end all sessions"),
        ("enable-user", cmd_enable_user, "allow sign-in again"),
    ):
        p = sub.add_parser(name, help=text)
        p.add_argument("--email", required=True)
        p.set_defaults(func=func)

    p = sub.add_parser("reset-password", help="set a new password and end all sessions")
    p.add_argument("--email", required=True)
    p.add_argument("--password-stdin", action="store_true")
    p.set_defaults(func=cmd_reset_password)

    p = sub.add_parser("set-budget", help="create or update a cost center's annual budget (VND)")
    p.add_argument("--code", required=True)
    p.add_argument("--budget", required=True)
    p.add_argument("--name")
    p.set_defaults(func=cmd_set_budget)

    sub.add_parser("list-users").set_defaults(func=cmd_list_users)
    sub.add_parser("list-budgets").set_defaults(func=cmd_list_budgets)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        print(args.func(args))
    except CommandError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
