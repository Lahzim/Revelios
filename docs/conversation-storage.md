# Conversation storage and access

The FastAPI demo saves sessions and transcripts to the SQLite file selected by `DB_PATH` (default: `bedside.sqlite` in the server's working directory). Back up that file and its SQLite journal/WAL files consistently while the server is stopped, or use SQLite's backup API. Existing rows are migrated in place; missing historical metadata stays unknown.

On the voice demo, enter the student ID before starting. End the session and use **Download conversation JSON**. To find older sessions, enter the same ID, choose **Find saved sessions for student ID**, select a session, and download it. The event timestamp is the time the browser received a transcript event, not a measurement of exactly when speech occurred. Matched turns appear in question-and-answer order; unmatched fragments are placed approximately using their event times. Patient audio is not recorded, and generated transcript text is not proof it was heard.

The browser keeps unsaved text and response drafts in local storage until saved or recovered. If a save fails or the tab closes, reopen the app on the same browser, enter the student ID and access token if configured, then choose **Retry unsaved transcripts**. End any active session in that tab before recovering. Entries belonging to other students cannot be recovered with the current student's token and remain queued. Local storage is not encrypted; use a trusted device. A browser or operating-system failure, unavailable storage, upstream transcription failure, or unreceived audio can still result in an incomplete record. Review activity errors and the `transcript_complete` field. Do not clear browser storage before recovering pending entries.

## Shared access

Without configuration, student/session endpoints are limited to loopback clients. Do not rely on this behind a reverse proxy that presents remote clients as loopback; use per-student tokens instead. For shared use, assign each student a different randomly generated token (at least 16 characters) and set `MEDLEARN_STUDENT_TOKENS` to a JSON object in the server environment, for example:

```
MEDLEARN_STUDENT_TOKENS={"student-a":"replace-with-a-long-random-token","student-b":"replace-with-another-long-random-token"}
```

Generate tokens privately with `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Enter the matching student token in the demo's password field; API clients send it in the `X-Medlearn-Token` header. The token mapping is server configuration, so the administrator must provision IDs and distribute tokens securely. The tokens are shared secrets, not a full account system. Use HTTPS for any network access, protect the environment file and database, and do not put real tokens in version control. A missing, malformed, duplicate or too-short token configuration fails closed for student endpoints. Existing sessions are available to the token configured for their saved student ID.
