"""Price list and server-owned totals for draft website quotes."""

PATHS = {"build": "Build a website", "improve": "Improve my existing site"}
PACKAGES = {"one-page", "multi-page", "pro"}
RESTAURANT = {"static-menu", "menu-entry", "ordering-link", "menu-editor"}
STANDARD_INCLUDED = {"analytics", "static-menu", "ordering-link"}
ANALYTICS_UPGRADE_CENTS = 8000
ITEMS = {
    "one-page": ("Starter", "One mobile-friendly page, one primary action, two revision rounds, and domain connection.", 50000, "fixed"),
    "multi-page": ("Standard", "Up to four pages, a contact or inquiry form, Basic Analytics, two revision rounds, domain connection, and one existing ordering link where applicable. A static menu can count as one of the four pages.", 95000, "fixed"),
    "pro": ("Pro", "Larger sites, custom layouts, migrations, or advanced integrations. Scope and timeline are agreed separately.", None, "quote"),
    "small-fix": ("Small website fix", "One scoped fix on a compatible site, such as a broken button or small layout issue.", 9500, "fixed"),
    "extra-page": ("Extra standard page", "One page using the existing design and client-provided content.", 15000, "fixed"),
    "extra-revision": ("Extra revision round", "One consolidated round of edits within the agreed scope.", 9500, "fixed"),
    "business-email": ("Business email setup", "One domain mailbox with send and receive testing. Mailbox subscription separate.", 15000, "fixed"),
    "business-texting": ("Business texting + shared inbox", "One number and shared inbox, subject to provider approval. Provider and usage fees separate.", 49500, "from"),
    "hosted-checkout": ("Hosted checkout setup", "Set up and test one checkout for a product, service, or deposit. Processing fees separate.", 25000, "from"),
    "static-menu": ("Static restaurant menu", "One mobile-friendly menu page using copy-ready content.", 12500, "fixed"),
    "menu-editor": ("Self-Service Menu Editor", "Set up menu editing, explicit publishing, and version restore for a compatible existing restaurant website. Menu data entry, ordering, and POS integration are separate.", 25000, "fixed"),
    "menu-entry": ("Menu data entry", "Enter and format up to 30 supplied items, prices, and categories.", 12000, "fixed"),
    "ordering-link": ("Link an existing ordering service", "Add and test one existing ordering button for one location.", 5000, "fixed"),
    "analytics": ("Basic Analytics", "Visits, popular pages, and traffic sources in a client-owned account.", 9500, "fixed"),
    "action-tracking": ("Lead & Action Tracking", "Set up Basic Analytics if needed and track up to three agreed actions. Monthly reporting is separate.", 17500, "fixed"),
    "custom-ordering": ("Custom work", "AI assistant, inventory sync, booking, custom ordering, or other integrations. Workflow and provider costs are scoped separately.", None, "quote"),
    "care": ("Website Care + Monthly Report", "Monthly traffic and configured actions report with one recommendation, a check of the main inquiry form or ordering link, and up to 30 minutes of minor edits. Analytics setup is separate unless included. Unused time expires each month.", 4900, "monthly"),
}


def catalog(*, menu_editor_enabled=False):
    return [
        dict(id=key, name=name, scope=scope, price_kind=kind, package=key in PACKAGES,
             restaurant=key in RESTAURANT, included_with_standard=key in STANDARD_INCLUDED,
             existing_only=key == "menu-editor",
             upgrade_cents=ANALYTICS_UPGRADE_CENTS if key == "action-tracking" else None,
             one_time_cents=amount if kind != "monthly" else 0,
             monthly_cents=amount if kind == "monthly" else 0)
        for key, (name, scope, amount, kind) in ITEMS.items()
        if key != "menu-editor" or menu_editor_enabled
    ]


def snapshot(ids, business_type, path="build", existing_analytics=False, *, menu_editor_enabled=False):
    selected = set(ids)
    if path not in PATHS or len(selected) != len(ids) or selected.difference(ITEMS):
        raise ValueError("Choose valid services once each.")
    if "menu-editor" in selected and not menu_editor_enabled:
        raise ValueError("Choose valid services once each.")
    if "menu-editor" in selected and path != "improve":
        raise ValueError("The menu editor is for compatible existing restaurant sites.")
    if len(selected & PACKAGES) > 1:
        raise ValueError("Choose just one website package.")
    restaurant = business_type == "restaurant"
    if selected & RESTAURANT and not restaurant:
        raise ValueError("Restaurant services require a restaurant inquiry.")

    standard = "multi-page" in selected
    included = STANDARD_INCLUDED if standard else set()
    if not restaurant:
        included = included - RESTAURANT
    lines = []
    for item in catalog(menu_editor_enabled=menu_editor_enabled):
        key = item["id"]
        if key not in selected and key not in included:
            continue
        if key in included or key == "analytics" and "action-tracking" in selected:
            item = dict(item, one_time_cents=0, price_kind="included")
        elif key == "action-tracking" and (standard or existing_analytics):
            item = dict(item, one_time_cents=ANALYTICS_UPGRADE_CENTS)
        lines.append(item)
    return {
        "catalog_version": "launch-draft-v1",
        "path": path,
        "existing_analytics": existing_analytics,
        "selected_ids": ids,
        "items": lines,
        "one_time_cents": sum(item["one_time_cents"] or 0 for item in lines),
        "monthly_cents": sum(item["monthly_cents"] for item in lines),
        "custom_quote": any(item["price_kind"] == "quote" for item in lines),
        "starting_price": any(item["price_kind"] == "from" for item in lines),
    }


def proposal_scope(quote, description=""):
    lines = []
    if quote.get("path") in PATHS:
        lines.append(PATHS[quote["path"]])
    selected = quote.get("selected_ids")
    lines.extend(
        f'{item["name"]}: {item["scope"]}' for item in quote["items"]
        if selected is None or item["id"] in selected
    )
    if quote.get("custom_quote") and description.strip():
        lines.append(f"Requested custom work: {description.strip()}")
    return "\n".join(lines)


def quote_estimate(quote):
    one_time = quote["one_time_cents"] / 100
    monthly = quote["monthly_cents"] / 100
    prefix = "From " if quote.get("starting_price") else ""
    lines = []
    if one_time:
        lines.append(f"Estimated one-time scope: {prefix}${one_time:,.2f}.")
    if monthly:
        lines.append(f"Optional recurring services: ${monthly:,.2f}/month.")
    if quote.get("custom_quote"):
        lines.append("Custom scope requires a separate quote.")
    return " ".join(lines)
