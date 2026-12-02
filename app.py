#!/usr/bin/env python3
"""
LocalTeX - Zero-Config Self-Hosted LaTeX & Markdown Live Studio
A clean, standalone, dual-pane local editor and instant compiler for LaTeX and Markdown.
"""

import os
import sys
import time
import shutil
import urllib.request
import subprocess
import tarfile
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import uvicorn

BASE_DIR = Path(__file__).resolve().parent
DOCS_DIR = BASE_DIR / "documents"
BIN_DIR = BASE_DIR / "bin"
BIN_DIR.mkdir(parents=True, exist_ok=True)
DOCS_DIR.mkdir(parents=True, exist_ok=True)

TECTONIC_BIN = BIN_DIR / "tectonic"

app = FastAPI(title="LocalTeX Live Studio")

# Static mount for images/figures inside documents
app.mount("/docs-static", StaticFiles(directory=str(DOCS_DIR)), name="docs_static")


def ensure_tectonic():
    """Ensure tectonic standalone compiler binary is present."""
    if TECTONIC_BIN.exists() and os.access(str(TECTONIC_BIN), os.X_OK):
        return str(TECTONIC_BIN)

    # Check system path
    sys_tectonic = shutil.which("tectonic")
    if sys_tectonic:
        return sys_tectonic

    # Check ~/.local/bin
    user_tectonic = Path.home() / ".local" / "bin" / "tectonic"
    if user_tectonic.exists():
        shutil.copy(str(user_tectonic), str(TECTONIC_BIN))
        TECTONIC_BIN.chmod(0o755)
        return str(TECTONIC_BIN)

    # Auto-download official standalone binary release
    print("[LocalTeX] Downloading standalone tectonic compiler...")
    url = "https://github.com/tectonic-typesetting/tectonic/releases/download/tectonic%400.17.0/tectonic-0.17.0-x86_64-unknown-linux-gnu.tar.gz"
    tar_path = BIN_DIR / "tectonic.tar.gz"
    urllib.request.urlretrieve(url, str(tar_path))
    with tarfile.open(str(tar_path), "r:gz") as tar:
        tar.extractall(path=str(BIN_DIR))
    tar_path.unlink(missing_ok=True)
    TECTONIC_BIN.chmod(0o755)
    print("[LocalTeX] Tectonic ready at", TECTONIC_BIN)
    return str(TECTONIC_BIN)


class CompileRequest(BaseModel):
    project: str = "sample"
    filename: str = "main.tex"
    content: str


@app.get("/api/projects")
def list_projects():
    """List all document projects and their files."""
    projects = {}
    for p in sorted(DOCS_DIR.iterdir()):
        if p.is_dir():
            files = [f.name for f in sorted(p.iterdir()) if f.is_file() and f.suffix in (".tex", ".md", ".bib", ".sty", ".cls", ".txt")]
            has_pdf = (p / "main.pdf").exists() or any(f.suffix == ".pdf" for f in p.iterdir())
            projects[p.name] = {
                "name": p.name,
                "files": files,
                "has_pdf": has_pdf,
            }
    return projects


@app.get("/api/file")
def get_file(project: str, filename: str):
    """Retrieve text content of a project file."""
    fpath = DOCS_DIR / project / filename
    if not fpath.exists() or not fpath.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    return {
        "project": project,
        "filename": filename,
        "content": fpath.read_text(encoding="utf-8", errors="replace"),
    }


@app.post("/api/compile")
def save_and_compile(req: CompileRequest):
    """Save content to disk and compile LaTeX using Tectonic."""
    p_dir = DOCS_DIR / req.project
    if not p_dir.exists():
        p_dir.mkdir(parents=True, exist_ok=True)

    target_file = p_dir / req.filename
    target_file.write_text(req.content, encoding="utf-8")

    # If it's a LaTeX file, compile to PDF
    if req.filename.endswith(".tex"):
        tectonic_cmd = ensure_tectonic()
        t0 = time.time()
        try:
            proc = subprocess.run(
                [tectonic_cmd, req.filename],
                cwd=str(p_dir),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                timeout=45,
            )
            elapsed = round(time.time() - t0, 2)
            pdf_name = req.filename.replace(".tex", ".pdf")
            pdf_path = p_dir / pdf_name
            if proc.returncode == 0 and pdf_path.exists():
                return {
                    "ok": True,
                    "elapsed": elapsed,
                    "pdf_url": f"/api/pdf?project={req.project}&filename={pdf_name}",
                    "log": proc.stdout,
                }
            else:
                return {
                    "ok": False,
                    "elapsed": elapsed,
                    "error": "Compilation failed.",
                    "log": proc.stdout or "Error running tectonic.",
                }
        except subprocess.TimeoutExpired:
            return {"ok": False, "elapsed": 45, "error": "Compilation timed out after 45s."}
        except Exception as e:
            return {"ok": False, "elapsed": round(time.time() - t0, 2), "error": str(e)}

    return {"ok": True, "elapsed": 0.0, "message": f"{req.filename} saved."}


