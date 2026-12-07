"""Server-owned sample catalog for the gated website inquiry pilot."""

ITEMS = {
    "one-page": ("One-page website", "Template-based page, one revision, and domain connection.", 50000, 0),
    "multi-page": ("Multi-page website", "Up to four template-based pages, two revisions, and domain connection.", 95000, 0),
    "static-menu": ("Static restaurant menu", "A static menu page using supplied content.", 12500, 0),
    "menu-entry": ("Initial menu entry", "Optional entry of the restaurant's supplied dishes.", 12000, 0),
    "care": ("Website care", "Ongoing updates. Hosting and other provider fees are separate.", 0, 4900),
    "custom-ordering": ("Custom ordering or POS", "Requires separate scope and a custom quote.", None, None),
}


def catalog():
    return [
        dict(id=key, name=name, scope=scope, one_time_cents=once, monthly_cents=monthly)
        for key, (name, scope, once, monthly) in ITEMS.items()
    ]


def snapshot(ids, business_type):
    selected = set(ids)
    if len(selected) != len(ids) or selected.difference(ITEMS):
        raise ValueError("Choose valid services once each.")
    if {"one-page", "multi-page"} <= selected:
        raise ValueError("Choose just one website package.")
    restaurant_items = {"static-menu", "menu-entry", "custom-ordering"}
    if selected & restaurant_items and business_type != "restaurant":
        raise ValueError("Restaurant services require a restaurant inquiry.")
    items = [item for item in catalog() if item["id"] in selected]
    return {
        "catalog_version": "sample-v2",
        "items": items,
        "one_time_cents": sum(item["one_time_cents"] or 0 for item in items),
        "monthly_cents": sum(item["monthly_cents"] or 0 for item in items),
        "custom_quote": any(item["one_time_cents"] is None for item in items),
    } if items else {}


def proposal_scope(quote):
    def money(cents):
        return f"${cents / 100:,.2f}"

    lines = []
    for item in quote["items"]:
        price = "Custom quote" if item["one_time_cents"] is None else money(item["one_time_cents"])
        if item["monthly_cents"]:
            price = f'{money(item["monthly_cents"])}/month'
        lines.append(f'{item["name"]} ({price}, sample estimate): {item["scope"]}')
    return "\n".join(lines + [
        f'Estimated one-time subtotal: {money(quote["one_time_cents"])}',
        f'Estimated recurring services: {money(quote["monthly_cents"])}/month',
        "Provider fees are separate. Confirm all scope and pricing before sending.",
    ])
