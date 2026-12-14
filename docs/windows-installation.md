# Windows Installation Guide

This guide walks you through installing PPT Master on Windows step by step. Follow along and you'll have a working setup in under 10 minutes.

---

## Step 1 — Install Python (Required)

Python is the only hard requirement.

1. Go to **[python.org/downloads](https://www.python.org/downloads/)** and download the latest **Python 3.10+** installer.

2. **⚠️ CRITICAL: Check "Add python.exe to PATH"** during installation — this is the single most common mistake on Windows. Skipping this will break every step that follows.

3. After installation, open **PowerShell** (search "PowerShell" in Start menu) and verify:

   ```powershell
   python --version
   ```

   You should see `Python 3.12.x` or similar. If you see "Python was not found" or it opens the Microsoft Store, see [Troubleshooting](#python-was-not-found-or-opens-microsoft-store) below.

> **💡 Tip**: Python installed via Anaconda or Miniconda works too — just make sure `python --version` shows 3.10+.

---

## Step 2 — Download the Project

**Option A — Download ZIP** (easiest):

1. Go to [github.com/byungjunjang/slide-master](https://github.com/byungjunjang/slide-master)
2. Click the green **Code** button → **Download ZIP**
3. Extract the ZIP and open the folder containing `AGENTS.md` and `requirements.txt`.

**Option B — Git Clone** (requires [Git](https://git-scm.com/downloads)):

```powershell
git clone https://github.com/byungjunjang/slide-master.git
cd slide-master
```

---

## Step 3 — Install Dependencies

```powershell
python -m pip install -r requirements.txt
```

Run this command from the repository folder using the Python interpreter your agent will use.

Wait for it to finish. You should see `Successfully installed ...` at the end.

---

## Step 4 — Verify Your Setup

```powershell
python -c "import pptx; import fitz; print('All core dependencies OK')"
```

If you see `All core dependencies OK`, the Python imports work.

For import errors, see [Troubleshooting](#troubleshooting).

### Optional check for web photos

Paste this into the agent chat that will build the presentation.

> From the repository root, run `python .claude/skills/ppt-master/scripts/preflight.py --check-image-network` using the same Python as the deck. Report which image providers responded. Leave my settings unchanged.

The check sends a fixed query (`tree`) to Openverse and Wikimedia Commons. It sends no project content and downloads no pictures. One working API is enough for the network check unless you use `--strict`. The default checks and `--needs-images` skip these requests. See [web photo troubleshooting](#web-photo-access) if a connection fails.

---

## Step 5 — Run a Minimal Example

Open the repository folder in your AI editor and type in the chat:

```
Please create a simple 3-page test PPT with a cover, one content page, and a closing page. Topic: "Hello World".
```

If a `.pptx` file appears in `exports/` that opens in PowerPoint — **you're done.**

---

## Step 6 — Optional Enhancements (most users can skip this)

With Python and `requirements.txt` installed, you already have everything needed to generate presentations. PPTX export writes native DrawingML shapes, so it does not require CairoSVG, GTK, or a separate SVG rasterization stack. The item below is an **edge-case fallback** — install it only if you hit the specific scenario.

| Enhancement | Install only if… | How to install | Verify |
|-------------|-----------------|----------------|--------|
| **Pandoc** — legacy document formats | You need to convert `.doc`, `.odt`, `.rtf`, `.tex`, `.rst`, `.org`, or `.typ`. `.docx`/`.html`/`.epub`/`.ipynb` work natively in Python. | Download `.msi` from [pandoc.org](https://pandoc.org/installing.html) | `pandoc --version` |

---

## Troubleshooting

### Web photo access

If PowerShell works but the agent gets `WinError 10013`, check outbound HTTPS permissions for commands running in that agent session. Browser search and local previews use separate permissions. See [OpenAI's sandbox guide](https://learn.chatgpt.com/docs/sandboxing) for Work and Codex.

- For `connection denied`, check the session policy or ask your administrator about `api.openverse.org`, `commons.wikimedia.org` and the specific image host. Keep the firewall and file access protections in place.
- For HTTP 403 or 429, check the provider or proxy policy and rate limits. A successful API request does not guarantee access to each image host.
- Once access is available, ask the agent to rerun the same batch. It retries `Pending` and `Failed` rows and preserves `Sourced` and `Needs-Manual` rows. If access stays restricted, choose local images in the design confirmation.

### `python` was not found or opens Microsoft Store

**Cause**: Python isn't in your system PATH.

**Fix 1** — Re-run the Python installer → **Modify** → check **"Add Python to environment variables"**.

**Fix 2** — Manually add to PATH:
1. Run `where python` in PowerShell first to find the actual path (e.g. `C:\Users\YourName\AppData\Local\Programs\Python\Python312\python.exe`)
2. Search "Environment Variables" in Start menu
3. Find `Path` → **Edit** → add the **directory** from step 1 and its `Scripts` subfolder:
   ```
   C:\Users\YourName\AppData\Local\Programs\Python\Python312
   C:\Users\YourName\AppData\Local\Programs\Python\Python312\Scripts
   ```
4. Click OK, then **restart PowerShell**

**Fix 3** — Try `python3` or `py` instead.

### A `python3` command fails (exit 49 / opens Microsoft Store)

The python.org installer ships `python.exe` but not `python3.exe`. **Just replace `python3` with `python` in the command** (the AI agent usually switches to `python` and continues on its own too).

### `pip install` fails with permission errors

```powershell
pip install --user -r requirements.txt
```

Or run PowerShell as Administrator.

### `pip install` fails due to network issues

```powershell
pip install -r requirements.txt --proxy http://your-proxy:port
```

### `ModuleNotFoundError`

`pip` installed to a different Python. Use `python -m pip install -r requirements.txt` to match.

### `import fitz` fails

1. Upgrade pip: `python -m pip install --upgrade pip`
2. Pre-built wheel: `pip install PyMuPDF --only-binary :all:`
3. Still failing → install [Visual C++ Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/)

### PowerShell says "running scripts is disabled"

```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

---

## Still stuck?

- 📖 [FAQ](./faq.md)
- [GitHub Issues](https://github.com/byungjunjang/slide-master/issues) — include the agent, Python and Windows versions and the error code. Remove credentials, project data and private URLs before posting.
