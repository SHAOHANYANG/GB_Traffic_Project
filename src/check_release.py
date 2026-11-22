"""Check the DfT collision file for release or revision signals."""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def release_headers(url):
    headers = {"Accept-Encoding": "identity"}
    method = "HEAD"
    try:
        response = urlopen(Request(url, method=method, headers=headers), timeout=15)
    except HTTPError as error:
        if error.code not in (405, 501):
            raise
        error.close()
        method = "GET range probe"
        response = urlopen(Request(url, headers={**headers, "Range": "bytes=0-0"}), timeout=15)
    with response:
        size = response.getheader("Content-Length")
        if response.status == 206:
            # Content-Length on a partial response is the range length, not object size.
            size = (response.getheader("Content-Range") or "").rsplit("/", 1)[-1]
        return dict(bytes_published=int(size) if size and size.isdecimal() else None,
                    etag=response.getheader("ETag"), last_modified=response.getheader("Last-Modified"),
                    check_method=method)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("log", type=Path)
    args = parser.parse_args()
    snapshot = next(row for row in json.loads(args.manifest.read_text(encoding="utf-8"))
                    if row["name"].endswith("collision-1979-latest-published-year.csv"))
    result = dict(checked_at=datetime.now(timezone.utc).isoformat(), active_snapshot_sha256=snapshot["sha256"],
                  url=snapshot["url"], bytes_in_snapshot=snapshot["bytes"])
    try:
        result.update(release_headers(snapshot["url"]))
        result.update(status="check_succeeded", successful_at=datetime.now(timezone.utc).isoformat())
        result["follow_up"] = ("download_and_compare_sha256" if result["bytes_published"] != snapshot["bytes"]
                               else "same_size_only; compare ETag history or download to verify revisions")
    except OSError as exc:
        result.update(status="check_failed", error=str(exc))
    args.log.parent.mkdir(parents=True, exist_ok=True)
    with args.log.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(result) + "\n")
    print(result)
    return int(result["status"] == "check_failed")


if __name__ == "__main__":
    raise SystemExit(main())
