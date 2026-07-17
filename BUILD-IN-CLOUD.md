# Build installers in the cloud (no Rust/Node on your machine)

This project ships with a GitHub Actions workflow (`.github/workflows/build.yml`)
that compiles **The Analyst's Desk** into installers for **Windows, macOS
(Apple Silicon + Intel), and Linux** — all on GitHub's free build machines. You
never install Rust or Node locally.

---

## One-time setup (about 5 minutes)

1. **Create a free GitHub account** at github.com if you don't have one.

2. **Make a new repository** (e.g. `analysts-desk-desktop`). Keep it Private if
   you prefer.

3. **Upload this project** into the repo. Two easy ways:
   - *Web UI:* on the repo page → **Add file → Upload files** → drag in the whole
     `analysts-desk-desktop` folder contents → Commit.
   - *Command line:*
     ```bash
     cd analysts-desk-desktop
     git init
     git add .
     git commit -m "Initial commit"
     git branch -M main
     git remote add origin https://github.com/<you>/analysts-desk-desktop.git
     git push -u origin main
     ```

That's it. The workflow is already in the repo and ready.

---

## Build the installers — two options

### A) Quick build (artifacts, no release)
1. Go to the repo's **Actions** tab.
2. Pick **"Build desktop installers"** → **Run workflow** → **Run**.
3. Wait ~10–20 min. When the run finishes, open it and scroll to **Artifacts**.
4. Download the `installers-*` zips — they contain the `.exe`/`.msi`, `.dmg`,
   `.AppImage`/`.deb` for each OS.

### B) Versioned release (recommended for sharing)
Push a version tag and the workflow publishes a **draft GitHub Release** with all
installers attached:
```bash
git tag v1.0.0
git push origin v1.0.0
```
Then go to **Releases**, review the draft, and click **Publish**. Anyone can
download the right installer from that release page.

---

## Optional: code-sign so others don't get OS warnings

Unsigned apps run fine for *you*, but other people may see a Windows SmartScreen
or macOS Gatekeeper warning. To sign automatically during the cloud build, add
these as **repo secrets** (Settings → Secrets and variables → Actions → New
repository secret). The workflow already reads them.

**macOS (requires a paid Apple Developer account):**
| Secret | What it is |
|---|---|
| `APPLE_CERTIFICATE` | Base64 of your `.p12` Developer ID cert |
| `APPLE_CERTIFICATE_PASSWORD` | password for that `.p12` |
| `APPLE_SIGNING_IDENTITY` | e.g. `Developer ID Application: Your Name (TEAMID)` |
| `APPLE_ID` | your Apple ID email |
| `APPLE_PASSWORD` | an app-specific password for notarization |
| `APPLE_TEAM_ID` | your 10-char Apple Team ID |

**Windows:** signing needs a code-signing certificate from a CA (e.g. an OV/EV
cert). Once you have a `.pfx`, follow Tauri's Windows signing guide and add the
matching secrets. Without it the `.exe`/`.msi` are still fully usable — just
unsigned.

If you add no secrets at all, the build still succeeds and produces **unsigned**
installers. Nothing breaks.

---

## What the workflow does (plain English)
- Spins up a fresh Windows, macOS, and Linux machine in parallel.
- Installs Node + Rust + (on Linux) the WebKit system libraries.
- Runs `npm install` then Tauri's official build action.
- Collects the finished installers and either attaches them to a release (tag run)
  or uploads them as artifacts (manual run).

Everything is defined in `.github/workflows/build.yml` — you can tweak OS targets
or app name there anytime.
