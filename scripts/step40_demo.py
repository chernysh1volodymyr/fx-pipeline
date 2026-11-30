from datetime import date

from google.cloud.bigquery import ScalarQueryParameter as P

from fx import bq

COUNT_UNSAFE = "select count(*) as n from `{users}` where country = '{country}'"
COUNT_SAFE = "select count(*) as n from `{users}` where country = @country"
PAYMENTS = """
select date(p.paid_at) as day, p.amount, r.rate_to_usd
from `{payments}` as p
join `{rates}` as r
  on r.rate_date = date(p.paid_at) and r.currency = upper(p.currency)
where p.status = @status and date(p.paid_at) >= @since
"""


def injection_demo(client) -> None:
    users = bq.table_id(client, "raw", "users")
    attack = "CZ' or '1'='1"
    honest = bq.query_df(client, COUNT_SAFE.format(users=users), [P("country", "STRING", "CZ")])
    unsafe = bq.query_df(client, COUNT_UNSAFE.format(users=users, country=attack))
    safe = bq.query_df(client, COUNT_SAFE.format(users=users), [P("country", "STRING", attack)])
    print(f"CZ, parameter      {honest.n.item():>4}")
    print(f"attack, f-string   {unsafe.n.item():>4}")
    print(f"attack, parameter  {safe.n.item():>4}")


def daily_revenue(client, since: date):
    sql = PAYMENTS.format(
        payments=bq.table_id(client, "raw", "payments"),
        rates=bq.table_id(client, "raw", "fx_rates"),
    )
    df = bq.query_df(client, sql, [P("status", "STRING", "paid"), P("since", "DATE", since)])
    df["amount_usd"] = df["amount"] * df["rate_to_usd"]
    out = df.groupby("day", as_index=False).agg(
        payments=("amount_usd", "size"),
        revenue_usd=("amount_usd", "sum"),
    )
    out["revenue_usd"] = out["revenue_usd"].round(2)
    return out


def main() -> None:
    client = bq.client()
    injection_demo(client)
    out = daily_revenue(client, date(2026, 9, 1))
    n = bq.write_df(client, out, "mart", "daily_revenue_usd")
    print(f"mart.daily_revenue_usd  {n} rows, revenue {out.revenue_usd.sum():,.2f} USD")


if __name__ == "__main__":
    main()