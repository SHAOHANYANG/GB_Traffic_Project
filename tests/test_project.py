"""Regression checks for filters, sparse outcomes and transactional source updates."""

import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import pandas as pd


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from dashboard_data import select, severity_summary
from analysis import require_reporting_coverage
from regional_trends import compare as compare_regions
from release_snapshot import compare
from trend_statistics import estimate
from update_release import download, release_lock, update


class DashboardChecks(unittest.TestCase):
    def test_missing_source_month_blocks_hotspot_change(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)
            coverage = pd.DataFrame([dict(year=year, month=month, source_status="present_in_final_release")
                                     for year in (2024, 2025) for month in range(1, 13)])
            coverage.iloc[:-1].to_csv(path / "monthly_coverage.csv", index=False)
            with self.assertRaisesRegex(ValueError, "source gaps"):
                require_reporting_coverage(path)
            coverage.to_csv(path / "monthly_coverage.csv", index=False)
            require_reporting_coverage(path)

    def test_incomplete_authority_months_do_not_produce_direction(self):
        rows = [dict(scope="authority", region="A", year=year, month=month, collision_count=100)
                for year in (2024, 2025) for month in range(1, 13)]
        result = compare_regions(pd.DataFrame(rows[:-1]), "test").iloc[0]
        self.assertEqual(result.direction, "incomplete_authority_period")
        self.assertTrue(pd.isna(result.relative_change))

    def test_inclusive_dates_and_unknown_severity_denominator(self):
        frame = pd.DataFrame(dict(collision_date=pd.to_datetime(["2025-01-01", "2025-01-02", "2025-01-02"]),
                                  authority=["A", "A", "B"], ksi=pd.array([1, None, 0], dtype="Int64"),
                                  adjusted_ksi=[1., None, .2]))
        selected = select(frame, "2025-01-01", "2025-01-02", "A")
        summary = severity_summary(selected, "authority").iloc[0]
        self.assertEqual((summary.collision_count, summary.severity_known, summary.recorded_ksi), (2, 1, 1))
        self.assertEqual(summary.ksi_share, 1)
        self.assertGreater(summary.ci_low, 0)
        self.assertTrue(select(frame, "2025-02-01", "2025-02-02", "A").empty)

    def test_seasonal_estimate_recovers_known_year_ratio(self):
        rows = []
        for year in (2024, 2025):
            for month in range(1, 13):
                days = pd.Period(f"{year}-{month:02d}").days_in_month
                rows.append(dict(year=year, month=month, collision_count=days * month * (2 if year == 2025 else 1)))
        result = estimate(pd.DataFrame(rows))
        self.assertAlmostEqual(result["rate_ratio"], 2., places=6)
        self.assertEqual(result["status"], "estimated")
        self.assertEqual(estimate(pd.DataFrame(rows[:-1]))["status"], "incomplete_authority_period")


class UpdateChecks(unittest.TestCase):
    def setUp(self):
        self.work = TemporaryDirectory()
        self.root = Path(self.work.name)

    def tearDown(self):
        self.work.cleanup()

    def test_snapshot_diff_handles_order_revision_and_missing_ids(self):
        before, after = self.root / "before.csv", self.root / "after.csv"
        before.write_text("collision_index,x\nA,1\nB,2\nC,3\n", encoding="utf-8")
        after.write_text("x,collision_index,extra\n3,C,z\n4,A,z\n5,D,z\n", encoding="utf-8")
        result = compare(before, after, self.root)
        self.assertEqual((result["new_ids"], result["changed_ids"], result["ids_missing_from_new"]), (1, 1, 1))
        self.assertEqual(result["fields_added"], ["extra"])

    def test_update_lock_rejects_concurrent_writer_and_releases_after_failure(self):
        lock = self.root / "update.lock"
        with self.assertRaisesRegex(RuntimeError, "controlled"):
            with release_lock(lock):
                with self.assertRaises(FileExistsError):
                    with release_lock(lock):
                        pass
                raise RuntimeError("controlled failure")
        self.assertFalse(lock.exists())

    def test_truncated_download_preserves_target(self):
        class Response(io.BytesIO):
            status = 200

            def getheader(self, key):
                return "100" if key == "Content-Length" else None

        target = self.root / "new.csv"
        with patch("update_release.urlopen", return_value=Response(b"too short")):
            with self.assertRaisesRegex(ValueError, "Downloaded length"):
                download("https://example.test/source.csv", target)
        self.assertFalse(target.exists())
        self.assertFalse(target.with_suffix(".csv.partial").exists())

    def test_failed_pipeline_preserves_current_pointer_and_records_failure(self):
        raw = self.root / "data/raw"
        raw.mkdir(parents=True)
        name = "dft-road-casualty-statistics-collision-1979-latest-published-year.csv"
        source = raw / name
        source.write_text("collision_index,x\nA,1\n", encoding="utf-8")
        sha = hashlib.sha256(source.read_bytes()).hexdigest()
        metadata = self.root / "metadata"
        metadata.mkdir()
        (metadata / "source_manifest.json").write_text(json.dumps([dict(name=name, sha256=sha, url="https://example.test/source.csv")]))
        output = self.root / "outputs"
        output.mkdir()
        (output / "data_quality.json").write_text(json.dumps(dict(snapshot_sha256=sha, max_date="2025-12-31")))
        releases = self.root / "data/releases"
        releases.mkdir()
        pointer = releases / "active.json"
        pointer.write_text(json.dumps(dict(output="../../outputs", raw_directory=str(raw))))
        initial = pointer.read_bytes()

        def get_candidate(url, path):
            path.write_text("collision_index,x\nA,2\n", encoding="utf-8")

        with patch("update_release.download", side_effect=get_candidate), patch("update_release.build", side_effect=subprocess.CalledProcessError(1, "pipeline")):
            with self.assertRaises(subprocess.CalledProcessError):
                update(self.root)
        self.assertEqual(pointer.read_bytes(), initial)
        state = json.loads((releases / "source_state.json").read_text())
        self.assertEqual(state["status"], "failed")
        self.assertEqual(state["active_snapshot_id"], sha)
        self.assertFalse((releases / "update.lock").exists())


if __name__ == "__main__":
    unittest.main()
