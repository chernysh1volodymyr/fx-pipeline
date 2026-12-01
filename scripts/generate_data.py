import argparse
from datetime import UTC, date, datetime, timedelta

import numpy as np
import pandas as pd

from fx import bq

SEED = 42
START, END = date(2026, 5, 1), date(2026, 11, 25)
OUTAGE = date(2026, 10, 14)
COUNTRIES = {"CZ": "CZK", "DE": "EUR", "SK": "EUR", "US": "USD", "UA": "USD"}
CHANNELS = ["paid_social", "paid_search", "organic", "affiliate", "email", "direct", "influencer"]


def ts(d: date, minutes: int) -> datetime:
    return datetime(d.year, d.month, d.day, tzinfo=UTC) + timedelta(minutes=int(minutes))


def build_rates(rng: np.random.Generator) -> pd.DataFrame:
    days = [d.date() for d in pd.date_range(START, END, freq="B")]
    eur = 1.08 + np.cumsum(rng.normal(0, 0.002, len(days)))
    czk = 0.043 + np.cumsum(rng.normal(0, 0.0001, len(days)))
    return pd.concat([
        pd.DataFrame({"rate_date": days, "currency": "EUR", "rate_to_usd": eur.round(4)}),
        pd.DataFrame({"rate_date": days, "currency": "CZK", "rate_to_usd": czk.round(5)}),
    ], ignore_index=True)


def build(until: date = END, shift_country: bool = False, late: bool = False, seed: int = SEED) -> dict:
    rng = np.random.default_rng(seed)
    rates = build_rates(rng)
    last = rates.sort_values("rate_date").groupby("currency").rate_to_usd.last().to_dict()
    last["USD"] = 1.0

    plans = pd.DataFrame({
        "plan_id": [1, 2, 3, 4],
        "plan_name": ["basic", "plus", "pro", "team"],
        "price_usd": [9.99, 19.99, 19.99, 49.99],
    })

    n = 800
    span = (END - START).days + 1
    signup_day = [START + timedelta(days=int(x)) for x in rng.integers(0, span, n)]
    users = pd.DataFrame({
        "user_id": [f"u{i:04d}" for i in range(1, n + 1)],
        "signed_up_at": [ts(d, m) for d, m in zip(signup_day, rng.integers(0, 1440, n))],
        "country": rng.choice(list(COUNTRIES), n, p=[0.3, 0.2, 0.1, 0.2, 0.2]).astype(object),
        "channel": rng.choice(CHANNELS, n, p=[0.25, 0.2, 0.2, 0.1, 0.1, 0.1, 0.05]).astype(object),
    })
    users["updated_at"] = users["signed_up_at"]

    subs, pays, events = [], [], []
    for u in users.itertuples(index=False):
        session_start = u.signed_up_at
        funnel = ["page_view", "pricing_view", "checkout_start"]
        buys = rng.random() < 0.85
        steps = funnel if buys else funnel[: int(rng.integers(1, 3))]
        for k, ev in enumerate(steps):
            events.append((u.user_id, ev, session_start + timedelta(minutes=2 * k), str(rng.choice(["web", "ios", "android"]))))
        if not buys:
            continue
        started = session_start + timedelta(minutes=2 * len(steps) + 1)
        events.append((u.user_id, "purchase", started, "web"))
        rounds = 2 if rng.random() < 0.12 else 1
        for _ in range(rounds):
            plan = int(rng.choice([1, 2, 3, 4], p=[0.5, 0.2, 0.2, 0.1]))
            ccy = COUNTRIES[u.country]
            usd = plans.loc[plans.plan_id == plan, "price_usd"].item()
            price = round(usd / last[ccy], 0 if ccy == "CZK" else 2)
            months = int(rng.geometric(0.15))
            cancelled = started + timedelta(days=30 * months - 1, hours=int(rng.integers(1, 20)))
            if cancelled.date() > END:
                cancelled = None
            sid = f"s{len(subs) + 1:05d}"
            subs.append((sid, u.user_id, plan, started, cancelled, price, ccy))
            paid_at = started
            while paid_at.date() <= END and (cancelled is None or paid_at < cancelled):
                status = "failed" if paid_at.date() == OUTAGE else str(rng.choice(["paid", "failed", "refunded"], p=[0.93, 0.05, 0.02]))
                pays.append((sid, paid_at, price, ccy, status))
                paid_at = paid_at + timedelta(days=30)
            for _ in range(int(rng.poisson(3))):
                s = started + timedelta(days=int(rng.integers(0, 120)), minutes=int(rng.integers(0, 1440)))
                if s.date() > END:
                    continue
                for k in range(int(rng.integers(1, 5))):
                    events.append((u.user_id, "page_view", s + timedelta(minutes=int(rng.integers(0, 25)) * k), "web"))
            if cancelled is None:
                break
            started = cancelled + timedelta(days=int(rng.integers(20, 90)))
            if started.date() > END:
                break

    for k in range(3):
        events.append((users.user_id[k], "page_view", ts(END, 23 * 60 + 50 + k), "ios"))

    subscriptions = pd.DataFrame(subs, columns=["subscription_id", "user_id", "plan_id", "started_at", "cancelled_at", "price", "currency"])
    payments = pd.DataFrame(pays, columns=["subscription_id", "paid_at", "amount", "currency", "status"]).sort_values("paid_at", ignore_index=True)
    payments.insert(0, "payment_id", [f"p{i:06d}" for i in range(1, len(payments) + 1)])
    events = pd.DataFrame(events, columns=["user_id", "event_type", "event_at", "device"]).sort_values("event_at", ignore_index=True)

    czk = payments.index[payments.currency == "CZK"][:2]
    payments.loc[czk, "currency"] = "czk"
    payments = pd.concat([payments, payments.sample(6, random_state=seed)], ignore_index=True)

    if late:
        extra = payments[payments.paid_at.dt.date == END - timedelta(days=3)].head(3).copy()
        extra["payment_id"] = [f"p9{i:05d}" for i in range(len(extra))]
        extra["paid_at"] = extra["paid_at"] + timedelta(hours=2)
        extra["status"] = "paid"
        payments = pd.concat([payments, extra], ignore_index=True)

    if shift_country:
        moved = users.sample(8, random_state=seed + 1).index
        users.loc[moved, "country"] = users.loc[moved, "country"].map({"CZ": "DE", "DE": "CZ", "SK": "CZ", "US": "UA", "UA": "US"})
        users.loc[moved, "updated_at"] = ts(END + timedelta(days=1), 9 * 60)

    cut = pd.Timestamp(until + timedelta(days=1), tz="UTC")
    subscriptions = subscriptions[subscriptions.started_at < cut].copy()
    subscriptions.loc[subscriptions.cancelled_at >= cut, "cancelled_at"] = None
    return {
        "plans": plans,
        "users": users[users.signed_up_at < cut],
        "subscriptions": subscriptions,
        "payments": payments[payments.paid_at < cut],
        "events": events[events.event_at < cut],
        "fx_rates": rates[rates.rate_date <= until],
    }


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--until", type=date.fromisoformat, default=END)
    p.add_argument("--shift-country", action="store_true")
    p.add_argument("--late", action="store_true")
    a = p.parse_args()
    client = bq.client()
    bq.ensure_datasets(client)
    for name, df in build(a.until, a.shift_country, a.late).items():
        n = bq.write_df(client, df, "raw", name)
        print(f"raw.{name:<14} {n:>6} rows")


if __name__ == "__main__":
    main()