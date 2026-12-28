# Map Mysteries studio
Makes and schedules four short videos a day. `DAILY.md` is what the daily run follows; `autopilot.py` posts through Buffer; `log/LOG.md` is the readable log.

**Off switch:** add a file named `PAUSE` to the top of this repository. Nothing new is posted while it exists, and the next daily run cancels anything still waiting. To stop posts already waiting for today straight away, pause the queue in the Buffer app.

Tests: `python3 tests/test_autopilot.py`. Maps: Natural Earth (public domain). Voice: Google Gemini text-to-speech, with Kokoro (Apache-2.0) as the backup. Every video has the owner's chosen beat (`lib/clubbeat.py`) under it.
