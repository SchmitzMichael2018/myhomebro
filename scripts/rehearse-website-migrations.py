"""Rehearse website migrations on a private, data-free clone of a SQLite backup."""

import argparse
import os
from pathlib import Path
import sqlite3
import sys
import tempfile


def clone_schema(source, target):
    # Read only SQLite DDL and Django's migration ledger. Do not copy customer rows.
    with sqlite3.connect(source.as_uri() + "?mode=ro", uri=True) as backup:
        schema = backup.execute(
            "SELECT sql FROM sqlite_master WHERE sql IS NOT NULL "
            "AND name NOT LIKE 'sqlite_%' AND type IN ('table', 'index', 'view') "
            "ORDER BY CASE type WHEN 'table' THEN 0 WHEN 'index' THEN 1 ELSE 2 END"
        ).fetchall()
        ledger = backup.execute("SELECT app, name, applied FROM django_migrations").fetchall()
    if ("projects", "0333_website_service_workspace") not in {(app, name) for app, name, _ in ledger}:
        raise ValueError("The source must include the original website workspace migration.")
    if any(app == "projects" and name[:4] in {"0335", "0336", "0337", "0338"} for app, name, _ in ledger):
        raise ValueError("Choose a backup from before website proposal migrations 0335–0338.")
    with sqlite3.connect(target) as database:
        for (statement,) in schema:
            database.execute(statement)
        database.executemany("INSERT INTO django_migrations (app, name, applied) VALUES (?, ?, ?)", ledger)


def rehearse(database_path):
    os.environ.update(
        DEPLOYMENT_ENVIRONMENT="test",
        LOAD_LOCAL_ENV="false",
        DATABASE_URL=f"sqlite:///{database_path}",
        SECRET_KEY="offline-website-migration-rehearsal",
        POSTMARK_SERVER_TOKEN="offline-website-migration-rehearsal",
    )
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    from core import settings_local_qa as source
    from django.conf import settings

    config = {name: getattr(source, name) for name in dir(source) if name.isupper()}
    config.update(
        DATABASES={"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": str(database_path)}},
        CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
        POSTMARK_SERVER_TOKEN="",
        TWILIO_ACCOUNT_SID="",
        TWILIO_AUTH_TOKEN="",
        ADMIN_SIGNUP_SMS_ENABLED=False,
        CONTRACTOR_WELCOME_EMAIL_ENABLED=False,
    )
    settings.configure(**config)
    import django

    django.setup()
    from django.contrib.auth import get_user_model
    from django.db import connection
    from django.db.migrations.executor import MigrationExecutor

    def migrate(name):
        target = [("projects", name)]
        executor = MigrationExecutor(connection)
        executor.migrate(target)
        return executor.loader.project_state(target).apps

    baseline = migrate("0334_restaurant_menu")
    owner = get_user_model().objects.create(email="rehearsal@example.test", password="!", phone_number="")
    existing = baseline.get_model("projects", "WebsiteServiceProject").objects.create(
        owner_id=owner.pk, business_name="Fictional Juniper Cafe", business_type="restaurant",
        description="Original fictional scope", status="review",
    )
    request = baseline.get_model("projects", "WebsiteServiceRequest").objects.create(
        project_id=existing.pk, message="Please keep the lunch menu.", response="Confirmed.",
    )
    material = baseline.get_model("projects", "WebsiteServiceMaterial").objects.create(
        project_id=existing.pk, file="fictional/qa-menu.pdf", original_name="qa-menu.pdf", size=128,
    )
    phase = migrate("0335_website_service_checkout")
    project_model = phase.get_model("projects", "WebsiteServiceProject")
    project_model.objects.filter(pk=existing.pk).update(
        proposal_deliverables="Fictional scope", quoted_price_cents=115000,
        service_terms="Fictional service terms", refund_terms="Fictional refund terms",
    )
    event = phase.get_model("projects", "WebsiteServiceEvent").objects.create(
        project_id=existing.pk, event_type="fictional_audit", recipient="rehearsal@example.test",
    )
    final = migrate("0338_website_quote_snapshot")
    model = final.get_model("projects", "WebsiteServiceProject")
    record = model.objects.get(pk=existing.pk)
    assert (record.owner_id, record.description, record.status) == (owner.pk, "Original fictional scope", "review")
    assert (record.quoted_price_cents, record.proposal_deliverables) == (115000, "Fictional scope")
    assert (record.service_terms, record.refund_terms) == ("Fictional service terms", "Fictional refund terms")
    assert record.quote_snapshot == {}
    assert final.get_model("projects", "WebsiteServiceRequest").objects.get(
        pk=request.pk, project_id=record.pk,
    ).response == "Confirmed."
    assert str(final.get_model("projects", "WebsiteServiceMaterial").objects.get(
        pk=material.pk, project_id=record.pk,
    ).file) == "fictional/qa-menu.pdf"
    assert final.get_model("projects", "WebsiteServiceEvent").objects.filter(pk=event.pk, project_id=record.pk).exists()
    cart = {"selected_ids": ["multi-page", "menu-entry", "action-tracking"], "one_time_cents": 115000}
    model.objects.filter(pk=record.pk).update(quote_snapshot=cart)
    migrate("0338_website_quote_snapshot")
    assert model.objects.get(pk=record.pk).quote_snapshot == cart
    with connection.cursor() as cursor:
        assert cursor.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert cursor.execute("PRAGMA foreign_key_check").fetchall() == []
    connection.close()
    print("PASS: 0335–0338 preserved fictional proposal, request, material and audit records. Saved cart survived rerun.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Authorized pre-release SQLite backup (read-only)")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="website-migration-rehearsal-") as directory:
        database_path = Path(directory) / "rehearsal.sqlite3"
        database_path.touch(mode=0o600, exist_ok=False)
        clone_schema(args.source.resolve(strict=True), database_path)
        try:
            rehearse(database_path)
        finally:
            from django.conf import settings

            if settings.configured:
                from django.db import connections

                connections.close_all()


if __name__ == "__main__":
    main()
