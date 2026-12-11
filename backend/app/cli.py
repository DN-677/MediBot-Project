import re

import click
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from .demo_seed import DEMO_NOTICE, seed_homely_demo_data
from .extensions import db
from .models import CareHome, User

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def register_cli_commands(app):
    @app.cli.command("seed-demo-data")
    def seed_demo_data():
        counts = seed_homely_demo_data()
        click.echo(
            "Seed operation completed for the existing Homely care home; "
            "existing records were not modified."
        )
        summary = ", ".join(
            f"{count} {record_type.replace('_', ' ')}"
            for record_type, count in counts.items()
        )
        click.echo(summary)
        click.echo(DEMO_NOTICE)

    @app.cli.command("create-initial-admin")
    def create_initial_admin():
        home_name = click.prompt("Care home name").strip()
        home_slug = click.prompt("Care home slug").strip().lower()
        name = click.prompt("Administrator name").strip()
        email = click.prompt("Administrator email").strip().casefold()
        if (
            not home_name
            or len(home_name) > 120
            or not home_slug
            or len(home_slug) > 80
        ):
            raise click.ClickException(
                "Provide a care-home name and slug within the allowed lengths."
            )
        if not name or len(name) > 120:
            raise click.ClickException("Administrator name must contain 1 to 120 characters.")
        if len(email) > 255 or not _EMAIL_PATTERN.fullmatch(email):
            raise click.ClickException("Enter a valid email address.")
        password = click.prompt(
            "Administrator password",
            hide_input=True,
            confirmation_prompt=True,
        )
        if not 12 <= len(password) <= 1024:
            raise click.ClickException("Password must contain 12 to 1024 characters.")

        dialect = db.engine.dialect.name
        if dialect == "sqlite":
            db.session.execute(text("BEGIN IMMEDIATE"))
        elif dialect == "postgresql":
            db.session.execute(
                text("SELECT pg_advisory_xact_lock(:lock_key)"),
                {"lock_key": int.from_bytes(b"MEDIBOT1", "big")},
            )
        else:
            raise click.ClickException(
                f"Initial administrator setup is not supported for {dialect}."
            )

        if db.session.scalar(select(User.id).limit(1)) is not None:
            db.session.rollback()
            raise click.ClickException(
                "User accounts already exist. Use the authenticated administrator API."
            )

        care_home = db.session.scalar(
            select(CareHome).where(CareHome.slug == home_slug)
        )
        if care_home is None:
            care_home = CareHome(name=home_name, slug=home_slug)
            db.session.add(care_home)
            db.session.flush()
        elif not care_home.is_active:
            db.session.rollback()
            raise click.ClickException("The selected care home is inactive.")

        user = User(
            care_home_id=care_home.id,
            name=name,
            email=email,
            role="administrator",
        )
        user.set_password(password)
        db.session.add(user)
        try:
            db.session.commit()
        except IntegrityError as error:
            db.session.rollback()
            raise click.ClickException(
                "Initial administrator creation failed because the email or care-home slug already exists."
            ) from error

        click.echo(f"Initial administrator created for {care_home.name}.")
