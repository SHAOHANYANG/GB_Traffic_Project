"""Look up reported authority codes using the release's official DfT codebook."""

import csv
from pathlib import Path
import re
import unicodedata


GB = "Great Britain"


def load_authority_names(tables: Path):
    names = {GB: GB, "UNKNOWN": "Unknown authority"}
    path = tables / "official_codebook.csv"
    if path.is_file():
        with path.open(encoding="utf-8-sig", newline="") as source:
            for row in csv.DictReader(source):
                if row["table"] != "collision":
                    continue
                if row["field"] == "local_authority_ons_district":
                    names[row["code"]] = row["label"]
                elif row["field"] == "local_authority_district":
                    names[f"legacy:{row['code']}"] = row["label"]
    return names


def authority_label(code, names):
    if code == GB:
        return "Great Britain — all areas"
    return f"{names[code]} ({code})" if code in names else code


def search_text(value):
    value = "".join(character for character in unicodedata.normalize("NFKD", value)
                    if not unicodedata.combining(character)).casefold()
    return re.sub(r"[^\w]+", " ", value).strip()


def matching_authorities(codes, names, query=""):
    terms = search_text(query).split()
    return sorted((code for code in set(codes) if code != GB
                   and all(term in search_text(f"{names.get(code, '')} {code}") for term in terms)),
                  key=lambda code: (names.get(code, code).casefold(), code))
