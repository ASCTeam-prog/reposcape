from __future__ import annotations

import html
import json
import re
import webbrowser
from pathlib import Path

import plotly.graph_objects as go

from reposcape.config import Config
from reposcape.errors import RenderError
from reposcape.sources.github import parse_github_url

PAGE_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%%TITLE%%</title>
<style>
:root {
  --bg: #05070e;
  --panel: rgba(5, 8, 18, 0.94);
  --cyan: #00f0ff;
  --magenta: #ff2bd6;
  --lime: #b6ff00;
  --amber: #ffb000;
  --violet: #8a2be2;
  --text: #e5feff;
  --muted: #82a7b8;
}
* { box-sizing: border-box; }
html, body {
  margin: 0;
  padding: 0;
  width: 100%;
  height: 100%;
  overflow: hidden;
  background: var(--bg);
  color: var(--text);
  font-family: "Segoe UI", Inter, system-ui, sans-serif;
}
body::before {
  content: "";
  position: fixed;
  inset: 0;
  z-index: 70;
  pointer-events: none;
  background: repeating-linear-gradient(
    to bottom,
    rgba(0, 240, 255, 0.035) 0,
    rgba(0, 240, 255, 0.035) 1px,
    transparent 1px,
    transparent 4px
  );
  mix-blend-mode: screen;
  opacity: 0.42;
}
body::after {
  content: "";
  position: fixed;
  inset: 0;
  z-index: 71;
  pointer-events: none;
  background: radial-gradient(circle at 50% 38%, transparent 38%, rgba(0, 0, 0, 0.42) 100%);
}
#reposcape, .js-plotly-plot, .plot-container {
  width: 100vw !important;
  height: 100vh !important;
}
.modebar {
  background: rgba(4, 8, 18, 0.7) !important;
  border: 1px solid rgba(0, 240, 255, 0.18);
  border-radius: 8px;
}
.modebar-btn path { fill: var(--cyan) !important; }

#hud {
  position: fixed;
  top: 14px;
  left: 50%;
  transform: translateX(-50%);
  z-index: 80;
  width: min(560px, calc(100vw - 32px));
  pointer-events: none;
}
.search-shell {
  pointer-events: auto;
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 9px 14px;
  background: linear-gradient(90deg, rgba(5, 16, 32, 0.94), rgba(14, 5, 28, 0.94));
  border: 1px solid rgba(0, 240, 255, 0.64);
  box-shadow:
    0 0 24px rgba(0, 240, 255, 0.24),
    inset 0 0 18px rgba(0, 240, 255, 0.06);
  clip-path: polygon(12px 0, 100% 0, 100% calc(100% - 12px), calc(100% - 12px) 100%, 0 100%, 0 12px);
}
.search-shell::after {
  content: "";
  position: absolute;
  left: 12px;
  right: 12px;
  bottom: 2px;
  height: 1px;
  background: linear-gradient(90deg, transparent, var(--magenta), transparent);
  opacity: 0.6;
}
.search-mark {
  color: var(--cyan);
  font-family: Consolas, monospace;
  font-size: 20px;
  line-height: 1;
  text-shadow: 0 0 10px var(--cyan);
}
#city-search {
  flex: 1;
  min-width: 0;
  border: 0;
  outline: 0;
  background: transparent;
  color: var(--text);
  font: 600 13px/1.4 "Cascadia Code", Consolas, monospace;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  caret-color: var(--magenta);
}
#city-search::placeholder {
  color: rgba(130, 167, 184, 0.72);
  letter-spacing: 0.12em;
}
.slash-hint {
  color: rgba(229, 254, 255, 0.42);
  border: 1px solid rgba(229, 254, 255, 0.18);
  border-radius: 4px;
  padding: 1px 6px;
  font: 11px Consolas, monospace;
}
#hud-status {
  margin-top: 6px;
  color: rgba(130, 167, 184, 0.78);
  font: 10px/1.4 Consolas, monospace;
  letter-spacing: 0.12em;
  text-align: center;
  text-shadow: 0 0 8px rgba(0, 240, 255, 0.35);
}
#hud-status.locked { color: var(--magenta); }
#search-results {
  display: none;
  position: absolute;
  top: calc(100% + 9px);
  left: 0;
  right: 0;
  max-height: min(410px, 62vh);
  overflow: auto;
  padding: 6px;
  background: rgba(4, 8, 18, 0.97);
  border: 1px solid rgba(255, 43, 214, 0.52);
  box-shadow: 0 14px 45px rgba(0, 0, 0, 0.65), 0 0 25px rgba(255, 43, 214, 0.18);
  clip-path: polygon(0 0, 100% 0, 100% calc(100% - 10px), calc(100% - 10px) 100%, 0 100%);
}
#search-results.visible { display: block; }
.search-empty {
  padding: 12px;
  color: var(--muted);
  font: 11px Consolas, monospace;
  text-align: center;
}
.search-result {
  display: block;
  width: 100%;
  border: 0;
  border-left: 2px solid transparent;
  background: transparent;
  color: var(--text);
  padding: 8px 10px;
  text-align: left;
  cursor: pointer;
}
.search-result:hover,
.search-result:focus {
  outline: 0;
  background: rgba(0, 240, 255, 0.08);
  border-left-color: var(--magenta);
}
.search-result-path {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font: 600 12px/1.4 "Cascadia Code", Consolas, monospace;
}
.search-result-meta {
  display: block;
  margin-top: 2px;
  color: var(--muted);
  font: 10px/1.4 Consolas, monospace;
}

