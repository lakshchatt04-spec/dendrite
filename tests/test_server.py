from __future__ import annotations

import csv
import io
import json
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import numpy as np

import dendrite.server as server_module
from dendrite.analysis import analyze_image as core_analyze_image
from dendrite.analysis import to_png_bytes
from dendrite.calibration import (
    MORPHOLOGY_METRIC_KEYS,
    apply_quality_gates,
    calibration_uncertainty_pct,
    gated_features,
    gated_metrics,
    parse_calibration,
    quality_view,
    validate_calibration,
)
from dendrite.sample import synthetic_core_array
from dendrite.server import DendriteHandler, _json_safe, sample_png

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
BOUNDARY = "----dendrite-test-boundary"


def multipart_body(
    fields: dict[str, str],
    file_field: str,
    filename: str,
    file_bytes: bytes,
    content_type: str = "image/png",
) -> tuple[bytes, str]:
    chunks: list[bytes] = []
    for name, value in fields.items():
        chunks.append(
            (
                f"--{BOUNDARY}\r\n"
                f'Content-Disposition: form-data; name="{name}"\r\n\r\n'
                f"{value}\r\n"
            ).encode("utf-8")
        )
    chunks.append(
        (
            f"--{BOUNDARY}\r\n"
            f'Content-Disposition: form-data; name="{file_field}"; filename="{filename}"\r\n'
            f"Content-Type: {content_type}\r\n\r\n"
        ).encode("utf-8")
    )
    chunks.append(file_bytes)
    chunks.append(b"\r\n")
    chunks.append(f"--{BOUNDARY}--\r\n".encode("utf-8"))
    return b"".join(chunks), f"multipart/form-data; boundary={BOUNDARY}"