@app.get("/api/pdf")
def get_pdf(project: str, filename: str = "main.pdf"):
    """Serve the compiled PDF file inline."""
    pdf_path = DOCS_DIR / project / filename
    if not pdf_path.exists():
        # Try compiling main.tex if available
        tex_path = DOCS_DIR / project / "main.tex"
        if tex_path.exists():
            save_and_compile(CompileRequest(project=project, filename="main.tex", content=tex_path.read_text(encoding="utf-8")))
    if pdf_path.exists():
        return FileResponse(
            str(pdf_path),
            media_type="application/pdf",
            headers={"Content-Disposition": f"inline; filename={filename}"},
        )
    raise HTTPException(status_code=404, detail="PDF not found.")


@app.get("/", response_class=HTMLResponse)
def index_view():
    """Serve the LocalTeX single-page editor interface."""
    html = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>LocalTeX Live Studio</title>
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
  <style>
    :root {
      --bg: #090d16;
      --panel-bg: #0f172a;
      --card-bg: #1e293b;
      --border: #334155;
      --text: #f8fafc;
      --text-muted: #94a3b8;
      --accent: #0284c7;
      --accent-hover: #0369a1;
      --success: #16a34a;
      --danger: #dc2626;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
    body { background: var(--bg); color: var(--text); height: 100vh; display: flex; flex-direction: column; overflow: hidden; }

    header {
      background: var(--panel-bg);
      border-bottom: 1px solid var(--border);
      padding: 10px 18px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      flex-shrink: 0;
    }
    .brand {
      display: flex;
      align-items: center;
      gap: 10px;
      font-weight: 700;
      font-size: 15px;
      color: #fff;
    }
    .badge-tag {
      background: var(--accent);
      color: #fff;
      font-size: 11px;
      font-weight: 700;
      padding: 3px 8px;
      border-radius: 4px;
      letter-spacing: 0.05em;
    }
    .controls {
      display: flex;
      align-items: center;
      gap: 10px;
    }
    select, button {
      background: #0f172a;
      color: #fff;
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 6px 12px;
      font-size: 12.5px;
      font-weight: 600;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      transition: all 0.15s ease;
    }
    select:focus, button:hover {
      border-color: var(--accent);
      background: #1e293b;
    }
    button.btn-primary {
      background: var(--accent);
      border-color: var(--accent);
    }
    button.btn-primary:hover {
      background: var(--accent-hover);
    }
    .status-pill {
      font-size: 11px;
      font-family: 'JetBrains Mono', monospace;
      color: var(--text-muted);
      display: flex;
      align-items: center;
      gap: 6px;
    }
    .status-dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: var(--success);
    }
    .status-dot.building { background: #f59e0b; animation: pulse 1s infinite; }
    .status-dot.error { background: var(--danger); }
    @keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.3; } }

    main {
      flex: 1;
      display: flex;
      overflow: hidden;
      position: relative;
    }
    .pane {
      flex: 1;
      height: 100%;
      display: flex;
      flex-direction: column;
      position: relative;
    }
    .pane-editor {
      border-right: 1px solid var(--border);
      background: #090d16;
    }
    .pane-header {
      background: #131b2e;
      border-bottom: 1px solid var(--border);
      padding: 7px 16px;
      font-size: 11px;
      font-weight: 700;
      color: var(--text-muted);
      display: flex;
      justify-content: space-between;
      align-items: center;
      text-transform: uppercase;
      letter-spacing: 0.05em;
    }
    textarea.code-editor {
      flex: 1;
      background: transparent;
      color: #f1f5f9;
      border: none;
      padding: 16px;
      font-family: 'JetBrains Mono', 'Fira Code', Consolas, monospace;
      font-size: 13.5px;
      line-height: 1.6;
      resize: none;
      outline: none;
      white-space: pre;
      overflow-wrap: normal;
      overflow-x: auto;
    }
    .pane-preview {
      background: #1e293b;
    }
    iframe.pdf-frame {
      width: 100%;
      height: 100%;
      border: none;
      background: #334155;
    }
    .log-tray {
      position: absolute;
      bottom: 0;
      left: 0;
      right: 0;
      background: #0f172a;
      border-top: 2px solid var(--danger);
      max-height: 180px;
      overflow-y: auto;
      padding: 12px 16px;
      font-family: monospace;
      font-size: 11px;
      color: #f87171;
      display: none;
      z-index: 50;
      white-space: pre-wrap;
    }
  </style>
