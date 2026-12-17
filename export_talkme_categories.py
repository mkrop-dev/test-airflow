import argparse
import csv
import os
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

import requests
from dotenv import load_dotenv
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


REPORT_URL = "https://lcab.talk-me.ru/json/v1.0/chat/report/operatorDialogs"


def collect_categories(value, categories):
    if isinstance(value, list):
        for item in value:
            collect_categories(item, categories)
    elif isinstance(value, dict):
        dialog_id = value.get("dialogId")
        if dialog_id is not None and "startTime" in value:
            category = value.get("questionCategory") or ""
            previous = categories.get(dialog_id, "")
            if previous and category and previous != category:
                raise ValueError(f"Диалог {dialog_id}: в отчёте разные категории")
            categories[dialog_id] = category or previous
            return
        for item in value.values():
            collect_categories(item, categories)


def write_csv(output, categories):
    temporary_path = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8-sig", newline="",
            dir=output.parent, delete=False
        ) as temporary:
            temporary_path = Path(temporary.name)
            writer = csv.writer(temporary)
            writer.writerow(["dialogId", "questionCategory"])
            writer.writerows(sorted(categories.items(), key=lambda row: int(row[0])))
        temporary_path.replace(output)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description="Выгрузка категорий диалогов Talk-Me за ноябрь.")
    parser.add_argument("--year", type=int, default=2026)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    output = args.output or Path(f"talkme_categories_{args.year}-11.csv")

    load_dotenv(Path.cwd() / ".env")
    load_dotenv(Path(__file__).with_name(".env"))
    token = os.getenv("TALKME_API_TOKEN")
    if not token:
        parser.error("Укажите TALKME_API_TOKEN в окружении или в файле .env")

    payload = {
        "dateTimeRange": {
            "start": f"{args.year:04d}-11-01 00:00:00",
            "stop": f"{args.year:04d}-11-30 23:59:59",
        },
        "dateTimeType": "start",
        "withClients": False,
        "withMessages": False,
    }
    retry = Retry(
        total=3, backoff_factor=1,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods={"POST"},
    )
    try:
        with requests.Session() as session:
            session.mount("https://", HTTPAdapter(max_retries=retry))
            response = session.post(
                REPORT_URL, headers={"X-Token": token}, json=payload, timeout=(10, 120),
            )
            response.raise_for_status()
            data = response.json()
        if not isinstance(data, dict) or data.get("success") is not True:
            error = data.get("error") if isinstance(data, dict) else None
            code = error.get("code", "неизвестен") if isinstance(error, dict) else "неизвестен"
            raise ValueError(f"Talk-Me вернул ошибку API (код: {code})")
        result = data.get("result")
        if not isinstance(result, (dict, list)):
            raise ValueError("Неожиданный формат result в ответе Talk-Me")
        categories = {}
        collect_categories(result, categories)
        if not categories:
            print("В ответе отчёта не найдено диалогов. Проверьте период и доступ к отчёту.", file=sys.stderr)
        write_csv(output, categories)
    except (requests.RequestException, ValueError, OSError) as error:
        parser.exit(1, f"Ошибка выгрузки: {error}\n")

    uncategorized = sum(not category for category in categories.values())
    print(f"Файл: {output}. Диалогов: {len(categories)}. Без категории: {uncategorized}.")


if __name__ == "__main__":
    main()