class CalibrationContractTests(unittest.TestCase):
    def test_parse_calibration_normalizes_form_and_settings_inputs(self) -> None:
        parsed = parse_calibration(
            {
                "um_per_px": "0.65",
                "scale_bar_px": "100",
                "scale_bar_confidence": "HIGH",
                "bar_masked": "true",
            },
            {"um_per_px": 1.0, "scale_bar_px": 20},
        )
        self.assertEqual(
            parsed,
            {
                "um_per_px": 0.65,
                "scale_bar_px": 100.0,
                "scale_bar_confidence": "high",
                "bar_masked": True,
            },
        )

    def test_parse_calibration_rejects_bad_inputs(self) -> None:
        for values in (
            {"scale_bar_px": 0},
            {"scale_bar_px": "many"},
            {"scale_bar_confidence": "maybe"},
            {"bar_masked": "perhaps"},
            {"um_per_px": float("nan")},
        ):
            with self.subTest(values=values):
                with self.assertRaises(ValueError):
                    validate_calibration(values)

    def test_uncertainty_is_relative_bar_edge_error(self) -> None:
        self.assertEqual(calibration_uncertainty_pct(100), 1.0)
        self.assertEqual(calibration_uncertainty_pct(50), 2.0)
        self.assertIsNone(calibration_uncertainty_pct(None))
        self.assertIsNone(calibration_uncertainty_pct(0))

    def test_quality_view_falls_back_and_applies_gates(self) -> None:
        class Result:
            metrics = {
                "dendrite_area_fraction": 0.98,
                "feature_count": 2,
                "image_area_um2": 100.0,
                "image_area_px2": 400.0,
                "branch_width": {"mean_px": 8.0, "mean_um": 4.0},
            }
            features = [{"branch_width_px": 8.0, "branch_width_um": 4.0}]
            distributions = {"branch_width_px": [8.0]}

        calibration = {
            "um_per_px": 0.5,
            "scale_bar_px": 100,
            "scale_bar_confidence": "low",
            "bar_masked": False,
        }
        view = quality_view(Result(), calibration)
        self.assertIn("merged_saturated", view.flags)
        self.assertIn("bar_contamination", view.flags)
        self.assertIn("calibration_low_confidence", view.flags)
        self.assertTrue(view.suppress_morphology)
        self.assertTrue(view.withhold_physical)
        self.assertEqual(view.uncertainty_pct, 1.0)

        payload = {
            "metrics": Result.metrics,
            "features": Result.features,
            "distributions": Result.distributions,
        }
        gated = apply_quality_gates(payload, view)
        self.assertIsNone(gated["metrics"]["image_area_um2"])
        self.assertEqual(gated["metrics"]["image_area_px2"], 400.0)
        self.assertTrue(
            all(value is None for value in gated["metrics"]["branch_width"].values())
        )
        self.assertEqual(gated["quality_flags"], view.flags)
        self.assertEqual(gated["calibration_uncertainty_pct"], 1.0)

        self.assertTrue(
            all(value is None for value in gated_features(Result.features, view)[0].values())
        )
        self.assertIsNone(gated["distributions"]["branch_width_px"])
        self.assertEqual(gated["metrics"]["dendrite_area_fraction"], 0.98)
        self.assertEqual(gated_metrics(Result.metrics, view)["image_area_px2"], 400.0)

    def test_core_flags_are_authoritative(self) -> None:
        class Result:
            quality_flags = ["merged_saturated"]
            calibration_uncertainty_pct = 2.0
            quality_detail = {"source": "analysis"}
            metrics = {"dendrite_area_fraction": 0.2, "feature_count": 100}
            distributions = {}
            features = []

        view = quality_view(
            Result(),
            {
                "scale_bar_px": 100,
                "scale_bar_confidence": "high",
                "bar_masked": True,
            },
        )
        self.assertEqual(view.flags, ["merged_saturated"])
        self.assertEqual(view.uncertainty_pct, 2.0)
        self.assertEqual(view.detail, {"source": "analysis"})
        self.assertTrue(view.suppress_morphology)
        self.assertFalse(view.withhold_physical)


    def test_quality_view_inherits_suppression_without_calibration(self) -> None:
        class Result:
            quality_flags = None
            calibration_uncertainty_pct = None
            quality_detail = {
                "source": "analysis",
                "propagated_saturation": True,
                "saturation_reason": "propagated_saturation",
                "physical_units_withheld": True,
                "suppressed_fields": {
                    "metrics": list(MORPHOLOGY_METRIC_KEYS),
                    "features": [],
                    "distributions": [],
                },
            }
            metrics = {
                "dendrite_area_fraction": 0.2,
                "feature_count": 100,
                "branch_width": {"mean_px": 8.0, "mean_um": 4.0},
                "image_area_um2": 100.0,
            }
            features: list[dict[str, object]] = []
            distributions: dict[str, object] = {}

        view = quality_view(Result())
        self.assertIsNone(view.flags)
        self.assertTrue(view.suppress_morphology)
        self.assertTrue(view.withhold_physical)
        self.assertTrue(view.detail["propagated_saturation"])

        gated = apply_quality_gates(
            {
                "metrics": Result.metrics,
                "features": Result.features,
                "distributions": Result.distributions,
            },
            view,
        )
        self.assertIsNone(gated["quality_flags"])
        self.assertTrue(
            all(value is None for value in gated["metrics"]["branch_width"].values())
        )
        self.assertIsNone(gated["metrics"]["image_area_um2"])


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), DendriteHandler)
        cls.base_url = f"http://127.0.0.1:{cls.server.server_address[1]}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def get(self, path: str) -> tuple[bytes, object]:
        with urlopen(f"{self.base_url}{path}") as response:
            return response.read(), response.headers

    def post(self, path: str, body: bytes, content_type: str) -> tuple[bytes, object]:
        request = Request(
            f"{self.base_url}{path}",
            data=body,
            headers={"Content-Type": content_type},
            method="POST",
        )
        with urlopen(request) as response:
            return response.read(), response.headers

    def wait_for_job(self, status_url: str) -> dict:
        # Opt-in uncertainty jobs re-run segmentation 11 times, so allow enough
        # time for those jobs on a loaded machine before declaring a timeout.
        for _ in range(400):
            raw, _ = self.get(status_url)
            job = json.loads(raw)
            if job["status"] == "complete":
                return job
            if job["status"] == "error":
                self.fail(f"Job failed: {job['error']}")
            time.sleep(0.05)
        self.fail("Job did not complete in time")

    def test_static_and_metadata_endpoints(self) -> None:
        html, _ = self.get("/")
        self.assertIn(b"Dendrite", html)

        css, _ = self.get("/styles.css")
        self.assertIn(b"--accent", css)

        javascript, _ = self.get("/app.js")
        self.assertIn(b"SETTINGS_SCHEMA", javascript)

        mock, _ = self.get("/mock-api.js")
        self.assertIn(b"DENDRITE_REQUEST", mock)

        health = json.loads(self.get("/api/health")[0])
        self.assertEqual(health, {"status": "ok", "version": 1})

        defaults_payload = json.loads(self.get("/api/defaults")[0])
        self.assertEqual(defaults_payload["version"], 1)
        self.assertEqual(defaults_payload["defaults"]["polarity"], "bright")
        self.assertEqual(defaults_payload["defaults"]["background_method"], "rolling_ball")
        self.assertEqual(defaults_payload["default_preset"], "validated")
        preset = defaults_payload["presets"]["validated"]
        self.assertEqual(preset["background_method"], "rolling_ball")
        self.assertEqual(preset["min_feature_size_px"], 50)
        self.assertNotIn("polarity", preset)
        self.assertEqual(
            defaults_payload["calibration"]["scale_bar_confidence"], "none"
        )

        sample, headers = self.get("/api/sample.png?seed=7")
        self.assertEqual(sample[:8], PNG_MAGIC)
        self.assertEqual(headers["Content-Type"], "image/png")

    def test_analyze_and_download_flow(self) -> None:
        body, content_type = multipart_body(
            {
                "source_name": "dendrite_sample.png",
                "settings": json.dumps(
                    {
                        "polarity": "bright",
                        "background_method": "rolling_ball",
                        "background_radius_px": 24,
                        "min_feature_size_px": 20,
                        "fill_holes": True,
                    }
                ),
            },
            "image",
            "dendrite_sample.png",
            sample_png(seed=3),
        )

        raw, _ = self.post("/api/analyze", body, content_type)
        queued = json.loads(raw)
        self.assertEqual(queued["status"], "queued")
        self.assertTrue(queued["status_url"].startswith("/api/jobs/"))
        self.assertEqual(queued["poll_ms"], 400)

        job = self.wait_for_job(queued["status_url"])
        self.assertGreater(job["result"]["metrics"]["feature_count"], 0)
        self.assertIn("overlay.png", job["artifacts"])
        self.assertIn("plots/area_fraction.png", job["artifacts"])
        self.assertTrue(job["report_url"].startswith("/api/jobs/"))
        self.assertEqual(job["image"]["name"], "dendrite_sample.png")

        report, headers = self.get(job["report_url"])
        self.assertEqual(report[:2], b"PK")
        self.assertIn("attachment", headers["Content-Disposition"])
        self.assertIn("dendrite_sample_dendrite_report.zip", headers["Content-Disposition"])

        overlay, _ = self.get(job["artifacts"]["overlay.png"])
        self.assertEqual(overlay[:8], PNG_MAGIC)

        plot, _ = self.get(job["artifacts"]["plots/area_fraction.png"])
        self.assertEqual(plot[:8], PNG_MAGIC)

        csv_bytes, csv_headers = self.get(job["artifacts"]["summary.csv"])
        self.assertIn(b"metric,value", csv_bytes)
        self.assertIn("text/csv", csv_headers["Content-Type"])
        self.assertIn("charset=utf-8", csv_headers["Content-Type"])

    def submit_job(
        self, fields: dict[str, str], image_bytes: bytes | None = None
    ) -> dict:
        body, content_type = multipart_body(
            fields,
            "image",
            "sample.png",
            sample_png(seed=3) if image_bytes is None else image_bytes,
        )
        raw, _ = self.post("/api/analyze", body, content_type)
        return self.wait_for_job(json.loads(raw)["status_url"])

    def test_calibration_fields_reach_api_and_report(self) -> None:
        job = self.submit_job(
            {
                "settings": json.dumps(
                    {
                        "background_method": "rolling_ball",
                        "min_feature_size_px": 20,
                        "um_per_px": 0.5,
                    }
                ),
                "scale_bar_px": "100",
                "scale_bar_confidence": "low",
                "bar_masked": "false",
            }
        )
        result = job["result"]
        self.assertIn("calibration_low_confidence", result["quality_flags"])
        self.assertIn("bar_contamination", result["quality_flags"])
        self.assertEqual(result["calibration_uncertainty_pct"], 1.0)
        self.assertIsInstance(result["quality_detail"], dict)
        self.assertIsNone(result["metrics"]["image_area_um2"])
        self.assertIsNotNone(result["metrics"]["image_area_px2"])
        self.assertIn("quality.json", job["artifacts"])

        quality_bytes, _ = self.get(job["artifacts"]["quality.json"])
        self.assertEqual(json.loads(quality_bytes)["quality_flags"], result["quality_flags"])

    def test_calibration_keys_in_settings_are_accepted(self) -> None:
        job = self.submit_job(
            {
                "settings": json.dumps(
                    {
                        "background_method": "rolling_ball",
                        "min_feature_size_px": 20,
                        "um_per_px": 0.5,
                        "scale_bar_px": 100,
                        "scale_bar_confidence": "high",
                        "bar_masked": True,
                    }
                )
            }
        )
        result = job["result"]
        self.assertNotIn("calibration_low_confidence", result["quality_flags"])
        self.assertEqual(result["calibration_uncertainty_pct"], 1.0)
        self.assertIsNotNone(result["metrics"]["image_area_um2"])

    def test_baseline_saturation_is_not_an_http_field(self) -> None:
        body, content_type = multipart_body(
            {"settings": json.dumps({"baseline_saturation": True})},
            "image",
            "sample.png",
            sample_png(seed=3),
        )
        request = Request(
            f"{self.base_url}/api/analyze",
            data=body,
            headers={"Content-Type": content_type},
            method="POST",
        )
        with self.assertRaises(HTTPError) as context:
            urlopen(request)
        self.assertEqual(context.exception.code, 400)
        payload = json.loads(context.exception.read())
        self.assertEqual(payload["error"]["code"], "invalid_settings")
        context.exception.close()

    def test_neighbourhood_uncertainty_is_opt_in(self) -> None:
        job = self.submit_job({})
        self.assertIsNone(job["result"]["neighbourhood_uncertainty"])
        self.assertNotIn("uncertainty.json", job["artifacts"])
        self.assertNotIn("uncertainty.csv", job["artifacts"])

    def test_neighbourhood_uncertainty_reaches_api_and_report(self) -> None:
        job = self.submit_job(
            {
                "settings": json.dumps(
                    {"background_method": "rolling_ball", "min_feature_size_px": 20}
                ),
                "include_uncertainty": "true",
            }
        )
        uncertainty = job["result"]["neighbourhood_uncertainty"]
        self.assertIsNotNone(uncertainty)
        self.assertEqual(uncertainty["baseline_variant"], "baseline")
        self.assertEqual(len(uncertainty["runs"]), 11)
        area = uncertainty["metrics"]["area_fraction"]
        for key in ("median", "q1", "q3", "max_abs_relative_change", "tolerance"):
            self.assertIn(key, area)
        self.assertIn("feature_count", uncertainty["metrics"])
        self.assertIn("uncertainty.json", job["artifacts"])
        self.assertIn("uncertainty.csv", job["artifacts"])

        artifact = json.loads(self.get(job["artifacts"]["uncertainty.json"])[0])
        self.assertEqual(artifact["metrics"]["area_fraction"]["median"], area["median"])

    def test_uncertainty_detail_reaches_payload_and_artifacts(self) -> None:
        image, _, _ = synthetic_core_array(
            shape=(128, 128), rows=3, cols=3, spacing=32, radius=6
        )
        image_bytes = to_png_bytes(image)
        settings = {"background_method": "rolling_ball", "min_feature_size_px": 20}

        flagged = self.submit_job(
            {
                "settings": json.dumps(settings),
                "include_uncertainty": "true",
            },
            image_bytes,
        )
        detail = flagged["result"]["quality_detail"]
        self.assertTrue(detail["unstable_feature_count"])
        self.assertEqual(
            detail["unstable_feature_count_max_abs_relative_change"], 1.0
        )

        quality = json.loads(self.get(flagged["artifacts"]["quality.json"])[0])
        self.assertTrue(quality["quality_detail"]["unstable_feature_count"])
        summary = dict(
            (row[0], row[1] if len(row) > 1 else "")
            for row in csv.reader(
                io.StringIO(self.get(flagged["artifacts"]["summary.csv"])[0].decode())
            )
        )
        self.assertEqual(summary["quality_detail.unstable_feature_count"], "True")
        self.assertEqual(
            summary["quality_detail.unstable_feature_count_max_abs_relative_change"],
            "1.0",
        )

        # A subsequent job without opt-in must not inherit the diagnostic.
        plain = self.submit_job({"settings": json.dumps(settings)}, image_bytes)
        self.assertNotIn("unstable_feature_count", plain["result"]["quality_detail"])
        plain_quality = json.loads(self.get(plain["artifacts"]["quality.json"])[0])
        self.assertNotIn(
            "unstable_feature_count", plain_quality["quality_detail"]
        )
        plain_summary = dict(
            (row[0], row[1] if len(row) > 1 else "")
            for row in csv.reader(
                io.StringIO(self.get(plain["artifacts"]["summary.csv"])[0].decode())
            )
        )
        self.assertNotIn("quality_detail.unstable_feature_count", plain_summary)

    def test_no_calibration_inherited_saturation_gates_api_and_report(self) -> None:
        server_module._supported_calibration_kwargs()

        def analyze_with_inherited(image: bytes, **overrides: object) -> object:
            overrides.pop("baseline_saturation", None)
            return core_analyze_image(image, baseline_saturation=True, **overrides)

        with patch.object(server_module, "analyze_image", analyze_with_inherited):
            job = self.submit_job({})

        result = job["result"]
        self.assertIsNone(result["quality_flags"])
        detail = result["quality_detail"]
        self.assertTrue(detail["propagated_saturation"])
        self.assertEqual(detail["saturation_reason"], "propagated_saturation")
        for key in MORPHOLOGY_METRIC_KEYS:
            value = result["metrics"][key]
            self.assertTrue(
                all(item is None for item in value.values())
                if isinstance(value, dict)
                else value is None,
                key,
            )
        self.assertIsNone(result["metrics"]["image_area_um2"])

        quality = json.loads(self.get(job["artifacts"]["quality.json"])[0])
        self.assertIsNone(quality["quality_flags"])
        self.assertTrue(quality["gating"]["suppress_morphology"])
        self.assertTrue(quality["gating"]["withhold_physical_units"])
        self.assertTrue(quality["quality_detail"]["propagated_saturation"])

        summary = dict(
            (row[0], row[1] if len(row) > 1 else "")
            for row in csv.reader(
                io.StringIO(self.get(job["artifacts"]["summary.csv"])[0].decode())
            )
        )
        for key in (
            "branch_width.mean_px",
            "matrix_gap_width.mean_px",
            "nearest_core_spacing.mean_px",
            "voronoi_core_spacing.mean_px",
            "density_pdas_px",
            "image_area_um2",
        ):
            self.assertEqual(summary[key], "", key)

    def test_invalid_include_uncertainty_returns_documented_error(self) -> None:
        body, content_type = multipart_body(
            {"include_uncertainty": "maybe"},
            "image",
            "sample.png",
            sample_png(seed=1),
        )
        request = Request(
            f"{self.base_url}/api/analyze",
            data=body,
            headers={"Content-Type": content_type},
            method="POST",
        )
        with self.assertRaises(HTTPError) as context:
            urlopen(request)
        self.assertEqual(context.exception.code, 400)
        payload = json.loads(context.exception.read())
        self.assertEqual(payload["error"]["code"], "invalid_request")
        context.exception.close()

    def test_core_quality_flags_are_published_and_gated(self) -> None:
        def analyze_with_flags(image: bytes, **overrides: object) -> object:
            result = core_analyze_image(image, **overrides)
            result.quality_flags = ["merged_saturated"]
            result.calibration_uncertainty_pct = 2.0
            result.quality_detail = {"source": "analysis"}
            return result

        server_module._supported_calibration_kwargs()
        with patch.object(server_module, "analyze_image", analyze_with_flags):
            job = self.submit_job(
                {
                    "settings": json.dumps(
                        {
                            "background_method": "rolling_ball",
                            "min_feature_size_px": 20,
                            "um_per_px": 0.5,
                        }
                    ),
                    "scale_bar_px": "50",
                    "scale_bar_confidence": "high",
                    "bar_masked": "true",
                }
            )
        result = job["result"]
        self.assertEqual(result["quality_flags"], ["merged_saturated"])
        self.assertEqual(result["calibration_uncertainty_pct"], 2.0)
        self.assertEqual(result["quality_detail"], {"source": "analysis"})
        self.assertTrue(
            all(value is None for value in result["metrics"]["branch_width"].values())
        )
        self.assertTrue(
            all(value is None for value in result["metrics"]["matrix_gap_width"].values())
        )
        self.assertIsNone(result["distributions"]["nearest_core_spacing_px"])
        self.assertIsNone(result["features"][0]["branch_width_px"])
        self.assertIsNotNone(result["metrics"]["dendrite_area_um2"])

    def test_invalid_calibration_returns_documented_error(self) -> None:
        body, content_type = multipart_body(
            {"scale_bar_confidence": "maybe"},
            "image",
            "sample.png",
            sample_png(seed=1),
        )
        request = Request(
            f"{self.base_url}/api/analyze",
            data=body,
            headers={"Content-Type": content_type},
            method="POST",
        )
        with self.assertRaises(HTTPError) as context:
            urlopen(request)
        self.assertEqual(context.exception.code, 400)
        payload = json.loads(context.exception.read())
        self.assertEqual(payload["error"]["code"], "invalid_calibration")
        context.exception.close()

    def test_invalid_image_returns_documented_error(self) -> None:
        body, content_type = multipart_body({}, "image", "bad.png", b"not an image")
        request = Request(
            f"{self.base_url}/api/analyze",
            data=body,
            headers={"Content-Type": content_type},
            method="POST",
        )
        with self.assertRaises(HTTPError) as context:
            urlopen(request)
        self.assertEqual(context.exception.code, 400)
        payload = json.loads(context.exception.read())
        self.assertEqual(payload["error"]["code"], "invalid_image")
        self.assertIn("message", payload["error"])
        context.exception.close()

    def test_json_safe_converts_numpy_and_nonfinite_values(self) -> None:
        cleaned = _json_safe({
            "array": np.array([1, 2]),
            "scalar": np.float64(3.5),
            "nan": float("nan"),
        })
        self.assertEqual(cleaned, {"array": [1, 2], "scalar": 3.5, "nan": None})
        json.dumps(cleaned, allow_nan=False)

    def test_invalid_setting_type_returns_documented_error(self) -> None:
        body, content_type = multipart_body(
            {"settings": json.dumps({"polarity": ["bright"]})},
            "image",
            "sample.png",
            sample_png(seed=1),
        )
        request = Request(
            f"{self.base_url}/api/analyze",
            data=body,
            headers={"Content-Type": content_type},
            method="POST",
        )
        with self.assertRaises(HTTPError) as context:
            urlopen(request)
        self.assertEqual(context.exception.code, 400)
        payload = json.loads(context.exception.read())
        self.assertEqual(payload["error"]["code"], "invalid_settings")
        context.exception.close()

    def test_out_of_range_um_per_px_keeps_documented_error(self) -> None:
        body, content_type = multipart_body(
            {"settings": json.dumps({"um_per_px": 1e9})},
            "image",
            "sample.png",
            sample_png(seed=1),
        )
        request = Request(
            f"{self.base_url}/api/analyze",
            data=body,
            headers={"Content-Type": content_type},
            method="POST",
        )
        with self.assertRaises(HTTPError) as context:
            urlopen(request)
        self.assertEqual(context.exception.code, 400)
        payload = json.loads(context.exception.read())
        self.assertEqual(payload["error"]["code"], "invalid_settings")
        context.exception.close()

    def test_unknown_job_returns_not_found(self) -> None:
        with self.assertRaises(HTTPError) as context:
            self.get("/api/jobs/does-not-exist")
        self.assertEqual(context.exception.code, 404)
        payload = json.loads(context.exception.read())
        self.assertEqual(payload["error"]["code"], "not_found")
        context.exception.close()

    def test_too_many_active_jobs_returns_documented_error(self) -> None:
        class NoAvailableSlots:
            def acquire(self, blocking: bool = True) -> bool:
                return False

            def release(self) -> None:
                raise AssertionError("release must not run when acquire fails")

        body, content_type = multipart_body(
            {}, "image", "sample.png", sample_png(seed=1)
        )
        request = Request(
            f"{self.base_url}/api/analyze",
            data=body,
            headers={"Content-Type": content_type},
            method="POST",
        )
        with server_module.JOBS_LOCK:
            jobs_before = len(server_module.JOBS)
            queued_before = sum(
                1 for job in server_module.JOBS.values() if job["status"] == "queued"
            )
        with patch.object(server_module, "WORKER_SLOTS", NoAvailableSlots()):
            with self.assertRaises(HTTPError) as context:
                urlopen(request)
        self.assertEqual(context.exception.code, 429)
        payload = json.loads(context.exception.read())
        self.assertEqual(payload["error"]["code"], "too_many_jobs")
        self.assertIn("message", payload["error"])
        context.exception.close()
        # The rejected job must not linger in the in-memory registry. The count
        # may shrink if this request first retired an expired/evicted job.
        with server_module.JOBS_LOCK:
            self.assertLessEqual(len(server_module.JOBS), jobs_before)
            self.assertEqual(
                sum(
                    1
                    for job in server_module.JOBS.values()
                    if job["status"] == "queued"
                ),
                queued_before,
            )

    def test_finished_jobs_expire_after_retention_window(self) -> None:
        job = self.submit_job({})
        job_id = job["job_id"]

        # Age the finished job past its deadline, then confirm the next read
        # treats it as gone and removes it from memory.
        with server_module.JOBS_LOCK:
            server_module.JOBS[job_id]["expires_monotonic"] = 0.0
        with self.assertRaises(HTTPError) as context:
            self.get(f"/api/jobs/{job_id}")
        self.assertEqual(context.exception.code, 404)
        payload = json.loads(context.exception.read())
        self.assertEqual(payload["error"]["code"], "not_found")
        context.exception.close()
        with server_module.JOBS_LOCK:
            self.assertNotIn(job_id, server_module.JOBS)

    def test_running_jobs_are_not_evicted_by_retention(self) -> None:
        with server_module.JOBS_LOCK:
            job_id = "still-running"
            server_module.JOBS[job_id] = {
                "status": "running",
                "created_at": "2026-12-03T00:00:00Z",
                "expires_monotonic": 0.0,
                "error": None,
                "image": None,
                "result": None,
                "artifacts": None,
                "report_url": None,
                "source_name": "held.png",
                "files": None,
                "report": None,
            }
        try:
            snapshot = server_module.job_snapshot(job_id)
            self.assertEqual(snapshot["status"], "running")
            with server_module.JOBS_LOCK:
                self.assertIn(job_id, server_module.JOBS)
        finally:
            with server_module.JOBS_LOCK:
                server_module.JOBS.pop(job_id, None)


if __name__ == "__main__":
    unittest.main()
