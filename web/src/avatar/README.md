# web/src/avatar/ — the patient's face

Owned by branch `p5-avatar` (Saeb). P4 imports it, never edits it (same deal as `web/src/voice/`).

## For P4: how to use it

```tsx
import { Avatar } from '../avatar'

<div className="h-[480px]">            {/* you decide size and place; the avatar fills its parent */}
  <Avatar
    patient={{ sex: 'M', age: 56 }}     // from the case; picks the model (F/M × <35 / 35–59 / 60+)
    persona={session.persona_id}        // "anxious_talker" | "reserved_downplayer" (or "anxious" | "reserved")
    mood={lastMoodEvent?.tag}           // P2 MoodEvent.tag, any text; optional
    stream={patientStream}              // P1 remote audio MediaStream; optional, gives real lip shapes
    audioLevel={audioLevel}             // P1 0–1; optional, mouth fallback when there is no stream
    onSpeakingChange={setPatientTalking} // optional
  />
</div>
```

- Everything except `persona` is optional. With no inputs it shows the persona's resting face, blinking and looking around.
- The 3D code (three.js, ~230 kB gzip) loads lazily, only when an `<Avatar>` mounts. Models are 12–14 MB each.
- 3D is the default. `mode="2d"` forces the simple SVG face (slow laptop). Without WebGL, or if 3D fails, it switches to 2D on its own. While loading it shows "Loading patient…".
- Keep it mounted for the whole session. Changing `persona`/`mood` is instant; changing the patient's sex or age band reloads the model.
- Full instructions for P4: AVATAR_FOR_P4.txt (sent to Khalil).
- The container gets `data-avatar-status="loading|3d|2d"` and `data-avatar-speaking="true|false"` (handy for tests).

## What it needs from P1 and P2 (nothing breaks while it's missing)

| From | What | Status |
|---|---|---|
| P1 | `audioLevel` 0–1 from `useRealtimeSession()` | in the contract (CLAUDE.md §3) |
| P1 | the remote patient `MediaStream` (`pc.ontrack → e.streams[0]`, today in voice/demo.html) | **ask P1 to expose it** from the hook, e.g. `remoteStream` |
| P2 | `MoodEvent { type: 'mood', tag }` | type exists in web/src/types.ts; engine doesn't emit it yet |

The avatar only listens to the patient audio (HeadAudio has no output). P1 keeps playing the voice; nothing is played twice.

## Age and sex (models.ts)

6 standard VRM 1.0 patients: female/male × young (teen look, <20) / adult (20–59) / elderly (60+), made with
VRM Avatar Maker (realistic MakeHuman bodies). The case patient David Miller, 56 → `patient-adult-M.vrm`.
To change a face: make one at https://avatars.somanyrooms.com/, download the VRM, replace the file.

## Moods

14 patient moods built from FACS action units (Ekman & Friesen) mapped to the model's ARKit face shapes:
neutral, worried, anxious (tense: knitted brows, pressed lips, restless gaze), astonished (raised brows, wide
eyes), sad, happy, relieved, uncomfortable, embarrassed, pain, tired, frustrated, confused, thinking. `moods.ts` maps P2's free text to them. **Intensity** (0–1, `moodIntensity` prop or words like
"slightly"/"very" in the tag) scales the face: the same mood is a hint for a cold and clear for a cancer result.

Smoothness patterns used in `engine.ts`:
- mood changes: critically damped spring (no overshoot, eases in and out like a muscle);
- blinks: ~12/min, asymmetric (fast close, slower open), occasional double blink;
- gaze: mostly at the student, short glances away; mood moves the resting gaze (sad down, thinking up);
- mouth: fast open / slower close envelope, so it follows syllables without chattering;
- teeth: ivory, nudged forward/down a few mm so they show naturally when talking;
- eyes: red-brown iris texture neutralised to a dark brown; brows darkened slightly vs the hair (no green/white brows);
- hair: cut-out at 0.5 with alpha-to-coverage, matte; resolution never below 1× (blocky hair below that);
- rendering: adaptive resolution, 30 fps cap, shaders compiled before the first frame, anisotropic textures,
  soft-blended brows and lashes, pause off-screen.

## Test page

`npm run dev`, then open http://localhost:5173/src/avatar/playground.html. It fakes P1 (audio file or microphone as the patient's
voice) and P2 (mood tags). Not part of the production build.

## Live demo page (whole flow)

`live.html` runs a real interview: voice call (same backend calls as voice/demo.html), the avatar listening to the
patient's audio, then the assessment from /sessions/{id}/end + /debrief. Backend on :8000, `npm run dev`, open
http://localhost:5173/src/avatar/live.html. Until F25 is fixed the backend needs `MEDLEARN_STUDENT_TOKENS` in `.env`
and the token typed into the page. Moods: P2 `mood` events if they arrive, otherwise the patient's own words.
Dev-only; P4's screens replace it. A real call uses the OpenAI Realtime key.

## Assets and licences

- Code: three.js (MIT), three-vrm by pixiv (MIT), HeadAudio by Mika Suominen (MIT).
- `assets/patient-*.vrm`: made with VRM Avatar Maker (https://github.com/ffunch/vrm-avatar-maker). Its assets are
  CC0 (MakeHuman community), so the files can be committed and used freely.
