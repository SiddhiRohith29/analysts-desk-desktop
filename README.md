# The Analyst's Desk — Desktop App (Tauri)

This turns the job tracker into a real installable desktop application
(`.exe` on Windows, `.dmg`/`.app` on macOS, `.AppImage`/`.deb` on Linux).
The job feed is fetched natively from Rust, so there's **no CORS wall** and your
Apify token travels only from the app to Apify.

---

## What's inside
```
analysts-desk-desktop/
├─ app-icon.png            ← source icon (1024px)
├─ package.json            ← Tauri CLI scripts
├─ src/
│  └─ index.html           ← the full app (UI + logic)
└─ src-tauri/
   ├─ Cargo.toml           ← Rust dependencies
   ├─ build.rs
   ├─ tauri.conf.json      ← app/window/bundle config
   ├─ capabilities/default.json
   ├─ icons/               ← prebuilt icon set (png/ico/icns)
   └─ src/
      ├─ main.rs
      └─ lib.rs            ← the native `fetch_jobs` command
```

---

## One-time setup
You need two toolchains installed (both free):

> **Don't want to install anything?** Skip this and build in the cloud instead —
> see **BUILD-IN-CLOUD.md**. GitHub builds signed installers for all three OSes
> for you, no local Rust/Node required.


1. **Rust** — https://rustup.rs  (gives you `cargo`)
2. **Node.js** — https://nodejs.org  (gives you `npm`)

Plus the platform build prerequisites Tauri lists here:
https://v2.tauri.app/start/prerequisites/
- **Windows:** Microsoft C++ Build Tools + WebView2 (preinstalled on Win 11).
- **macOS:** Xcode Command Line Tools (`xcode-select --install`).
- **Linux:** `libwebkit2gtk-4.1-dev`, `build-essential`, `libssl-dev`, `libayatana-appindicator3-dev`, `librsvg2-dev` (names vary by distro).

---

## Build the installer
From inside the `analysts-desk-desktop/` folder:

```bash
npm install          # fetches the Tauri CLI
npm run build        # compiles the native app + installer
```

The finished installer/app lands in:
```
src-tauri/target/release/bundle/
```
(e.g. `…/bundle/msi/*.msi` or `nsis/*.exe` on Windows,
`…/bundle/dmg/*.dmg` on macOS, `…/bundle/appimage/*.AppImage` on Linux).

To just run it while developing (no installer): `npm run dev`.

Want to swap the icon? Replace `app-icon.png` and run `npm run icon` to
regenerate the full set, then build again.

---

## Using the app
1. Launch it. It opens with a bundled snapshot of roles, so it works instantly.
2. Click **⚙ Data & API**, paste your **Apify API token**
   (console.apify.com → Settings → Integrations → API tokens), set your titles /
   locations / time range / max results, and hit **Save & fetch fresh jobs**.
3. Browse, filter, mark **Applied** (a popup confirms and can save the JD), set a
   **pipeline stage** (Applied → Phone screen → Onsite → Offer / Rejected), and
   click **Apply on [platform]** to open the employer's page.
4. **⤓ Export CSV** downloads your full applications log.

All data — token, résumé, applied/saved history, stages — is stored locally by the
app on your machine.

### Cost reminder
The Apify Actor bills per result (~$0.012/job free tier). Keep **Max results**
around 100 and fetch once a day to keep spend low.

---

## Notes
- The same `src/index.html` also runs as a plain file in a browser, or behind the
  included `server.js` proxy (see the non-desktop package) — the app auto-detects
  which environment it's in and picks the right fetch path (Tauri → browser proxy →
  direct).
- Code-signing is optional. Unsigned builds run fine locally; for distribution to
  others, see Tauri's signing guide for Windows/macOS to avoid OS warnings.