#panel-scrim {
  position: fixed;
  inset: 0;
  z-index: 20;
  background: rgba(0, 0, 0, 0.35);
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.25s ease;
}
body.panel-open #panel-scrim {
  opacity: 1;
  pointer-events: auto;
}
#file-panel {
  position: fixed;
  top: 0;
  right: 0;
  z-index: 40;
  display: flex;
  flex-direction: column;
  width: min(540px, 96vw);
  height: 100vh;
  padding: 22px 22px 18px;
  background:
    linear-gradient(160deg, rgba(7, 14, 30, 0.98), rgba(10, 5, 22, 0.98)),
    repeating-linear-gradient(to bottom, transparent 0, transparent 27px, rgba(0, 240, 255, 0.025) 28px);
  border-left: 1px solid rgba(0, 240, 255, 0.72);
  box-shadow:
    -28px 0 70px rgba(0, 0, 0, 0.68),
    -1px 0 24px rgba(0, 240, 255, 0.22),
    inset 1px 0 22px rgba(255, 43, 214, 0.05);
  transform: translateX(104%);
  transition: transform 0.34s cubic-bezier(0.16, 1, 0.3, 1);
}
#file-panel.open { transform: translateX(0); }
#file-panel::before {
  content: "";
  position: absolute;
  top: 0;
  left: 0;
  width: 3px;
  height: 100%;
  background: linear-gradient(to bottom, var(--cyan), var(--magenta), var(--lime));
  box-shadow: 0 0 18px var(--cyan);
}
.panel-topline {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}
.panel-kicker {
  color: var(--magenta);
  font: 700 10px/1.4 "Cascadia Code", Consolas, monospace;
  letter-spacing: 0.22em;
  text-shadow: 0 0 10px rgba(255, 43, 214, 0.5);
}
#panel-close {
  border: 1px solid rgba(0, 240, 255, 0.42);
  background: rgba(0, 240, 255, 0.05);
  color: var(--cyan);
  font: 10px Consolas, monospace;
  letter-spacing: 0.14em;
  padding: 5px 9px;
  cursor: pointer;
}
#panel-close:hover {
  background: rgba(255, 43, 214, 0.14);
  border-color: var(--magenta);
  color: #fff;
}
#panel-path {
  margin-top: 18px;
  color: var(--muted);
  font: 11px/1.5 "Cascadia Code", Consolas, monospace;
  overflow-wrap: anywhere;
}
#panel-name {
  margin: 4px 0 16px;
  color: var(--text);
  font: 800 26px/1.05 "Rajdhani", "Segoe UI", sans-serif;
  letter-spacing: 0.03em;
  overflow-wrap: anywhere;
  text-shadow: 0 0 18px rgba(0, 240, 255, 0.22);
}
.meta-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 7px;
  margin-bottom: 15px;
}
.meta-cell {
  border: 1px solid rgba(0, 240, 255, 0.13);
  background: rgba(0, 240, 255, 0.035);
  padding: 8px 10px;
}
.meta-cell span {
  display: block;
  color: var(--muted);
  font: 9px/1.3 Consolas, monospace;
  letter-spacing: 0.14em;
}
.meta-cell strong {
  display: block;
  margin-top: 3px;
  color: var(--cyan);
  font: 600 13px/1.3 "Cascadia Code", Consolas, monospace;
  overflow-wrap: anywhere;
}
.panel-open-row { margin-bottom: 16px; }
#panel-open {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  min-height: 38px;
  color: #041018;
  background: linear-gradient(90deg, var(--cyan), var(--lime));
  border: 1px solid var(--cyan);
  box-shadow: 0 0 22px rgba(0, 240, 255, 0.25);
  font: 800 11px/1.3 "Cascadia Code", Consolas, monospace;
  letter-spacing: 0.16em;
  text-decoration: none;
  text-transform: uppercase;
}
#panel-open:hover {
  filter: brightness(1.12);
  box-shadow: 0 0 30px rgba(182, 255, 0, 0.28);
}
#panel-open.disabled {
  display: none;
}
.code-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 6px;
  color: var(--magenta);
  font: 700 9px/1.4 Consolas, monospace;
  letter-spacing: 0.15em;
}
#panel-code-meta { color: var(--muted); font-weight: 400; }
#panel-code {
  flex: 1;
  min-height: 160px;
  margin: 0;
  padding: 12px 10px 16px;
  overflow: auto;
  background: rgba(2, 5, 12, 0.92);
  border: 1px solid rgba(0, 240, 255, 0.18);
  box-shadow: inset 0 0 26px rgba(0, 240, 255, 0.035);
  color: #c8faff;
  font: 11px/1.6 "Cascadia Code", Consolas, monospace;
  tab-size: 2;
  white-space: pre;
}
.code-line {
  display: block;
  min-height: 1.6em;
}
.code-line::before {
  content: attr(data-line);
  display: inline-block;
  width: 3.4em;
  margin-right: 1.2em;
  color: rgba(130, 167, 184, 0.46);
  text-align: right;
  user-select: none;
}
.code-line:nth-child(even) { background: rgba(0, 240, 255, 0.022); }
.code-message {
  color: var(--muted);
  font: 11px/1.8 Consolas, monospace;
  padding: 10px 4px;
}
.panel-footer {
  margin-top: 12px;
  color: rgba(130, 167, 184, 0.55);
  font: 9px/1.4 Consolas, monospace;
  letter-spacing: 0.1em;
  text-align: right;
}
@media (max-width: 620px) {
  #hud { top: 9px; width: calc(100vw - 18px); }
  .slash-hint { display: none; }
  #file-panel { width: 100vw; padding: 18px 15px 14px; }
  #panel-name { font-size: 22px; }
}
</style>
</head>
<body>
%%PLOT%%
<div id="hud">
  <div class="search-shell">
    <span class="search-mark">⌕</span>
    <input id="city-search" type="search" autocomplete="off" spellcheck="false" placeholder="SEARCH FILE / MODULE..." aria-label="Search file by name">
    <span class="slash-hint">/</span>
    <div id="search-results" role="listbox"></div>
  </div>
  <div id="hud-status"></div>