</head>
<body>
  <header>
    <div class="brand">
      <span class="badge-tag">LocalTeX</span>
      <span>Live LaTeX & Document Studio</span>
    </div>
    <div class="controls">
      <div style="display:flex; align-items:center; gap:6px;">
        <span style="font-size:11px; color:var(--text-muted); font-weight:600;">Project:</span>
        <select id="project-select" onchange="onProjectChanged()"></select>
      </div>

      <div style="display:flex; align-items:center; gap:6px;">
        <span style="font-size:11px; color:var(--text-muted); font-weight:600;">File:</span>
        <select id="file-select" onchange="onFileChanged()"></select>
      </div>

      <button class="btn-primary" onclick="recompile()">
        <i class="fa-solid fa-bolt"></i> Recompile (Ctrl+S)
      </button>

      <a id="open-pdf-btn" href="#" target="_blank" style="text-decoration:none;">
        <button type="button">
          <i class="fa-solid fa-file-pdf"></i> Open PDF
        </button>
      </a>

      <div class="status-pill">
        <span class="status-dot" id="status-dot"></span>
        <span id="status-text">Ready</span>
      </div>
    </div>
  </header>

  <main>
    <div class="pane pane-editor">
      <div class="pane-header">
        <span id="editor-title">main.tex</span>
        <span style="font-size:10px; color:#64748b;">Press Ctrl+S to Recompile</span>
      </div>
      <textarea id="code-area" class="code-editor" spellcheck="false"></textarea>
      <div class="log-tray" id="log-tray"></div>
    </div>

    <div class="pane pane-preview">
      <div class="pane-header">
        <span>Rendered Live Preview</span>
        <span id="preview-meta">PDF View (Auto-Compiled)</span>
      </div>
      <iframe id="pdf-view" class="pdf-frame"></iframe>
    </div>
  </main>

  <script>
    let currentProjects = {};
    const projectSelect = document.getElementById('project-select');
    const fileSelect = document.getElementById('file-select');
    const codeArea = document.getElementById('code-area');
    const pdfView = document.getElementById('pdf-view');
    const statusDot = document.getElementById('status-dot');
    const statusText = document.getElementById('status-text');
    const logTray = document.getElementById('log-tray');
    const editorTitle = document.getElementById('editor-title');
    const openPdfBtn = document.getElementById('open-pdf-btn');

    async function loadProjects() {
      try {
        const res = await fetch('/api/projects');
        currentProjects = await res.json();
        projectSelect.innerHTML = '';
        Object.keys(currentProjects).forEach(pName => {
          const opt = document.createElement('option');
          opt.value = pName;
          opt.textContent = pName;
          projectSelect.appendChild(opt);
        });
        if (projectSelect.value) {
          onProjectChanged();
        }
      } catch (err) {
        console.error('Failed to load projects:', err);
      }
    }

    function onProjectChanged() {
      const pName = projectSelect.value;
      const proj = currentProjects[pName];
      fileSelect.innerHTML = '';
      if (proj && proj.files.length) {
        proj.files.forEach(f => {
          const opt = document.createElement('option');
          opt.value = f;
          opt.textContent = f;
          if (f === 'main.tex') opt.selected = true;
          fileSelect.appendChild(opt);
        });
        onFileChanged();
      }
    }

    async function onFileChanged() {
      const pName = projectSelect.value;
      const fName = fileSelect.value;
      if (!pName || !fName) return;

      editorTitle.textContent = `${pName} / ${fName}`;
      try {
        const res = await fetch(`/api/file?project=${pName}&filename=${fName}`);
        const data = await res.json();
        codeArea.value = data.content;

        const pdfName = fName.endsWith('.tex') ? fName.replace('.tex', '.pdf') : 'main.pdf';
        const pdfUrl = `/api/pdf?project=${pName}&filename=${pdfName}&t=${Date.now()}`;
        pdfView.src = pdfUrl;
        openPdfBtn.href = `/api/pdf?project=${pName}&filename=${pdfName}`;
      } catch (err) {
        console.error('Failed to load file:', err);
      }
    }

    async function recompile() {
      const project = projectSelect.value;
      const filename = fileSelect.value;
      const content = codeArea.value;

      statusDot.className = 'status-dot building';
      statusText.textContent = 'Compiling...';
      logTray.style.display = 'none';

      try {
        const res = await fetch('/api/compile', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ project, filename, content })
        });
        const data = await res.json();
        if (data.ok) {
          statusDot.className = 'status-dot';
          statusText.textContent = `Compiled in ${data.elapsed}s`;
          const pdfName = filename.endsWith('.tex') ? filename.replace('.tex', '.pdf') : 'main.pdf';
          pdfView.src = `/api/pdf?project=${project}&filename=${pdfName}&t=${Date.now()}`;
          openPdfBtn.href = `/api/pdf?project=${project}&filename=${pdfName}`;
        } else {
          statusDot.className = 'status-dot error';
          statusText.textContent = 'Compile Error';
          logTray.textContent = data.log || data.error || 'Compilation failed';
          logTray.style.display = 'block';
        }
      } catch (err) {
        statusDot.className = 'status-dot error';
        statusText.textContent = 'Network Error';
      }
    }

    window.addEventListener('keydown', (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key === 's') {
        e.preventDefault();
        recompile();
      }
    });

    loadProjects();
  </script>
</body>
</html>
"""
    return HTMLResponse(content=html)


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8080"))
    ensure_tectonic()
    print(f"[LocalTeX] Live Studio starting on http://0.0.0.0:{port}")
    uvicorn.run(app, host="0.0.0.0", port=port)
