# GNOME Screenshot Plus

![Application icon](gnome-screenshot-plus.svg)

A standalone GNOME Screenshot-inspired desktop utility written in Python 3 and GTK 3. Capture, preview, export, transcribe and search previous screenshots. Not affiliated with GNOME.

## Install on Ubuntu

```bash
sudo apt update
sudo apt install python3-gi gir1.2-gtk-3.0 maim xdotool xdg-desktop-portal-gnome gnome-screenshot libsecret-tools
chmod +x screenshot-clone.py
read -rsp 'Gemini API key: ' GEMINI_API_KEY; echo
export GEMINI_API_KEY
./screenshot-clone.py
```

Get a key from https://aistudio.google.com/apikey. Do not commit keys. `GOOGLE_API_KEY` is also supported. No pip dependencies are needed; the application calls the Gemini Developer API over HTTPS using Python's standard library. The legacy generateContent endpoint is used for OCR. Gemini model availability depends on your API account.

```bash
sudo ./install.sh
screenshot-plus
screenshot-plus --history
screenshot-plus --no-history
screenshot-plus --auto-ocr
screenshot-plus --ocr-model gemini-3.8-flash
```

The installer also installs the SVG icon and application menu launcher. Run it again to upgrade an existing installation. It never changes your personal history or settings.

### Gemini settings and API key for desktop launches

Click the **key icon next to History** to open Gemini Settings. Edit the OCR model there, paste your key, and choose **Save**. Leave the key blank to retain the current credential. Saving a model change persists the new model without replacing the key. If launched from a terminal with `GEMINI_API_KEY` or `GOOGLE_API_KEY` already exported, choose **Save Environment Key** instead to import it without retyping. The key is stored using the desktop Secret Service (GNOME Keyring on GNOME), not in JSON, SQLite, command-line arguments, or the Git repository. The `libsecret-tools` package supplies `secret-tool`; the user session needs an available and unlocked keyring. No restart is required. **Remove Saved Key** removes the stored credential but does not unset shell environment variables or revoke the key at Google.

Lookup precedence is `GEMINI_API_KEY`, then `GOOGLE_API_KEY`, then the keyring entry. The graphical launcher does not normally read `.bashrc`, so storing the credential in the keyring fixes desktop launches without modifying shell startup files. A terminal with an old environment key still uses that key first. The same credential resolver is used for OCR, embedding, and semantic search. If your keyring is locked, GNOME may prompt for its password. Do not run the app with sudo. Enabling automatic OCR, extracting text manually, and starting semantic search check for credentials first. If none is available, Gemini Settings opens automatically; saving a key resumes the requested action. Cancel skips the request (and leaves automatic OCR disabled if you were just enabling it). The check confirms key availability, not API validity.

## Persistent preferences

The initial capture mode is **Select area to grab**. GUI changes are saved immediately in `${XDG_CONFIG_HOME:-$HOME/.config}/gnome-screenshot-plus/settings.json`; the next launch restores the last selected mode, delay, pointer preference, history, automatic OCR and model. The JSON file is created on the first preference change. Command-line flags and `GEMINI_OCR_MODEL` temporarily override saved settings; only explicit GUI changes persist. For example, `--screen`, `--delay 5`, `--no-include-pointer`, `--no-history`, and `--no-auto-ocr` apply to that launch only. No API key is written to preferences. Turning off history also disables automatic OCR; manual OCR remains available. To reset preferences, close the app and remove the settings JSON (not the history database).

On X11 the mode selected before **Take Screenshot** is used directly. On Wayland, a portal advertising Screenshot API v3 targets can honor supported modes directly. Older GNOME portals use the native `gnome-screenshot` command when installed and permitted by GNOME Shell: area mode starts the rectangle selector immediately and captures on release, without a second capture button. To check whether your GNOME version supports this, run `gnome-screenshot --area --file=/tmp/screenshot-plus-test.png`. Some newer GNOME versions no longer allow the legacy utility to capture on Wayland; on those systems the app falls back to the system picker. It does not modify compositor permissions. Escape cancels a normal area selection. The pointer setting remains controlled by the desktop on Wayland. See https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.Screenshot.html.

