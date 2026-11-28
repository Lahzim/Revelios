# OpenAI Realtime persona test

## Shared FastAPI integration

From the project directory, install the declared dependencies in a Python 3.12 environment and start the shared application:

```bash
source .venv/bin/activate
uvicorn app.main:app --port 8000
```

Open http://127.0.0.1:8000/voice/demo. The demo creates a shared session, uses the existing case and persona prompt with OpenAI Realtime over WebRTC, and stores the text transcripts in the local session database. It ends the session through the shared API; the current feedback is still explicitly a stub. Transcripts can arrive out of order because voice input transcription is asynchronous; do not treat them as a validated clinical assessment. Never use real patient data in this demo. The Realtime `/voice/realtime` endpoint exchanges an SDP offer using the server key; the older `/voice/token` endpoint remains a non-mock placeholder.

The `instructions` field returned by `POST /sessions` is now empty: the full patient prompt is used only by the backend when creating a Realtime session. The public recall endpoint returns 403 in non-mock mode until trusted caller authentication is implemented; internal engine calls can still use `core.recall`. This is an intentional change to the provisional API, so P1/P2 callers must coordinate before relying on those fields or routes. It reduces accidental exposure but does not guarantee a model will never reveal hidden facts.

The demo associates voice transcription with Realtime item IDs and keeps interrupted or unmatched patient output out of the saved transcript. `transcript_complete` can be false or unknown; a stub report with no gate evidence reports coverage as unavailable, not zero. Closing a tab attempts a best-effort session end and marks the transcript incomplete; browsers cannot guarantee that queued writes or cleanup requests will arrive. Session startup can be cancelled or times out after 30 seconds. A pending provider call is hung up on the server if a call ID is available, but cleanup and billing cannot be guaranteed when the upstream request times out without returning an ID.

## Standalone prototype

Set `OPENAI_API_KEY=your-key` in `.env`, then run `python3 server.py` in this directory and open http://127.0.0.1:8765. Restart the server after editing `.env`. Start a session and allow microphone access; you can speak or type. Use a headset to reduce echo. End the session to switch personas. Sessions automatically close after five minutes to limit accidental usage; this is not a spending cap. OpenAI usage may be billable, so monitor the Avelios key budget.

The local backend exchanges the browser's WebRTC offer with OpenAI; the long-lived key is never sent to the browser. The UI shows connection, speech, transcript, usage and error events. The terminal reports session setup and request IDs for failed requests, without logging keys, audio or dialogue. Only use synthetic data. This is a prototype: the case is drawn from the Avelios slides, is not medically reviewed, and has no fact gate or clinical validation. Do not expose this local server publicly.
