# TODO (context + concrete tasks)

Project brief: Evaluate whether an adaptive engagement strategy increases willingness to converse with the Elmo robot. Flow: Elmo opens with a fixed starter question → user speaks → audio captured in ~30 ms frames → VAD finds speech spans → buffered audio to STT → text goes to an engagement-scoring LLM (0–100 + rationale) → response LLM applies an adaptive tactic to raise/maintain engagement → TTS (gTTS from https://pypi.org/project/gTTS/) → playback on laptop/Elmo. All turns, scores, and tactics are logged for later analysis. Google AI Studio models are planned for engagement/response; TTS now uses gTTS (no Gemini TTS).

- [ ] Starter prompt: choose and document the fixed opening question/topic; store in config so runs stay consistent across sessions.
- [x] Config plumbing: parse config/env for mic device, sample rate, model names, API keys (placeholder), and robot connection details; surface CLI flags for overrides. Add TTS language/paths for gTTS output.
- [ ] Safety/persona guardrails: define concise constraints for Elmo persona (tone, boundaries) in system prompts; add a safe default reply path when LLM output is malformed/empty.
- [x] Session logging schema: define CSV/JSON schema (session_id, timestamp, user_text, stt_conf, engagement_score, tactic, reply, latencies); rotate files per session; ensure PII minimization.
- [ ] Analysis script: add notebook/script to load logs and compute engagement score trends, response latency stats, and tactic effectiveness; plot simple charts for the study report.
- [ ] Offline/dry-run mode: mock LLM/TTS/robot to allow pipeline testing without network or hardware; add sample transcripts/audio for regression checks.
- [x] Robot link: implement Elmo connection method (serial/network per https://github.com/S-Andrade/Robots/tree/main/Elmo), including retry/backoff and clear errors when unavailable.
- [ ] Study runbook: document operator steps (consent, calibration, start/stop cues), expected artifacts, and how to switch tactics between sessions for the experiment.
- [x] Audio capture loop: implement in `src/group-13/main.py` a non-blocking stream reading ~30 ms frames; normalize to sample rate expected by Silero; surface callbacks/events for `speech_start` and `speech_end`.
- [x] VAD integration: wrap Silero VAD to emit speech spans with timestamps; tune thresholds for low latency; expose debug logging of VAD decisions. (Fallback energy threshold present; still tune thresholds.)
- [x] Speech buffering: when `speech_start` fires, start accumulating PCM frames; on `speech_end`, package buffer to WAV/array for STT; include max duration guard and silence timeout to avoid overlong segments.
- [x] STT (Faster-Whisper): load model with configurable size/device/compute type; add language auto-detect; request timestamps; return text + confidence; log latency; handle fallback to CPU if GPU unavailable. (Placeholder CPU path present.)
- [x] Engagement evaluator LLM: implement call to Gemini (or configured model) that consumes the latest user utterance (text + optional metadata) and returns `{score_0_100, rationale, concise_action_hint}`; keep deterministic-ish settings (e.g., low temperature). (Falls back to heuristic when no key/library.)
- [x] Engagement evaluator system prompt: describe role (rate user engagement in ongoing conversation with Elmo), scoring rubric (0–100, higher = more engaged), inputs provided (latest utterance, prior score trend if available), and required JSON-ish output keys; include reminder to be concise and avoid generating replies.
- [x] Response/talking LLM: implement call that takes the evaluator output, last few turns, fixed topic, and selected engagement tactic; returns reply text plus optional prosody cues for TTS; allow strategy selection via config or CLI. (Uses Gemini when available; heuristic fallback otherwise.)
- [x] Response system prompt: define persona (Elmo robot facilitator) and include recovery guidance when engagement is low: pick an action (e.g., ask a short personal follow-up, inject light humor, acknowledge and reframe, invite clarification), avoid topic drift, stay brief/safe. Require output format:
  - `Applied action: <action name>`
  - `<single response line>`
- [x] Response parsing: add code to parse the response LLM output into `applied_action` and `reply_text`, store both in logs/CSV for later analysis; validate format and fail loudly if malformed. (Currently structured via ResponseGenerator; add strict parsing when LLM added.)
- [x] Dialogue state manager: track conversation turns, last engagement scores, and chosen tactic; trim history to fit model context; expose a simple policy module to pick the next tactic given recent scores.
- [x] TTS + playback: integrate gTTS as primary; write MP3s to session folder; add playback to laptop speakers (via playsound) and path to send audio to Elmo; handle errors and allow “no-robot” mode. (Elmo upload path still pending.)
- [x] Error handling: add structured exceptions and user-friendly CLI output for VAD/STT/LLM/TTS/robot failures; auto-recover or degrade gracefully. (Events log captures errors; loop guards around STT/LLM/TTS.)
- [x] Logging/telemetry: structured logs with timestamps, VAD/STT durations, engagement scores, chosen tactics, and generated replies; export to CSV/JSON for study analysis; redact PII.
- [x] Testing harness: small offline script to run STT + evaluator on sample audio/text and print score/rationale; add mocks for LLM/TTS to allow pipeline dry runs without network/keys.
- [ ] Study ops docs: note consent/script, fixed opening prompt, start/stop cues, and runbook for configuring devices/keys; document how to switch engagement tactics per session.