## Features

- A compact title-free header with History, Gemini settings, Take Screenshot and an application menu containing **About Screenshot Plus** (version and application information).

- Screen, window and area capture; delay and pointer options. X11 uses maim/xdotool. Wayland uses targeted portal capture, the native GNOME command, or the interactive portal fallback; the delay runs before capture.
- Preview, PNG export, clipboard image copy and one-click **Discard** (trash icon). Discard removes the capture and its OCR/index from local history, clears the preview, and returns to setup without confirmation. It does not move a file to the desktop Trash or remove separately exported files or clipboard contents. A capture opened from History can also be discarded. Already-started cloud OCR requests cannot be recalled.
- Gemini 3.8 Flash OCR: manual extraction on first launch; enable automatic cloud OCR in setup (persistent) or via `--auto-ocr` (current launch). Select and copy the transcription. No translation or summarization is requested. AI transcription can still make errors.
- Persistent SQLite history, thumbnails, timestamp and dimensions, Unicode case-insensitive substring search across recognized text, reopening, export and individual deletion.
- Semantic search using Gemini Embedding 2: when archived OCR succeeds, the text is embedded and its 768-dimensional vector stored locally. In History, enter a query and click **Semantic Search**. The query goes to Gemini; the top 30 indexed screenshots are ranked locally by cosine similarity. Only successfully indexed text is searchable semantically; this is not visual similarity search. Re-extract OCR to index older or failed items. Normal keyword search remains offline.
- OCR and semantic requests run in worker threads. Very large PNGs may exceed the inline API request limit; capture a smaller area. Closing the app during OCR may interrupt the operation; reopen the capture and extract again.

## Privacy and storage

Images, thumbnails, text, metadata and embeddings are stored at `${XDG_DATA_HOME:-$HOME/.local/share}/gnome-screenshot-plus/history.sqlite3`. This is not encrypted. New database files are created with owner-only permissions. Local history is enabled by default; turn it off before sensitive captures. Automatic cloud OCR is **off** by default. Manual OCR sends the image to Google and, if archived, its recognized text for embeddings. Semantic search sends the query to Google. Check your API plan's data-use terms and charges. `--no-history` disables archiving and automatic OCR for new captures, but does not erase existing history or disable the manual OCR button. No automatic retention limit is applied. Individual deletion does not guarantee forensic erasure or delete exported files. Quit before moving or backing up the database.

## Development

```bash
python3 -m unittest discover -s tests -v
python3 -m py_compile screenshot-clone.py
```

Tests exercise capture command construction, preferences and CLI precedence, portal target selection, database operations, semantic ranking and mocked Gemini REST requests. A generated OCR fixture contains no private data. No live API or GTK desktop test is performed by CI. Manual smoke test: capture text, extract, copy, reopen History, search for a word, try semantic search, reopen/export/delete a result, verify an unarchived capture does not appear, change a preference and relaunch, and verify a command-line override does not persist. Capture again, click Discard in Preview, verify setup returns and the screenshot is absent from History, including after any pending OCR completes. Repeat with history disabled. Test a launch without an environment or saved key: manual OCR and semantic search should open Gemini Settings; cancel should send nothing, and saving a key should resume the action. Toggle automatic OCR with no key and cancel; the checkbox should revert. Change only the model and verify the stored key is unchanged. Check the About menu.

## Create a GitHub repository

From this directory on your computer, with `gh` installed and authenticated:

```bash
git init -b main
git add .
git commit -m 'Initial release: screenshot capture, Gemini OCR and history'
gh repo create gnome-screenshot-plus --private --source=. --remote=origin --push
```

Use `--public` instead if you prefer. No open-source license has been selected yet. Do not commit the runtime database or personal captures.

## Update an existing Git checkout

Copy the updated project files into your existing checkout without removing `.git`, run `python3 -m unittest discover -s tests -v`, then commit and push. Run `sudo ./install.sh` to update the installed command and icon.
