# Interactive Date Surprise

Run `python server.py` from this directory (Python 3.10+; no runtime packages). Open `http://127.0.0.1:8000`. Use the Sender Studio screen list or dropdown to edit every text field and replace any photo across all nine content pages and nine transitions. Click **Save surprise** when ready. The editor is responsive on mobile and desktop. Keep the private edit link to reopen the editor. Send only the recipient link to your friend. The editor displays separate copyable links after the first save. **Open saved screen** previews the currently selected screen after saving.

The server stores overrides and photos in SQLite. The recipient pages use the exported designs, with navigation rewritten to stay inside the current surprise. All nine content pages and all nine transition screens have editable copy; each content page has photo slots. The invitation details carry into the finale. The quiz questions, options, and correct answers are editable. Recipient game state and any prototype reply notes are not submitted to the backend.

API: `GET /api/schema` lists fields; `POST /api/surprise` creates a surprise from a JSON object keyed by field ID; `GET` and `PUT /api/surprise/{id}` require the edit secret as a Bearer token. PUT replaces the complete set of overrides. Photos are JPEG, PNG, or WebP data URLs (editor limit 3 MB each, 24 MB total request). Default photos, fonts, and Tailwind styling may need internet access.

To share across devices, deploy behind HTTPS on a host with persistent storage; the local address is only reachable on your computer. Set `HOST`, `PORT`, and `SURPRISE_DB` as needed for hosting. Before allowing public sign-ups, add request rate limits, storage quotas, and an access/deletion policy. Treat both links as sensitive and back up the database. The bundled server is a starter, not a hardened production deployment.

The compiled templates and schema ship ready to run. To regenerate after editing the original export, install `beautifulsoup4` and run `python build.py`. Regeneration may change field IDs, so do not rebuild against a live database without migrating overrides.


## Local setup: response tracking and sound

1. Install Python 3.10+.
2. In this folder run `python -m venv .venv` and activate it.
3. Run `pip install -r requirements.txt`.
4. Copy `.env.example` to `.env` and adjust settings.
5. The server uses the included `static/romantic.mp3` by default. Tap **Play music** on a recipient page to start playback. You can set `MUSIC_URL` to use a different licensed track. Playback stops when a page navigates; tap Play on the next page to restart it.
6. Run `python server.py` and open `http://127.0.0.1:8000`.

The recipient can submit envelope selections, quiz answers, flip-card opens,
gift opening, and final date confirmation. The sender's private edit link
opens the dashboard; click **Refresh Responses** to load recorded events.

### Environment variables

- `ENABLE_RESPONSE_TRACKING=true|false`: accept or reject recipient events.
- `ENABLE_RESPONSE_DASHBOARD=true|false`: show/hide the sender dashboard.
- `ENABLE_BACKGROUND_MUSIC=true|false`: enable the music control.
- `ENABLE_SOUND_EFFECTS=true|false`: enable the generated chime and sound toggle.
- `MUSIC_URL=/static/romantic.mp3`: URL for the licensed/original MP3.
- `SURPRISE_DB=surprises.sqlite3`: SQLite database path.
- `HOST` and `PORT`: server bind address and port.

Never commit `.env`. On Render, enter these variables in the service's
Environment settings. Mount a persistent disk at `/var/data` and set
`SURPRISE_DB=/var/data/surprises.sqlite3`.

The existing surprise database is not included in this source archive. Keep
your existing `surprises.sqlite3` backup if you have saved surprises you need
to preserve. The server creates the response table automatically at startup.

## Recipient links that stop working

Recipient IDs have no expiration timer. Open Sender Studio on your permanent
HTTPS domain before copying the link; the editor uses the domain in your
address bar, so a temporary preview address produces a temporary share URL.
The same SQLite database must be available after restarts and redeployments.
If you move hosts, migrate a backup of that database and copy the recipient
link again on the new domain. If the saved record is gone and you have no
backup, create a new surprise and share its new link.
