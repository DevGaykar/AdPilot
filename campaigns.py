"""Performance across a single daily campaign export."""
from datetime import date
from decimal import Decimal, ROUND_HALF_UP


def ratio(numerator, denominator):
    if not denominator:
        return None
    return (Decimal(numerator) / denominator).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def metrics(values):
    impressions, clicks, cost, conversions, revenue = values
    return dict(impressions=impressions, clicks=clicks, cost_inr=cost,
                conversions=conversions, conversion_value_inr=revenue,
                ctr_pct=ratio(100 * clicks, impressions), cpc_inr=ratio(cost, clicks),
                conversion_rate_pct=ratio(100 * conversions, clicks),
                cpa_inr=ratio(cost, conversions), roas=ratio(revenue, cost))


def performance(rows, as_of, lag=0):
    groups = {}
    daily = {}
    seen = set()
    totals = [0] * 5
    for line, row in enumerate(rows, 2):
        try:
            day = date.fromisoformat(row["day"])
            name = row["campaign"].strip()
            impressions, clicks = int(row["impressions"]), int(row["clicks"])
            amounts = [Decimal(row[k]) for k in ("cost_inr", "conversions", "conversion_value_inr")]
            if (None in row or "search_term" in row or not name or day > as_of
                    or (name, day) in seen or not 0 <= clicks <= impressions <= 10**15
                    or any(not x.is_finite() or not 0 <= x <= 10**15 or x.as_tuple().exponent < -6
                           for x in amounts)):
                raise ValueError
        except (ArithmeticError, AttributeError, TypeError, ValueError, KeyError) as exc:
            raise ValueError(f"Invalid input on row {line}") from exc
        seen.add((name, day))
        if (as_of - day).days < lag:
            continue
        group = groups.setdefault(name, [0] * 5)
        bucket = daily.setdefault(day, [0] * 5)
        for i, value in enumerate([impressions, clicks, *amounts]):
            group[i] += value
            bucket[i] += value
            totals[i] += value
    if not seen:
        raise ValueError("No campaign data")
    ordered = sorted(groups, key=lambda name: (-groups[name][2], name))
    return {"totals": metrics(totals),
            "daily": [dict(day=day, **metrics(daily[day])) for day in sorted(daily)],
            "campaigns": [dict(campaign=name, **metrics(groups[name])) for name in ordered]}
