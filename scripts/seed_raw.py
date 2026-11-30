from datetime import UTC, date, datetime, timedelta

import numpy as np
import pandas as pd

from fx import bq

SEED = 42
START, END = date(2026, 8, 1), date(2026, 11, 29)
COUNTRY_CCY = {"CZ": "CZK", "DE": "EUR", "SK": "EUR", "US": "USD", "UA": "USD"}


def build(seed: int = SEED) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    days = pd.date_range(START, END, freq="D").date

    plans = pd.DataFrame({
        "plan_id": [1, 2, 3],
        "plan_name": ["basic", "pro", "team"],
        "price_usd": [9.99, 19.99, 49.99],
    })

    eur = 1.08 + np.cumsum(rng.normal(0, 0.002, len(days)))
    czk = 0.043 + np.cumsum(rng.normal(0, 0.0001, len(days)))
    rates = pd.concat([
        pd.DataFrame({"rate_date": days, "currency": "USD", "rate_to_usd": 1.0}),
        pd.DataFrame({"rate_date": days, "currency": "EUR", "rate_to_usd": eur.round(4)}),
        pd.DataFrame({"rate_date": days, "currency": "CZK", "rate_to_usd": czk.round(5)}),
    ], ignore_index=True)
    rate = {(r.rate_date, r.currency): r.rate_to_usd for r in rates.itertuples()}

    n_users = 300
    countries = rng.choice(list(COUNTRY_CCY), n_users, p=[0.3, 0.2, 0.1, 0.2, 0.2])
    offsets = rng.integers(0, 106, n_users)
    users = pd.DataFrame({
        "user_id": [f"u{i:03d}" for i in range(1, n_users + 1)],
        "country": countries.astype(object),
        "signup_at": [
            datetime(2026, 8, 1, tzinfo=UTC) + timedelta(days=int(o), minutes=int(m))
            for o, m in zip(offsets, rng.integers(0, 1440, n_users))
        ],
    })

    rows = []
    for u, ctry, signup in users.itertuples(index=False):
        plan = int(rng.choice([1, 2, 3], p=[0.6, 0.3, 0.1]))
        ccy = COUNTRY_CCY[ctry]
        paid_at = signup
        while paid_at.date() <= END:
            usd = plans.loc[plans.plan_id == plan, "price_usd"].item()
            status = rng.choice(["paid", "failed", "refunded"], p=[0.92, 0.06, 0.02])
            rows.append({
                "user_id": u,
                "plan_id": plan,
                "paid_at": paid_at,
                "amount": round(usd / rate[(paid_at.date(), ccy)], 2),
                "currency": ccy,
                "status": str(status),
            })
            if rng.random() > 0.85:
                break
            paid_at = paid_at + timedelta(days=30)

    payments = pd.DataFrame(rows).sort_values("paid_at", ignore_index=True)
    payments.insert(0, "payment_id", [f"p{i:05d}" for i in range(1, len(payments) + 1)])

    czk_rows = payments.index[payments.currency == "CZK"][:2]
    payments.loc[czk_rows, "currency"] = "czk"
    payments = pd.concat([payments, payments.sample(4, random_state=seed)], ignore_index=True)
    users.loc[users.sample(3, random_state=seed).index, "country"] = None

    return {"plans": plans, "fx_rates": rates, "users": users, "payments": payments}


def main() -> None:
    client = bq.client()
    bq.ensure_datasets(client)
    for name, df in build().items():
        n = bq.write_df(client, df, "raw", name)
        print(f"raw.{name:<9} {n:>5} rows")


if __name__ == "__main__":
    main()