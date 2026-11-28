# Revelios design reference (variation D, Stripi-inspired)

Visual source for the frontend. These are prototype files from the design canvas, NOT production code:
`{{ }}`, `<sc-for>`, `<sc-if>` and `class Component extends DCLogic` are canvas syntax. Rebuild each screen
as React + TypeScript + Tailwind, keeping the exact colours, type sizes/weights, spacing, radii, shadows and motion.

| File | Screen |
|---|---|
| D-Home | Home (mesh background, product tour) |
| D-Login | Sign in, "Welcome Doctor", role choice |
| D-Profile | Profile + horizontal stepper |
| D-ChoosePatient | Folder pile, flip to patient form |
| D-Practise | Practise room: patient folder, avatar, hold to talk, conversation, Help sheet |
| D-Finish | Diagnosis -> Reflection, step by step |
| D-Feedback | Feedback & progress, all parts clickable |
| D-Supervisor | Supervisor: collapsible menu, students, session review, tutor feedback |
| D-CreatePatient | Create a patient: file, personality sliders, hidden facts, live folder preview |

Tokens (Stripi-inspired): primary #533afd, primary-deep #4434d4, primary-press #2e2b8c, primary-soft #665efd,
pale indigo #b9b9f9 / #e9e6ff, brand-dark #1c1e54, ink #0d253d, ink-secondary #273951, ink-mute #64748d,
canvas #ffffff, canvas-soft #f6f9fc, canvas-cream #f5e9d4, hairline #e3e8ee, hairline-input #a8c3de,
mesh-only: ruby #ea2261, magenta #f96bee. Folder: #f5e9d4 / tab #e8d6b5 / paper #fffdf8 / paper line #eadfcb.
Type: Inter 300 (display, negative tracking) / 400 (labels, buttons); Caveat 500 for handwriting in patient files.
Buttons are always pills. Motion <= 0.7s except the slow mesh drift; everything off under prefers-reduced-motion.
