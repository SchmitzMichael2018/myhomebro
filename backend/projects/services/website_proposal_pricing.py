"""Staff-confirmed website prices. All monetary amounts use integer USD cents."""


def proposal_prices_from_cart(quote):
    items = quote.get("items", [])
    return {
        "items": [
            {"name": item["name"], "amount_cents": item["one_time_cents"], "tax_cents": 0}
            for item in items if not item["monthly_cents"]
        ],
        "monthly": [
            {"name": item["name"], "amount_cents": item["monthly_cents"]}
            for item in items if item["monthly_cents"]
        ],
        "tax_note": "",
        "tax_rate_bps": None,
        "taxable_base_cents": None,
    }


def confirmed_proposal_prices(value):
    if not isinstance(value, dict) or not isinstance(value.get("tax_note"), str):
        raise ValueError("Provide pricing and a tax determination note.")
    note = value["tax_note"].strip()
    if not note or len(note) > 240:
        raise ValueError("Confirm the tax treatment in a note of up to 240 characters.")

    def rows(key, fields):
        source = value.get(key, [])
        if not isinstance(source, list) or len(source) > 20:
            raise ValueError("Provide up to 20 lines per pricing section.")
        result = []
        for row in source:
            if not isinstance(row, dict):
                raise ValueError("Every line needs a name and a confirmed price.")
            name = row.get("name")
            if not isinstance(name, str) or not name.strip() or len(name.strip()) > 120:
                raise ValueError("Every line needs a name of up to 120 characters.")
            amounts = {field: row.get(field) for field in fields}
            if any(type(n) is not int or not 0 <= n < 100_000_000 for n in amounts.values()):
                raise ValueError("Enter confirmed amounts as non-negative integer cents.")
            result.append({"name": name.strip(), **amounts})
        return result

    items = rows("items", ("amount_cents", "tax_cents"))
    monthly = rows("monthly", ("amount_cents",))
    if any(not item["amount_cents"] and item["tax_cents"] for item in items):
        raise ValueError("An included item cannot have a tax charge.")
    subtotal = sum(item["amount_cents"] for item in items)
    tax = sum(item["tax_cents"] for item in items)
    rate = value.get("tax_rate_bps")
    base = value.get("taxable_base_cents")
    if type(rate) is not int or not 0 <= rate <= 10_000:
        raise ValueError("Confirm the tax rate in basis points (100 basis points = 1%).")
    if type(base) is not int or not 0 <= base <= subtotal:
        raise ValueError("Confirm the taxable base in cents, up to the one-time subtotal.")
    if tax != (base * rate + 5_000) // 10_000:
        raise ValueError("The line taxes must add up to the confirmed rate applied to the taxable base.")
    total = subtotal + tax
    if not 50 <= total < 100_000_000:
        raise ValueError("Confirm a one-time total of at least $0.50 within Stripe's USD limit.")
    return {"items": items, "monthly": monthly, "tax_note": note,
            "subtotal_cents": subtotal, "tax_cents": tax, "total_cents": total,
            "tax_rate_bps": rate, "taxable_base_cents": base}


def sales_tax_label(pricing):
    rate = pricing.get("tax_rate_bps")
    base = pricing.get("taxable_base_cents")
    if rate is None or base is None:
        return "Sales tax"
    return f"Sales tax ({rate / 100:g}% on ${base / 100:,.2f})"


def website_receipt(pricing):
    def money(cents):
        return f"${cents / 100:,.2f}"

    lines = [f'{item["name"]}: {money(item["amount_cents"])}' for item in pricing["items"]]
    lines.extend([
        f'One-time subtotal: {money(pricing["subtotal_cents"])}',
        f'{sales_tax_label(pricing)}: {money(pricing["tax_cents"])} ({pricing["tax_note"]})',
        f'Total paid: {money(pricing["total_cents"])}',
    ])
    if pricing["monthly"]:
        lines.append("Optional monthly services were excluded from this payment.")
    return "\n".join(lines)
