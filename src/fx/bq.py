import os

import pandas as pd
from dotenv import load_dotenv
from google.cloud import bigquery

load_dotenv()

DATASETS = ("raw", "mart")


def client() -> bigquery.Client:
    project = os.getenv("GCP_PROJECT")
    if not project:
        raise RuntimeError("GCP_PROJECT is not set")
    return bigquery.Client(project=project, location=os.getenv("BQ_LOCATION", "EU"))


def table_id(bq: bigquery.Client, dataset: str, table: str) -> str:
    if dataset not in DATASETS:
        raise ValueError(f"unknown dataset: {dataset}")
    return f"{bq.project}.{dataset}.{table}"


def ensure_datasets(bq: bigquery.Client) -> None:
    for name in DATASETS:
        ds = bigquery.Dataset(f"{bq.project}.{name}")
        ds.location = bq.location
        bq.create_dataset(ds, exists_ok=True)
        
def query_df(bq: bigquery.Client, sql: str, params: list | None = None) -> pd.DataFrame:
    cfg = bigquery.QueryJobConfig(query_parameters=params or [])
    return bq.query(sql, job_config=cfg).to_dataframe(create_bqstorage_client=False)


def write_df(bq: bigquery.Client, df: pd.DataFrame, dataset: str, table: str) -> int:
    tid = table_id(bq, dataset, table)
    cfg = bigquery.LoadJobConfig(write_disposition="WRITE_TRUNCATE")
    bq.load_table_from_dataframe(df, tid, job_config=cfg).result()
    return bq.get_table(tid).num_rows