</div>
<div id="panel-scrim"></div>
<aside id="file-panel" aria-hidden="true">
  <div class="panel-topline">
    <div class="panel-kicker">FILE INSPECTOR // REPOSCAPE</div>
    <button id="panel-close" type="button" aria-label="Close file panel">ESC</button>
  </div>
  <div id="panel-path"></div>
  <h2 id="panel-name"></h2>
  <div class="meta-grid">
    <div class="meta-cell"><span>LANGUAGE</span><strong id="panel-language"></strong></div>
    <div class="meta-cell"><span>DISTRICT</span><strong id="panel-district"></strong></div>
    <div class="meta-cell"><span>LOC</span><strong id="panel-loc"></strong></div>
    <div class="meta-cell"><span>SIZE</span><strong id="panel-size"></strong></div>
    <div class="meta-cell"><span>SHAPE</span><strong id="panel-shape"></strong></div>
    <div class="meta-cell"><span>LOC SHARE</span><strong id="panel-share"></strong></div>
  </div>
  <div class="panel-open-row">
    <a id="panel-open" href="#" target="_blank" rel="noopener noreferrer">OPEN SOURCE ↗</a>
  </div>
  <div class="code-head">
    <span>PREVIEW // FIRST 80 LINES</span>
    <span id="panel-code-meta"></span>
  </div>
  <pre id="panel-code"></pre>
  <div class="panel-footer">SELECT ANOTHER TOWER TO CONTINUE EXPLORING</div>
