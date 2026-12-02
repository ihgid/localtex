# LocalTeX — Zero-Config Self-Hosted LaTeX Live Studio

A clean, standalone dual-pane LaTeX and document editor with instant live compilation. Anyone can download this repo from GitHub, run one command, and start editing LaTeX with an auto-compiling PDF preview locally—**no 5GB TeX Live installation needed**.

---

## Features

- **Zero-Setup Compiler:** Automatically bundles the modern, fast [Tectonic](https://tectonic-typesetting.github.io/) TeX engine. It downloads packages on-the-fly as your document requests them.
- **Dual-Pane Interface:** Edit LaTeX code on the left, see rendered PDF on the right.
- **Fast Hot-Reload:** Press `Ctrl + S` to save and recompile in under 1 second.
- **Project Switcher:** Organize multiple documents in subfolders under `documents/`.
- **Standalone:** Completely independent of any other app or server.

---

## Quickstart

```bash
git clone https://github.com/your-username/localtex.git
cd localtex
./start.sh
```

Then open your browser to:
👉 **`http://localhost:8080`**

---

## Project Structure

```
localtex/
├── app.py                # Standalone FastAPI server & compiler bridge
├── start.sh              # 1-click startup script (auto-checks deps)
├── requirements.txt      # Minimal Python packages (FastAPI, uvicorn)
├── bin/
│   └── tectonic          # Self-contained standalone TeX binary
└── documents/            # Drop your LaTeX projects here!
    └── sample/
        ├── main.tex      # Your LaTeX document
        ├── main.pdf      # Auto-compiled output PDF
        └── figures/      # Image assets
```

---

## How to Add New Documents

Create a new folder under `documents/` (e.g., `documents/my_paper/`), put your `main.tex` and images there, and select it from the top dropdown in the web UI.
