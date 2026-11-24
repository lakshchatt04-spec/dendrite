(() => {
  "use strict";

  const SETTINGS_SCHEMA = [
    {
      legend: "Segmentation",
      fields: [
        {
          key: "polarity",
          label: "Dendrite polarity",
          type: "select",
          options: [
            ["bright", "Bright dendrites"],
            ["dark", "Dark dendrites"],
          ],
          help: "Whether dendrites are brighter or darker than the matrix.",
        },
        {
          key: "background_method",
          label: "Background correction",
          type: "select",
          options: [
            ["rolling_ball", "Rolling ball"],
            ["gaussian", "Gaussian"],
            ["none", "None"],
          ],
          help: "Method used to flatten uneven illumination.",
        },
        {
          key: "background_radius_px",
          label: "Background scale (px)",
          type: "number",
          min: 0,
          step: 1,
          help: "Radius of the background estimate; several times the dendrite width.",
        },
        {
          key: "smoothing_sigma_px",
          label: "Smoothing sigma (px)",
          type: "number",
          min: 0,
          step: 0.1,
          help: "Gaussian smoothing before thresholding.",
        },
        {
          key: "threshold_offset",
          label: "Threshold offset",
          type: "number",
          min: -1,
          max: 1,
          step: 0.01,
          help: "Additive shift as a fraction of the corrected intensity range.",
        },
      ],
    },
    {
      legend: "Cleanup & calibration",
      fields: [
        {
          key: "min_feature_size_px",
          label: "Min feature size (px²)",
          type: "number",
          min: 0,
          step: 1,
          help: "Components smaller than this are removed as noise.",
        },
        {
          key: "fill_holes",
          label: "Fill enclosed holes",
          type: "checkbox",
          help: "Fill holes inside dendrite regions before measuring.",
        },
        {
          key: "separation_px",
          label: "Separation erosion (px)",
          type: "number",
          min: 0,
          step: 1,
          help: "Optional erosion radius for touching dendrite arms.",
        },
        {
          key: "connectivity",
          label: "Connectivity",
          type: "select",
          options: [
            ["2", "8-connected"],
            ["1", "4-connected"],
          ],
          help: "Pixel connectivity used for connected components.",
        },
        {
          key: "um_per_px",
          label: "Calibration (µm/px)",
          type: "number",
          min: 0,
          step: "any",
          help: "Scale-bar derived calibration. Use 1 for pixel units.",
        },
      ],
    },
    {
      legend: "Spacing",
      fields: [
        {
          key: "voronoi_dcrit",
          label: "Voronoi dcrit",
          type: "number",
          min: 0,
          max: 1,
          step: 0.01,
          help: "Minimum normalized Voronoi ridge length.",
        },
        {
          key: "gap_peak_radius_px",
          label: "Gap peak radius (px)",
          type: "number",
          min: 0,
          step: 1,
          help: "Neighbourhood used to locate matrix gap maxima.",
        },
      ],
    },
  ];

  const METRIC_CARDS = [
    ["Dendrite area", "dendrite_area_fraction", (value) => (value * 100).toFixed(1), "%"],
    ["Dendrite features", "feature_count", String, ""],
    ["Branch width", "branch_width.median_{unit}", (value) => display(value), "{unit}"],
    ["Matrix gap", "matrix_gap_width.median_{unit}", (value) => display(value), "{unit}"],
    ["Nearest-core spacing", "nearest_core_spacing.median_{unit}", (value) => display(value), "{unit}"],
    ["Voronoi spacing", "voronoi_core_spacing.median_{unit}", (value) => display(value), "{unit}"],
    ["Skeleton length", "total_skeleton_length_{unit}", (value) => display(value, 0), "{unit}"],
    ["Density PDAS", "density_pdas_px", (value) => display(value), "px"],
  ];

  const dom = {
    apiVersion: document.getElementById("api-version"),
    dropzone: document.getElementById("dropzone"),
    fileInput: document.getElementById("file-input"),
    sampleButton: document.getElementById("sample-button"),
    clearButton: document.getElementById("clear-button"),
    sourceBox: document.getElementById("source-box"),
    sourcePreview: document.getElementById("source-preview"),
    sourceName: document.getElementById("source-name"),
    sourceMeta: document.getElementById("source-meta"),
    settingsForm: document.getElementById("settings-form"),
    resetSettings: document.getElementById("reset-settings"),
    analyzeButton: document.getElementById("analyze-button"),
    jobLabel: document.getElementById("job-label"),
    statusBanner: document.getElementById("status-banner"),
    emptyResults: document.getElementById("empty-results"),
    results: document.getElementById("results"),
    previewImage: document.getElementById("preview-image"),
    metricCards: document.getElementById("metric-cards"),
    summaryTable: document.getElementById("summary-table"),
    plots: document.getElementById("plots"),
    featuresTable: document.getElementById("features-table"),
    toggleFeatures: document.getElementById("toggle-features"),
    downloadReport: document.getElementById("download-report"),
    artifactLinks: document.getElementById("artifact-links"),
  };

  let defaults = {};
  let selectedFile = null;
  let selectedUrl = null;
  let currentArtifacts = {};
  let currentReportUrl = null;
  let showAllFeatures = false;
  let blobUrls = [];
  let previewUrls = {};

  function display(value, digits = 1) {
    if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
    return Number(value).toLocaleString(undefined, {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    });
  }

  function formatBytes(bytes) {
    if (!bytes && bytes !== 0) return "";
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }

  function getPath(object, path) {
    return path
      .split(".")
      .reduce((current, key) => (current == null ? null : current[key]), object);
  }

  function flatten(prefix, value, output) {
    if (value && typeof value === "object" && !Array.isArray(value)) {
      for (const [key, nested] of Object.entries(value)) {
        flatten(`${prefix}.${key}`, nested, output);
      }
    } else {
      output.push([prefix, value]);
    }
  }

  function transport(url, init) {
    return window.DENDRITE_REQUEST
      ? window.DENDRITE_REQUEST(url, init)
      : fetch(url, init);
  }

  async function failure(response) {
    let payload = null;
    try {
      payload = await response.json();
    } catch (_) {
      /* non-JSON response */
    }
    const error = payload && payload.error;
    if (error && typeof error === "object" && error.message) {
      return new Error(error.message);
    }
    if (typeof error === "string") return new Error(error);
    return new Error(payload?.message || `Request failed (${response.status})`);
  }

  async function requestJson(url, init = {}) {
    const response = await transport(url, init);
    if (!response.ok) throw await failure(response);
    return response.json();
  }

  async function requestBlob(url, init = {}) {
    const response = await transport(url, init);
    if (!response.ok) throw await failure(response);
    return response.blob();
  }

  function trackBlob(blob) {
    const url = URL.createObjectURL(blob);
    blobUrls.push(url);
    return url;
  }

  function releaseBlobs() {
    for (const url of blobUrls) URL.revokeObjectURL(url);
    blobUrls = [];
    previewUrls = {};
  }

  function downloadBlob(blob, filename) {
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  }

  function isDirectUrl(url) {
    return typeof url === "string" && /^(data|blob):/.test(url);
  }

  async function artifactUrl(name) {
    const endpoint = currentArtifacts[name];
    if (!endpoint) return null;
    if (isDirectUrl(endpoint)) return endpoint;
    return trackBlob(await requestBlob(endpoint));
  }

  function setStatus(message, kind = "idle") {
    dom.statusBanner.textContent = message;
    dom.statusBanner.dataset.kind = kind;
  }

  function buildSettingsForm() {
    dom.settingsForm.replaceChildren();
    for (const section of SETTINGS_SCHEMA) {
      const fieldset = document.createElement("fieldset");
      fieldset.className = "fieldset";

      const legend = document.createElement("legend");
      legend.className = "legend";
      legend.textContent = section.legend;
      fieldset.append(legend);

      for (const spec of section.fields) {
        const value = defaults[spec.key];

        if (spec.type === "checkbox") {
          const row = document.createElement("label");
          row.className = "field field-checkbox";
          const label = document.createElement("span");
          label.textContent = spec.label;
          const input = document.createElement("input");
          input.type = "checkbox";
          input.name = spec.key;
          input.checked = Boolean(value);
          input.title = spec.help || "";
          row.append(label, input);
          fieldset.append(row);
          continue;
        }

        const row = document.createElement("div");
        row.className = "field";
        const label = document.createElement("label");
        label.htmlFor = `setting-${spec.key}`;
        label.textContent = spec.label;

        let control;
        if (spec.type === "select") {
          control = document.createElement("select");
          for (const [optionValue, optionLabel] of spec.options) {
            const option = document.createElement("option");
            option.value = optionValue;
            option.textContent = optionLabel;
            control.append(option);
          }
          control.value = String(value);
        } else {
          control = document.createElement("input");
          control.type = "number";
          control.value = String(value);
          if (spec.min !== undefined) control.min = String(spec.min);
          if (spec.max !== undefined) control.max = String(spec.max);
          if (spec.step !== undefined) control.step = String(spec.step);
        }
        control.id = `setting-${spec.key}`;
        control.name = spec.key;
        control.title = spec.help || "";

        row.append(label, control);
        fieldset.append(row);
      }
      dom.settingsForm.append(fieldset);
    }
  }

  function readSettings() {
    const settings = {};
    const data = new FormData(dom.settingsForm);
    for (const section of SETTINGS_SCHEMA) {
      for (const spec of section.fields) {
        const key = spec.key;
        if (spec.type === "checkbox") {
          settings[key] = Boolean(data.get(key));
          continue;
        }
        const raw = String(data.get(key) ?? "").trim();
        if (raw === "") continue;
        const numeric = spec.type === "number" || typeof defaults[key] === "number";
        settings[key] = numeric && raw !== "" && Number.isFinite(Number(raw)) ? Number(raw) : raw;
      }
    }
    return settings;
  }

  function setSelectedFile(file) {
    selectedFile = file;
    if (selectedUrl) URL.revokeObjectURL(selectedUrl);
    selectedUrl = URL.createObjectURL(file);

    dom.sourcePreview.src = selectedUrl;
    dom.sourceName.textContent = file.name;
    dom.sourceMeta.textContent = formatBytes(file.size);
    dom.sourceBox.hidden = false;
    dom.analyzeButton.disabled = false;
    dom.clearButton.disabled = false;

    const probe = new Image();
    probe.onload = () => {
      dom.sourceMeta.textContent = `${probe.width}×${probe.height} px · ${formatBytes(file.size)}`;
    };
    probe.src = selectedUrl;
  }

  function clearSelectedFile() {
    if (selectedUrl) URL.revokeObjectURL(selectedUrl);
    selectedUrl = null;
    selectedFile = null;
    dom.fileInput.value = "";
    dom.sourcePreview.removeAttribute("src");
    dom.sourceBox.hidden = true;
    dom.analyzeButton.disabled = true;
    dom.clearButton.disabled = true;
    setStatus("Upload an image or try the sample, then click Analyze image.", "idle");
  }

  function buildFormData() {
    const payload = new FormData();
    payload.append("image", selectedFile, selectedFile.name);
    payload.append("source_name", selectedFile.name);
    payload.append("settings", JSON.stringify(readSettings()));
    return payload;
  }

  async function pollJob(statusUrl, pollMs = 400) {
    const deadline = Date.now() + 180000;
    while (Date.now() < deadline) {
      const job = await requestJson(statusUrl);
      if (job.status === "complete") return job;
      if (job.status === "error") {
        throw new Error(job.error?.message || "Analysis failed");
      }
      await new Promise((resolve) => setTimeout(resolve, pollMs));
    }
    throw new Error("Analysis timed out");
  }

  async function loadPreviews(artifacts) {
    for (const name of ["overlay.png", "mask.png", "corrected.png"]) {
      const url = await artifactUrl(name);
      if (url) previewUrls[name] = url;
    }
    showPreview("overlay.png");
  }

  function showPreview(name) {
    if (previewUrls[name]) dom.previewImage.src = previewUrls[name];
  }

  function renderMetrics(metrics, settings = {}) {
    dom.metricCards.replaceChildren();
    const calibration = Number(settings.um_per_px);
    const unitKey = Number.isFinite(calibration) && calibration > 0 && calibration !== 1 ? "um" : "px";
    for (const [label, pathTemplate, formatter, unitTemplate] of METRIC_CARDS) {
      const unit = unitTemplate === "{unit}" ? (unitKey === "um" ? "µm" : "px") : unitTemplate;
      const path = pathTemplate.replace("{unit}", unitKey);
      const card = document.createElement("div");
      card.className = "metric-card";

      const labelElement = document.createElement("span");
      labelElement.className = "label";
      labelElement.textContent = label;

      const value = getPath(metrics, path);
      const valueElement = document.createElement("span");
      valueElement.className = "value";
      valueElement.textContent = formatter(value);

      if (unit && value !== null && value !== undefined) {
        const unitElement = document.createElement("span");
        unitElement.className = "unit";
        unitElement.textContent = ` ${unit}`;
        valueElement.append(unitElement);
      }

      card.append(labelElement, valueElement);
      dom.metricCards.append(card);
    }
  }

  function renderSummary(metrics) {
    const rows = [];
    flatten("metrics", metrics, rows);
    const body = dom.summaryTable.tBodies[0];
    body.replaceChildren();
    for (const [name, value] of rows) {
      const row = document.createElement("tr");
      const nameCell = document.createElement("td");
      nameCell.textContent = name.replace(/^metrics\./, "");
      const valueCell = document.createElement("td");
      valueCell.textContent =
        value === null || value === undefined
          ? "—"
          : typeof value === "number"
            ? display(value, 3)
            : String(value);
      row.append(nameCell, valueCell);
      body.append(row);
    }
  }

  async function renderPlots(artifacts) {
    dom.plots.replaceChildren();
    for (const name of Object.keys(artifacts)) {
      if (!name.startsWith("plots/") || !name.endsWith(".png")) continue;
      const figure = document.createElement("figure");
      const image = document.createElement("img");
      image.alt = name;
      const caption = document.createElement("figcaption");
      caption.textContent = name
        .replace(/^plots\//, "")
        .replace(/\.png$/, "")
        .replace(/_/g, " ");
      figure.append(image, caption);
      dom.plots.append(figure);
      image.src = await artifactUrl(name);
    }
  }

  function renderFeatures(features) {
    window.__latestFeatures = features;
    const body = dom.featuresTable.tBodies[0];
    body.replaceChildren();
    const visible = showAllFeatures ? features : features.slice(0, 8);

    for (const feature of visible) {
      const row = document.createElement("tr");
      const values = [
        feature.label,
        feature.area_um2,
        feature.equivalent_diameter_um,
        feature.skeleton_length_um,
        feature.core_row_px,
        feature.core_col_px,
      ];
      values.forEach((value, index) => {
        const cell = document.createElement("td");
        cell.textContent = index === 0 ? String(value ?? "—") : display(value);
        row.append(cell);
      });
      body.append(row);
    }

    if (!features.length) {
      const row = document.createElement("tr");
      const cell = document.createElement("td");
      cell.colSpan = 6;
      cell.textContent = "No dendrite features detected.";
      row.append(cell);
      body.append(row);
    }

    dom.toggleFeatures.textContent = showAllFeatures ? "Show first 8" : "Show all";
    dom.toggleFeatures.disabled = features.length <= 8;
  }

  function renderArtifactLinks(artifacts) {
    dom.artifactLinks.replaceChildren();
    for (const name of Object.keys(artifacts)) {
      if (name.endsWith(".png")) continue;
      const endpoint = artifacts[name];
      const link = document.createElement("a");
      link.href = isDirectUrl(endpoint) ? endpoint : "#";
      link.download = name;
      link.textContent = name;
      if (!isDirectUrl(endpoint)) {
        link.addEventListener("click", async (event) => {
          event.preventDefault();
          try {
            downloadBlob(await requestBlob(endpoint), name);
          } catch (error) {
            setStatus(`Could not download ${name}: ${error.message}`, "error");
          }
        });
      }
      dom.artifactLinks.append(link);
    }
  }

  async function renderJob(job) {
    const result = job.result || {};
    releaseBlobs();
    currentArtifacts = job.artifacts || {};
    currentReportUrl = job.report_url || null;

    dom.jobLabel.textContent = `Job ${job.job_id.slice(0, 8)}`;
    renderMetrics(result.metrics || {}, result.settings || {});
    renderSummary(result.metrics || {});
    renderFeatures(result.features || []);
    renderArtifactLinks(currentArtifacts);

    dom.emptyResults.hidden = true;
    dom.results.hidden = false;

    await loadPreviews(currentArtifacts);
    await renderPlots(currentArtifacts);
  }

  async function analyze() {
    if (!selectedFile) return;

    dom.analyzeButton.disabled = true;
    setStatus("Queueing analysis…", "running");

    try {
      const queued = await requestJson("/api/analyze", {
        method: "POST",
        body: buildFormData(),
      });
      dom.jobLabel.textContent = `Job ${queued.job_id.slice(0, 8)}`;
      setStatus("Analysis running…", "running");
      const job = await pollJob(queued.status_url, queued.poll_ms);
      await renderJob(job);
      setStatus("Analysis complete.", "complete");
    } catch (error) {
      setStatus(error.message, "error");
    } finally {
      dom.analyzeButton.disabled = false;
    }
  }

  async function loadSample() {
    dom.sampleButton.disabled = true;
    setStatus("Loading synthetic sample…", "running");
    try {
      const blob = await requestBlob(`/api/sample.png?seed=${Date.now() % 10000}`);
      setSelectedFile(new File([blob], "synthetic_sample.png", { type: "image/png" }));
      setStatus("Sample loaded. Click Analyze image.", "idle");
    } catch (error) {
      setStatus(error.message, "error");
    } finally {
      dom.sampleButton.disabled = false;
    }
  }

  async function initialise() {
    try {
      const payload = await requestJson("/api/defaults");
      defaults = payload.defaults || payload;
      buildSettingsForm();
      if (payload.version && dom.apiVersion) {
        dom.apiVersion.textContent = `API v${payload.version}`;
      }
    } catch (error) {
      setStatus(`Could not load defaults: ${error.message}`, "error");
    }

    requestJson("/api/health")
      .then((health) => {
        if (health.version && dom.apiVersion) {
          dom.apiVersion.textContent = `API v${health.version}`;
        }
      })
      .catch(() => {});
  }

  dom.dropzone.addEventListener("click", () => dom.fileInput.click());
  dom.dropzone.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      dom.fileInput.click();
    }
  });
  dom.fileInput.addEventListener("change", (event) => {
    const file = event.target.files && event.target.files[0];
    if (file) setSelectedFile(file);
  });

  for (const type of ["dragenter", "dragover"]) {
    dom.dropzone.addEventListener(type, (event) => {
      event.preventDefault();
      dom.dropzone.classList.add("dragover");
    });
  }
  for (const type of ["dragleave", "drop"]) {
    dom.dropzone.addEventListener(type, (event) => {
      event.preventDefault();
      dom.dropzone.classList.remove("dragover");
    });
  }
  dom.dropzone.addEventListener("drop", (event) => {
    const file = event.dataTransfer.files && event.dataTransfer.files[0];
    if (file) setSelectedFile(file);
  });

  dom.sampleButton.addEventListener("click", loadSample);
  dom.clearButton.addEventListener("click", clearSelectedFile);
  dom.resetSettings.addEventListener("click", buildSettingsForm);
  dom.analyzeButton.addEventListener("click", analyze);
  dom.toggleFeatures.addEventListener("click", () => {
    showAllFeatures = !showAllFeatures;
    renderFeatures((window.__latestFeatures || []).slice());
  });
  dom.downloadReport.addEventListener("click", async () => {
    if (!currentReportUrl) return;
    dom.downloadReport.disabled = true;
    try {
      const name = `${(selectedFile?.name || "image").replace(/\.[^.]+$/, "")}_dendrite_report.zip`;
      downloadBlob(await requestBlob(currentReportUrl), name);
    } catch (error) {
      setStatus(`Could not download report: ${error.message}`, "error");
    } finally {
      dom.downloadReport.disabled = false;
    }
  });

  document.querySelectorAll("[data-preview]").forEach((button) => {
    button.addEventListener("click", () => {
      showPreview(button.dataset.preview);
      document.querySelectorAll("[data-preview]").forEach((other) => {
        other.classList.toggle("active", other === button);
      });
    });
  });

  initialise();
})();