</aside>
<script id="reposcape-data" type="application/json">%%DATA%%</script>
<script>
(function () {
  "use strict";
  function boot() {
    var payloadElement = document.getElementById("reposcape-data");
    var plot = document.getElementById("reposcape");
    if (!payloadElement || !plot) return;
    var payload;
    try { payload = JSON.parse(payloadElement.textContent || "{}"); }
    catch (error) { return; }
    var files = payload.files || [];
    var byIndex = new Map(files.map(function (file) { return [String(file.index), file]; }));
    var search = document.getElementById("city-search");
    var results = document.getElementById("search-results");
    var hudStatus = document.getElementById("hud-status");
    var panel = document.getElementById("file-panel");
    var scrim = document.getElementById("panel-scrim");
    var panelClose = document.getElementById("panel-close");
    var panelPath = document.getElementById("panel-path");
    var panelName = document.getElementById("panel-name");
    var panelLanguage = document.getElementById("panel-language");
    var panelDistrict = document.getElementById("panel-district");
    var panelLoc = document.getElementById("panel-loc");
    var panelSize = document.getElementById("panel-size");
    var panelShape = document.getElementById("panel-shape");
    var panelShare = document.getElementById("panel-share");
    var panelOpen = document.getElementById("panel-open");
    var panelCode = document.getElementById("panel-code");
    var panelCodeMeta = document.getElementById("panel-code-meta");
    var numberFormat = new Intl.NumberFormat("en-US");
    var searchMatches = [];

    function setStatus(text, locked) {
      hudStatus.textContent = text;
      hudStatus.classList.toggle("locked", Boolean(locked));
    }

    function linePreview(snippet) {
      panelCode.textContent = "";
      if (!snippet) {
        var message = document.createElement("div");
        message.className = "code-message";
        message.textContent = "// Preview is unavailable for this source mode. Open the file to inspect it.";
        panelCode.appendChild(message);
        panelCodeMeta.textContent = "NO PREVIEW";
        return;
      }
      var lines = snippet.replace(/\\r/g, "").split("\\n");
      lines.forEach(function (line, index) {
        var row = document.createElement("div");
        row.className = "code-line";
        row.setAttribute("data-line", String(index + 1).padStart(3, "0"));
        row.textContent = line.length ? line : " ";
        panelCode.appendChild(row);
      });
      panelCodeMeta.textContent = Math.min(lines.length, 80) + " LINES";
    }

    function hideResults() {
      results.classList.remove("visible");
      results.textContent = "";
    }

    function openPanel(file) {
      if (!file) return;
      panelName.textContent = file.name || file.path;
      panelPath.textContent = file.path;
      panelLanguage.textContent = file.language;
      panelDistrict.textContent = file.district;
      panelLoc.textContent = numberFormat.format(file.loc) + (file.locEstimated ? " EST." : "");
      panelSize.textContent = file.sizeLabel;
      panelShape.textContent = (file.shape || "classic").toUpperCase();
      panelShare.textContent = Number(file.locShare || 0).toFixed(2) + "%";
      var target = file.githubUrl || file.vscodeUrl || "";
      panelOpen.href = target || "#";
      panelOpen.textContent = file.githubUrl ? "OPEN ON GITHUB ↗" : "OPEN IN VS CODE ↗";
      panelOpen.classList.toggle("disabled", !target);
      linePreview(file.snippet || "");
      panel.classList.add("open");
      panel.setAttribute("aria-hidden", "false");
      document.body.classList.add("panel-open");
      setStatus("LOCKED // " + file.path, true);
    }

    function closePanel() {
      panel.classList.remove("open");
      panel.setAttribute("aria-hidden", "true");
      document.body.classList.remove("panel-open");
      setStatus(numberFormat.format(files.length) + " FILES // " + numberFormat.format(payload.totalLoc || 0) + " LOC ONLINE", false);
    }

    function focusFile(file) {
      if (!file) return;
      if (window.Plotly && plot.data) {
        var beaconIndex = plot.data.findIndex(function (trace) { return trace && trace.name === "search beacon"; });
        if (beaconIndex >= 0) {
          window.Plotly.restyle(plot, {
            x: [[file.x, file.x]],
            y: [[file.y, file.y]],
            z: [[file.z, file.z + 6.0]],
            "line.color": "#ff2bd6",
            "line.width": 3,
            "marker.size": 10,
            "marker.color": "#00f0ff"
          }, [beaconIndex]);
        }
      }
      openPanel(file);
      hideResults();
      search.blur();
    }

    function renderResults(query) {
      var normalized = query.trim().toLowerCase();
      results.textContent = "";
      if (!normalized) {
        hideResults();
        searchMatches = [];
        return;
      }
      searchMatches = files
        .filter(function (file) {
          return (file.name || "").toLowerCase().indexOf(normalized) >= 0 ||
            file.path.toLowerCase().indexOf(normalized) >= 0;
        })
        .sort(function (left, right) {
          var leftName = (left.name || "").toLowerCase();
          var rightName = (right.name || "").toLowerCase();
          var leftRank = leftName === normalized ? 0 : (leftName.indexOf(normalized) === 0 ? 1 : 2);
          var rightRank = rightName === normalized ? 0 : (rightName.indexOf(normalized) === 0 ? 1 : 2);
          return leftRank - rightRank || left.path.localeCompare(right.path);
        })
        .slice(0, 9);
      if (!searchMatches.length) {
        var empty = document.createElement("div");
        empty.className = "search-empty";
        empty.textContent = "NO SIGNAL // NO MATCHING FILES";
        results.appendChild(empty);
        results.classList.add("visible");
        return;
      }
      searchMatches.forEach(function (file) {
        var button = document.createElement("button");
        button.type = "button";
        button.className = "search-result";
        button.setAttribute("role", "option");
        var path = document.createElement("span");
        path.className = "search-result-path";
        path.textContent = file.path;
        var meta = document.createElement("span");
        meta.className = "search-result-meta";
        meta.textContent = file.language + " // " + numberFormat.format(file.loc) + " LOC // " + file.district;
        button.appendChild(path);
        button.appendChild(meta);
        button.addEventListener("mousedown", function (event) { event.preventDefault(); });
        button.addEventListener("click", function () { focusFile(file); });
        results.appendChild(button);
      });
      results.classList.add("visible");
    }

    search.addEventListener("input", function () { renderResults(search.value); });
    search.addEventListener("keydown", function (event) {
      if (event.key === "Enter" && searchMatches.length) {
        event.preventDefault();
        focusFile(searchMatches[0]);
      } else if (event.key === "Escape") {
        hideResults();
        search.blur();
      }
    });
    search.addEventListener("focus", function () {
      if (search.value.trim()) renderResults(search.value);
    });
    document.addEventListener("click", function (event) {
      if (!event.target.closest(".search-shell")) hideResults();
    });
    document.addEventListener("keydown", function (event) {
      if (event.key === "/" && !event.ctrlKey && !event.metaKey && !event.altKey) {
        var active = document.activeElement;
        var tag = active && active.tagName ? active.tagName.toLowerCase() : "";
        if (tag !== "input" && tag !== "textarea" && !active.isContentEditable) {
          event.preventDefault();
          search.focus();
        }
      }
      if (event.key === "Escape") closePanel();
    });
    panelClose.addEventListener("click", closePanel);
    scrim.addEventListener("click", closePanel);

    function fileFromPick() {
      var scene = plot._fullLayout && plot._fullLayout.scene && plot._fullLayout.scene._scene;
      var picker = scene && scene.glplot && scene.glplot.selection;
      var picked = picker && picker.data;
      var trace = picker && picker.object && picker.object._trace;
      if (!picked || !trace || !trace.data) return null;
      if (typeof picked.index !== "number") return null;
      var rows = trace.data.customdata;
      if (!rows) return null;
      var raw = rows[picked.index];
      if (raw === undefined || raw === null) return null;
      var index = Array.isArray(raw) ? raw[raw.length - 1] : raw;
      return byIndex.get(String(index)) || null;
    }

    var pressPoint = null;
    var dragged = false;

    plot.addEventListener("mousedown", function (event) {
      var target = event && event.target;
      if (!target || target.tagName !== "CANVAS" || event.button !== 0) return;
      pressPoint = { x: event.clientX, y: event.clientY };
      dragged = false;
    });

    plot.addEventListener("mousemove", function (event) {
      if (!pressPoint || !(event.buttons & 1)) return;
      if (Math.abs(event.clientX - pressPoint.x) > 4 ||
          Math.abs(event.clientY - pressPoint.y) > 4) {
        dragged = true;
      }
    });

    plot.addEventListener("click", function (event) {
      var target = event && event.target;
      if (!target || target.tagName !== "CANVAS") return;
      if (dragged) {
        dragged = false;
        pressPoint = null;
        return;
      }
      pressPoint = null;
      var file = fileFromPick();
      if (file) focusFile(file);
    });

    window.RepoScape = {
      payload: payload,
      files: files,
      focus: focusFile,
      open: openPanel,
      close: closePanel
    };
    setStatus(numberFormat.format(files.length) + " FILES // " + numberFormat.format(payload.totalLoc || 0) + " LOC // " + numberFormat.format(payload.districtDepth || 1) + " LEVELS", false);
  }

  if (document.readyState === "complete") boot();
  else window.addEventListener("load", boot);
})();
</script>
</body>
</html>
"""


def _slug(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", value).strip("._-")
    return cleaned or "city"


def default_output_path(source: str) -> Path:
    parsed = parse_github_url(source)
    if parsed:
        name = f"{parsed.owner}_{parsed.repo}"
    else:
        path = Path(source)
        name = path.resolve().name or "city"
    return Path.cwd() / f"reposcape_{_slug(name)}.html"


def _plot_config() -> dict:
    return {
        "responsive": True,
        "displaylogo": False,
        "scrollZoom": True,
        "modeBarButtonsToRemove": [
            "zoom2d",
            "pan2d",
            "select2d",
            "lasso2d",
            "zoomIn2d",
            "zoomOut2d",
            "autoScale2d",
            "resetScale2d",
        ],
        "toImageButtonOptions": {
            "format": "png",
            "filename": "reposcape",
            "scale": 2,
        },
    }


def _json_for_html(payload: dict) -> str:
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return (
        text.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def write_html(
    figure: go.Figure,
    output: Path,
    config: Config,
    payload: dict | None = None,
) -> Path:
    try:
        output = output.resolve()
        output.parent.mkdir(parents=True, exist_ok=True)
        plot_html = figure.to_html(
            full_html=False,
            include_plotlyjs=True if config.self_contained else "cdn",
            config=_plot_config(),
            div_id="reposcape",
            auto_play=False,
        )
        page = (
            PAGE_TEMPLATE.replace("%%TITLE%%", html.escape(output.stem))
            .replace("%%DATA%%", _json_for_html(payload or {"files": []}))
            .replace("%%PLOT%%", plot_html)
        )
        output.write_text(page, encoding="utf-8")
    except OSError as exc:
        raise RenderError(f"Could not write HTML output: {exc}") from exc
    except (ValueError, TypeError) as exc:
        raise RenderError(f"Could not build the Plotly figure: {exc}") from exc
    return output


def open_in_browser(output: Path) -> None:
    try:
        webbrowser.open(output.resolve().as_uri())
    except Exception as exc:
        raise RenderError(f"Could not open the browser: {exc}") from exc
