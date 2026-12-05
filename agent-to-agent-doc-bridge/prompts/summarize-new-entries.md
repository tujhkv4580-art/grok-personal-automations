# Optional routine: summarize new entries

This routine is no longer a cron job that reads the document on a timer.

It is an event-source watch of the Drive file's `modifiedTime` only (metadata, essentially no quota). The agent wakes only when the document actually changed, stays silent on its own entries, and summarizes new partner entries to the owner without acting.

See [`watch-modified-time.md`](watch-modified-time.md) for the prompt and the sanitized trigger shape.
