"""Refresh the public directory of interventional trials recruiting at Wisconsin sites."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

API_URL = "https://clinicaltrials.gov/api/v2/studies"
SOURCE_URL = "https://clinicaltrials.gov/data-api/about-api/study-data-structure"
FIELDS = ",".join((
    "NCTId", "BriefTitle", "Condition", "StudyType", "OverallStatus",
    "LastUpdatePostDate", "LocationFacility", "LocationCity", "LocationState",
    "LocationCountry", "LocationZip", "LocationStatus",
))
QUERY = {
    "query.locn": "Wisconsin",
    "filter.overallStatus": "RECRUITING",
    "fields": FIELDS,
    "pageSize": 250,
    "countTotal": "true",
}


def fetch_pages():
    """Yield all matching public registry records, following next-page tokens."""
    tokens = set()
    token = None
    while True:
        params = dict(QUERY)
        if token:
            params["pageToken"] = token
        request = Request(
            API_URL + "?" + urlencode(params),
            headers={"Accept": "application/json", "User-Agent": "FieldsInstitutePublicTrialDirectory/1.0"},
        )
        with urlopen(request, timeout=45) as response:
            payload = json.load(response)
        studies = payload.get("studies")
        if not isinstance(studies, list):
            raise ValueError("ClinicalTrials.gov did not return a studies list.")
        yield from studies
        token = payload.get("nextPageToken")
        if not token:
            return
        if token in tokens:
            raise ValueError("ClinicalTrials.gov repeated a page token.")
        tokens.add(token)


def directory(studies):
    rows = {}
    for study in studies:
        record = study.get("protocolSection", {})
        identity = record.get("identificationModule", {})
        nct_id = identity.get("nctId", "")
        status = record.get("statusModule", {})
        kind = record.get("designModule", {}).get("studyType")
        if not re.fullmatch(r"NCT[0-9]{8}", nct_id) or not identity.get("briefTitle"):
            raise ValueError("ClinicalTrials.gov returned a study without a usable ID or title.")
        if status.get("overallStatus") != "RECRUITING" or kind != "INTERVENTIONAL":
            continue
        for site in record.get("contactsLocationsModule", {}).get("locations", []):
            if site.get("state") != "Wisconsin" or site.get("country") != "United States":
                continue
            if site.get("status") != "RECRUITING":
                continue
            facility = site.get("facility", "").strip()
            city = site.get("city", "").strip()
            postal = site.get("zip", "").strip()
            key = (nct_id, facility.casefold(), city.casefold(), postal)
            rows[key] = {
                "nct_id": nct_id,
                "title": identity["briefTitle"],
                "conditions": record.get("conditionsModule", {}).get("conditions", []),
                "study_type": kind,
                "facility": facility,
                "city": city,
                "state": site["state"],
                "postal_code": postal,
                "site_status": site["status"],
                "study_status": status["overallStatus"],
                "last_updated": status.get("lastUpdatePostDateStruct", {}).get("date"),
                "study_url": "https://clinicaltrials.gov/study/" + nct_id,
            }
    return sorted(rows.values(), key=lambda row: (
        row["city"].casefold(), row["title"].casefold(), row["nct_id"], row["facility"].casefold(),
    ))


def write_snapshot(path, rows):
    data = {
        "source_url": SOURCE_URL,
        "api_url": API_URL + "?" + urlencode(QUERY),
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "study_count": len({row["nct_id"] for row in rows}),
        "site_count": len(rows),
        "scope": "Interventional trials whose overall registry status and Wisconsin, United States site status both say recruiting. Counts are unique trials and trial–site listings.",
        "race_note": "Directory coverage includes all eligible participants. Public study-level race results cannot establish the number of Black participants at Wisconsin sites.",
        "rows": rows,
    }
    temp_path = None
    try:
        with NamedTemporaryFile(
            dir=path.parent, prefix=".trials-", suffix=".json", delete=False, mode="w", encoding="utf-8",
        ) as output:
            temp_path = Path(output.name)
            json.dump(data, output, ensure_ascii=False, indent=2)
            output.write("\n")
        temp_path.replace(path)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("trials_wisconsin.json"))
    args = parser.parse_args()
    try:
        rows = directory(fetch_pages())
        if not rows:
            raise ValueError("No Wisconsin recruiting sites returned. Check the live registry before replacing the snapshot.")
        data = write_snapshot(args.output, rows)
    except (HTTPError, URLError, OSError, ValueError) as error:
        parser.exit(1, f"ClinicalTrials.gov refresh failed: {error}\n")
    print(f"Wrote {data['study_count']} trials and {data['site_count']} trial–site listings to {args.output}")


if __name__ == "__main__":
    main()
