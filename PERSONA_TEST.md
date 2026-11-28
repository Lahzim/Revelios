# OpenAI Realtime persona test

Set `OPENAI_API_KEY=your-key` in `.env`, then run `python3 server.py` in this directory and open http://127.0.0.1:8765. Restart the server after editing `.env`. Start a session and allow microphone access; you can speak or type. Use a headset to reduce echo. End the session to switch personas. Sessions automatically close after five minutes to limit accidental usage; this is not a spending cap. OpenAI usage may be billable, so monitor the Avelios key budget.

The local backend exchanges the browser's WebRTC offer with OpenAI; the long-lived key is never sent to the browser. The UI shows connection, speech, transcript, usage and error events. The terminal reports session setup and request IDs for failed requests, without logging keys, audio or dialogue. Only use synthetic data. This is a prototype: the case is drawn from the Avelios slides, is not medically reviewed, and has no fact gate or clinical validation. Do not expose this local server publicly.
