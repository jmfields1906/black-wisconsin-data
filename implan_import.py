"""Retrieve and normalize authorized IMPLAN exports for internal Atlas analysis."""

import argparse
import csv
import io
import json
import math
import os
from pathlib import Path
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zipfile import is_zipfile


REPORTS = {
    "industry-detail": ("StudyAreaDataIndustryDetail", ".csv"),
    "area-demographics": ("study-area-data-area-demographics", ".zip"),
}
API_ROOT = "https://api.implan.com"
SOURCE_URL = "https://implan.com/products/add-ons/api/"


class NoRedirect(HTTPRedirectHandler):
    """Keep the authorization header on the documented API host."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def wisconsin_fips(value):
    if value == "55":
        return value
    if re.fullmatch(r"55\d{3}", value):
        suffix = int(value[2:])
        if (1 <= suffix <= 141 and suffix % 2 == 1) or suffix == 78:
            return value
    raise ValueError(f"Expected Wisconsin state or county FIPS, got {value!r}")


def read_export(args):
    observations = []
    keys = set()
    with args.input.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source, strict=True)
        required = {args.value_column}
        required.update(
            column for column in (args.fips_column, args.series_column) if column
        )
        headers = reader.fieldnames or []
        if len(headers) != len(set(headers)):
            raise ValueError("CSV contains duplicate column headers")
        if missing := required.difference(headers):
            raise ValueError(f"Missing CSV columns: {', '.join(sorted(missing))}")
        for row in reader:
            if None in row or any(row[column] is None for column in required):
                raise ValueError(f"Malformed CSV record on line {reader.line_num}")
            fips = wisconsin_fips(args.fips or row[args.fips_column].strip())
            series = row[args.series_column].strip() if args.series_column else ""
            if args.series_column and not series:
                raise ValueError(f"Missing series label on line {reader.line_num}")
            key = fips, series
            if key in keys:
                raise ValueError(f"Duplicate geography and series on line {reader.line_num}")
            keys.add(key)
            raw_value = row[args.value_column].strip()
            value = float(raw_value) if raw_value else None
            if value is not None and not math.isfinite(value):
                raise ValueError(f"Non-finite value on line {reader.line_num}")
            observations.append({
                "fips": fips, "series": series or None, "value": value,
                "status": "available" if value is not None else "not_reported",
            })
    if not observations:
        raise ValueError("CSV contains no observations")
    payload = {
        "source": "IMPLAN",
        "source_url": SOURCE_URL,
        "dataset": args.dataset,
        "model_year": args.year,
        "input_file": args.input.name,
        "metric": args.value_column,
        "unit": args.unit,
        "population": args.population,
        "visibility": "internal",
        "observations": observations,
    }
    with args.output.open("x", encoding="utf-8") as destination:
        json.dump(payload, destination, ensure_ascii=False, indent=2)
        destination.write("\n")
    print(f"Imported {len(observations)} IMPLAN observations for internal use.")


def download_export(args):
    token = os.environ.get("IMPLAN_BEARER_TOKEN", "").strip()
    if not token:
        raise ValueError("Set IMPLAN_BEARER_TOKEN locally using your authorized IMPLAN token")
    if not token.startswith("Bearer "):
        token = f"Bearer {token}"
    if not re.fullmatch(r"Bearer [A-Za-z0-9_.-]+", token):
        raise ValueError("IMPLAN_BEARER_TOKEN contains invalid characters")
    endpoint, extension = REPORTS[args.report]
    if args.output.suffix.lower() != extension:
        raise ValueError(f"This report requires an {extension} output path")
    if args.scheme < 1:
        raise ValueError("The aggregation scheme ID must be positive")
    url = f"{API_ROOT}/api/v1/regions/export/{args.scheme}/{endpoint}"
    query = urlencode({"hashId": args.region_hash_id})
    request = Request(f"{url}?{query}", headers={
        "Authorization": token, "User-Agent": "BlackWisconsinAtlas/1.0",
    })
    try:
        with build_opener(NoRedirect()).open(request, timeout=60) as response:
            data = response.read()
        if extension == ".zip":
            if not is_zipfile(io.BytesIO(data)):
                raise ValueError("IMPLAN did not return a ZIP archive")
        else:
            headers = next(csv.reader(io.StringIO(data.decode("utf-8-sig"))), [])
            if "Industry Code" not in headers or "Total Output" not in headers:
                raise ValueError("IMPLAN did not return the documented industry CSV")
    except HTTPError as exc:
        raise ValueError(f"IMPLAN returned HTTP {exc.code}. Check API access and report identifiers.") from None
    except URLError:
        raise ValueError("Could not reach the IMPLAN API") from None
    with args.output.open("xb") as destination:
        destination.write(data)
    print(f"Saved authorized IMPLAN {args.report} export for internal use.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    ingest = commands.add_parser("import-csv", help="Normalize a locally authorized CSV")
    ingest.add_argument("input", type=Path)
    ingest.add_argument("output", type=Path)
    geography = ingest.add_mutually_exclusive_group(required=True)
    geography.add_argument("--fips", type=wisconsin_fips)
    geography.add_argument("--fips-column")
    ingest.add_argument("--series-column", help="Disambiguate rows with the same geography")
    ingest.add_argument("--value-column", required=True)
    ingest.add_argument("--unit", required=True)
    ingest.add_argument("--population", required=True, help="Measure universe as documented by source")
    ingest.add_argument("--dataset", required=True)
    ingest.add_argument("--year", type=int, required=True, help="IMPLAN model year")
    ingest.set_defaults(run=read_export)

    retrieve = commands.add_parser("download", help="Call an authorized read-only IMPLAN API export")
    retrieve.add_argument("report", choices=REPORTS)
    retrieve.add_argument("output", type=Path)
    retrieve.add_argument("--scheme", type=int, required=True)
    retrieve.add_argument("--region-hash-id", required=True)
    retrieve.set_defaults(run=download_export)
    args = parser.parse_args()
    try:
        args.run(args)
    except (OSError, ValueError, csv.Error) as exc:
        print(f"IMPLAN: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
