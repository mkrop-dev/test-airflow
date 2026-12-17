import os
import subprocess
import sys
from pathlib import Path

import pendulum
from airflow import DAG

try:
    from airflow.providers.standard.operators.python import PythonOperator
except ModuleNotFoundError:
    from airflow.operators.python import PythonOperator


def export_categories():
    script = Path(__file__).with_name("export_talkme_categories.py")
    output_dir = Path(os.environ["TALKME_EXPORT_DIR"])
    output_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            sys.executable,
            str(script),
            "--year",
            "2026",
            "--output",
            str(output_dir / "talkme_categories_2026-11.csv"),
        ],
        check=True,
    )


with DAG(
    dag_id="talkme_categories_export",
    start_date=pendulum.datetime(2026, 12, 17, tz="Europe/Moscow"),
    schedule=None,
    catchup=False,
    max_active_runs=1,
) as dag:
    PythonOperator(
        task_id="export_categories",
        python_callable=export_categories,
        retries=0,
    )
