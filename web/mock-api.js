/* In-browser stand-in for the Python API. Enabled only with ?mock=1.
   Implements the exact contract in API.md so the UI can be built independently. */
(() => {
  "use strict";

  if (!new URLSearchParams(window.location.search).has("mock")) return;

  const JOB_ID = "mock0000000000000000000000000001";
  const DEFAULTS = {
    polarity: "bright",
    background_method: "rolling_ball",
    background_radius_px: 30,
    smoothing_sigma_px: 1,
    threshold_offset: 0,
    min_feature_size_px: 50,
    fill_holes: true,
    separation_px: 0,
    connectivity: 2,
    um_per_px: 1,
    voronoi_dcrit: 0.12,
    gap_peak_radius_px: 3,
  };

  const RESULT = {
    metrics: {
      image_height_px: 256,
      image_width_px: 320,
      image_area_px2: 81920,
      image_area_um2: 81920,
      dendrite_pixels: 16420,
      dendrite_area_fraction: 0.2005,
      matrix_area_fraction: 0.7995,
      feature_count: 6,
      total_skeleton_length_um: 2140,
      total_skeleton_length_px: 2140,
      branch_length_density_per_um: 0.0261,
      endpoint_count: 42,
      junction_count: 288,
      branch_width: { count: 6, mean_px: 7.2, median_px: 7, mean_um: 7.2, median_um: 7, min_um: 5, max_um: 9 },
      matrix_gap_width: { count: 48, mean_px: 26.4, median_px: 27.1, mean_um: 26.4, median_um: 27.1, min_um: 12, max_um: 41 },
      nearest_core_spacing: { count: 6, mean_px: 47.5, median_px: 48, mean_um: 47.5, median_um: 48, min_um: 44, max_um: 52 },
      voronoi_core_spacing: { count: 9, mean_px: 49.2, median_px: 50, mean_um: 49.2, median_um: 50, min_um: 45, max_um: 56 },
      density_pdas_px: 116.6,
    },
    features: Array.from({ length: 6 }, (_, index) => ({
      label: index + 1,
      area_um2: 2400 + index * 135,
      equivalent_diameter_um: 55 + index * 2,
      skeleton_length_um: 340 + index * 18,
      core_row_px: 40 + (index % 3) * 80,
      core_col_px: 40 + Math.floor(index / 3) * 140,
      branch_width_um: 7,
      endpoint_count: 7,
      junction_count: 48,
    })),
    distributions: {
      branch_width_px: [6, 7, 7, 8, 7, 8],
      matrix_gap_width_px: [14, 22, 27, 31, 41, 19],
      nearest_core_spacing_px: [44, 48, 52, 46],
      voronoi_core_spacing_px: [45, 50, 56, 48, 51],
    },
    settings: { ...DEFAULTS },
    otsu_threshold: 0.44,
    applied_threshold: 0.44,
  };

  const PLOTS = [
    "plots/area_fraction.png",
    "plots/feature_areas.png",
    "plots/branch_width.png",
    "plots/matrix_gap_width.png",
    "plots/core_spacing.png",
  ];
  const TABLES = ["summary.csv", "features.csv", "distributions.csv", "settings.json", "manifest.json", "README.txt"];
  const ARTIFACTS = ["overlay.png", "mask.png", "corrected.png", ...PLOTS, ...TABLES];

  function json(payload, status = 200) {
    return new Response(JSON.stringify(payload), {
      status,
      headers: { "Content-Type": "application/json; charset=utf-8" },
    });
  }

  function error(code, message, status) {
    return json({ error: { code, message } }, status);
  }

  function samplePng() {
    const canvas = document.createElement("canvas");
    canvas.width = 320;
    canvas.height = 256;
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "#202a38";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.strokeStyle = "#dce6f2";
    ctx.lineWidth = 7;
    for (let x = 40; x < canvas.width; x += 80) {
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, canvas.height);
      ctx.stroke();
      ctx.lineWidth = 4;
      for (let y = 32; y < canvas.height; y += 48) {
        const direction = (y / 48) % 2 === 0 ? 1 : -1;
        ctx.beginPath();
        ctx.moveTo(x, y);
        ctx.lineTo(x + direction * 34, y);
        ctx.stroke();
      }
      ctx.lineWidth = 7;
    }
    return new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
  }

  const DATA_URLS = {};

  async function artifactUrl(name) {
    if (DATA_URLS[name]) return DATA_URLS[name];
    let url;
    if (name.endsWith(".png")) {
      const canvas = document.createElement("canvas");
      canvas.width = 320;
      canvas.height = 256;
      const ctx = canvas.getContext("2d");
      ctx.fillStyle = "#1c2735";
      ctx.fillRect(0, 0, 320, 256);
      ctx.strokeStyle = "#dbe7f5";
      ctx.lineWidth = 6;
      for (let x = 40; x < 320; x += 80) {
        ctx.beginPath();
        ctx.moveTo(x, 0);
        ctx.lineTo(x, 256);
        ctx.stroke();
        ctx.lineWidth = 4;
        for (let y = 32; y < 256; y += 48) {
          ctx.beginPath();
          ctx.moveTo(x, y);
          ctx.lineTo(x + (y % 96 === 32 ? 34 : -34), y);
          ctx.stroke();
        }
        ctx.lineWidth = 6;
      }
      url = canvas.toDataURL("image/png");
    } else if (name.endsWith(".csv")) {
      const csv = name === "features.csv"
        ? "label,area_um2,skeleton_length_um\n1,2400,340\n2,2535,358\n"
        : "metric,value\ndendrite_area_fraction,0.2005\nfeature_count,6\n";
      url = `data:text/csv;charset=utf-8,${encodeURIComponent(csv)}`;
    } else if (name.endsWith(".json")) {
      url = `data:application/json;charset=utf-8,${encodeURIComponent(JSON.stringify(RESULT.settings))}`;
    } else {
      url = `data:text/plain;charset=utf-8,${encodeURIComponent("Mock report artifact")}`;
    }
    DATA_URLS[name] = url;
    return url;
  }

  let polls = 0;
  let hasJob = false;

  async function request(path, init = {}) {
    const method = init.method || "GET";
    if (path === "/api/health") return json({ status: "ok", version: 1 });
    if (path === "/api/defaults") return json({ version: 1, defaults: DEFAULTS });
    if (path.startsWith("/api/sample.png")) {
      return new Response(await samplePng(), { status: 200, headers: { "Content-Type": "image/png" } });
    }
    if (path === "/api/analyze" && method === "POST") {
      hasJob = true;
      polls = 0;
      return json({ job_id: JOB_ID, status: "queued", status_url: `/api/jobs/${JOB_ID}`, poll_ms: 300 }, 202);
    }

    const artifactMatch = path.match(/^\/api\/jobs\/([^/]+)\/artifacts\/(.+)$/);
    if (artifactMatch) {
      if (!hasJob || artifactMatch[1] !== JOB_ID) return error("not_found", "unknown job", 404);
      const name = decodeURIComponent(artifactMatch[2]);
      if (!ARTIFACTS.includes(name)) return error("not_found", "unknown artifact", 404);
      if (name.endsWith(".png")) {
        return new Response(await samplePng(), { status: 200, headers: { "Content-Type": "image/png" } });
      }
      if (name.endsWith(".csv")) {
        return new Response("metric,value\ndendrite_area_fraction,0.2005\n", {
          status: 200, headers: { "Content-Type": "text/csv; charset=utf-8" },
        });
      }
      if (name.endsWith(".json")) return json(RESULT.settings);
      return new Response("Mock report artifact", { status: 200, headers: { "Content-Type": "text/plain" } });
    }

    const reportMatch = path.match(/^\/api\/jobs\/([^/]+)\/report$/);
    if (reportMatch) {
      if (!hasJob || reportMatch[1] !== JOB_ID) return error("not_found", "unknown job", 404);
      return new Response(new Blob(["mock zip"], { type: "application/zip" }), {
        status: 200, headers: { "Content-Type": "application/zip" },
      });
    }

    const jobMatch = path.match(/^\/api\/jobs\/([^/]+)$/);
    if (jobMatch) {
      if (!hasJob || jobMatch[1] !== JOB_ID) return error("not_found", "unknown job", 404);
      polls += 1;
      if (polls < 2) {
        return json({
          job_id: JOB_ID, status: "running", created_at: "2026-01-01T00:00:00Z",
          error: null, image: null, result: null, artifacts: null, report_url: null,
        });
      }
      const artifacts = {};
      for (const name of ARTIFACTS) {
        artifacts[name] = await artifactUrl(name);
      }
      return json({
        job_id: JOB_ID, status: "complete", created_at: "2026-01-01T00:00:00Z", error: null,
        image: { name: "sample.png", width: 320, height: 256, bytes: 12345 },
        result: RESULT,
        artifacts,
        report_url: `/api/jobs/${JOB_ID}/report`,
      });
    }

    return error("not_found", `mock has no endpoint for ${path}`, 404);
  }

  window.DENDRITE_REQUEST = request;
})();
