import matplotlib.pyplot as plt
import pandas as pd

from fx import bq

SQL = """
select paid_at, amount, upper(trim(currency)) as currency, status
from `{payments}`
"""


def load():
    client = bq.client()
    return bq.query_df(client, SQL.format(payments=bq.table_id(client, "raw", "payments")))


def plot(df) -> None:
    df["day"] = df["paid_at"].dt.date
    print("mean amount:", round(df["amount"].mean(), 2), "| median:", df["amount"].median())
    fig, ax = plt.subplots(1, 3, figsize=(16, 4.5))
    ax[0].hist(df["amount"], bins=60)
    ax[0].set_title("amount: все валюты вместе")
    days = pd.date_range(df["day"].min(), df["day"].max()).date
    daily = df[df["status"] == "paid"].groupby("day").size().reindex(days, fill_value=0)
    ax[1].plot(daily.index, daily.values)
    ax[1].set_title("оплаченные платежи в день")
    ax[1].tick_params(axis="x", rotation=45)
    df.boxplot(column="amount", by="currency", ax=ax[2])
    ax[2].set_yscale("log")
    ax[2].set_title("amount по валютам, лог-шкала")
    fig.suptitle("")
    fig.tight_layout()
    fig.savefig("practice/step41_plots.png", dpi=120)
    print("saved practice/step41_plots.png")


if __name__ == "__main__":
    plot(load())