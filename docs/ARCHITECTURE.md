# Architecture Deep-Dive

## Data Flow

```
Webcam
  │  30fps BGR frames
  ▼
PostureDetector (vision/pose_detector.py)
  │  MediaPipe BlazePose Full — 33 landmarks
  │  → PostureFrame { score, angles, frame_b64, alert_level }
  ▼
FastAPI WebSocket /ws/posture (api/main.py)
  │  RL decision every frame
  │  DB write every 5 s
  ▼
PPOAgent.decide(obs) (rl_brain/ppo_agent.py)
  │  9-dim state vector
  │  → action: do_nothing | gentle_nudge | firm_nudge | break_reminder
  ▼
NudgeEngine.generate_nudge(req) (agentic/llm_nudge.py)
  │  Builds context-aware prompt with active window + severity
  │  → Ollama /api/generate → NudgeResponse.message
  ▼
WebSocket /ws/nudges broadcast
  │
  ▼
React Frontend
  ├─ ScoreRing + AngleBars (live frame data)
  ├─ CameraFeed (annotated JPEG stream)
  ├─ NudgeToasts (nudge.message display)
  └─ dismiss → POST /api/feedback → PPOAgent.feedback(reward)
```

## PPO State Vector

| Index | Feature | Range | Notes |
|-------|---------|-------|-------|
| 0 | `posture_score` | 0–1 | Current BlazePose score |
| 1 | `secs_since_alert` (norm) | 0–1 | Max 1800 s |
| 2 | `consecutive_bad_frames` (norm) | 0–1 | Max 300 |
| 3 | `hour_of_day` | 0–1 | 0=midnight, 1=23:00 |
| 4 | `is_deep_work` | 0/1 | IDE/terminal detected |
| 5 | `session_length` (norm) | 0–1 | Max 480 min |
| 6 | `alert_dismissed_ratio` | 0–1 | Annoyance proxy |
| 7 | `avg_score_5min` | 0–1 | Smoothed trend |
| 8 | `is_weekend` | 0/1 | Relax weekend policy |

## Scoring Algorithm

BlazePose landmarks → joint angles (degrees):

- **Neck tilt** = deviation from 180° of the ear–shoulder–hip angle
- **Shoulder tilt** = normalised Y-coordinate difference between left and right shoulders
- **Spine lean** = `atan2(Δx, Δy)` between shoulder midpoint and hip midpoint

Each angle is compared against the calibrated baseline (or default if uncalibrated).
The deviation is normalised to [0, 1] against a max-deviation constant and weighted:

```
penalty = 0.40 × neck_pen + 0.25 × shoulder_pen + 0.35 × spine_pen
score   = 1.0 - penalty   (clamped to [0, 1])
```

## LLM Prompt Architecture

Each nudge request provides three context signals:
1. **Severity tier** (gentle/firm/break) — dictates length and directness
2. **Active application** — detected via `window_tracker.py`
3. **Window title** — parsed for keywords (debug, test, git, etc.)

The system prompt enforces: ≤3 sentences, no emojis, no markdown, one concrete action.
Responses that duplicate the last 5 messages are replaced with a rotating fallback.

## Database Schema

```
sessions       { session_id, start_time, end_time, avg_posture_score,
                 min_posture_score, total_frames, bad_frames,
                 nudges_sent, nudges_dismissed }

posture_events { session_id, timestamp, score, alert_level,
                 neck_tilt, shoulder_tilt, spine_lean }   ← 1 row / 5 s

nudges         { session_id, timestamp, severity, message, model,
                 active_app, score_at_nudge, dismissed, score_after }

settings       { _id: "global", ollama_model, camera_index,
                 alert_cooldown_secs, posture_threshold,
                 deep_work_silent, theme, calibration_done }
```

## WebSocket Protocol

### `/ws/posture` (backend → frontend, ~30fps)

```json
{
  "type": "frame",
  "posture_score": 0.78,
  "alert_level": "good",
  "angles": { "neck_tilt": 6.2, "shoulder_tilt": 3.1, "spine_lean": 4.8 },
  "frame_b64": "<base64 JPEG>",
  "timestamp": 1718000000.123,
  "active_app": "Code"
}
```

### `/ws/nudges` (backend → frontend, on-demand)

```json
{
  "type": "nudge",
  "severity": "gentle_nudge",
  "message": "Quick posture check — chin up.",
  "timestamp": 1718000123.456,
  "app": "Code",
  "score": 0.52
}
```

### `/api/feedback` (frontend → backend, POST)

```json
{
  "action": "gentle_nudge",
  "dismissed": true,
  "score_before": 0.52,
  "score_after":  0.61,
  "was_deep_work": true
}
```

## RL Training Loop

```
every frame:
  obs  = build_observation(frame, session_state, window_info)
  action = ppo.decide(obs)           # inference only

  if action != "do_nothing":
    nudge = await llm.generate_nudge(action, context)
    broadcast to /ws/nudges

  # Later, when user dismisses or improves:
  reward = compute_reward(action, score_before, score_after, dismissed)
  ppo.feedback(reward)

  # When buffer reaches min_buffer_size:
  ppo._train()    # PPO clip update, 4 epochs, GAE-λ advantages
  ppo._save()     # persist weights to disk
```

## Performance Notes

- BlazePose Full (complexity=2) runs at ~12–15fps on a modern CPU — sufficient
  for 30fps frame capture when combined with the `smooth_landmarks=True` option
- The RL network is a 2-layer MLP (128 hidden units) — inference is < 1ms on CPU
- Base64 JPEG encoding at quality=70 keeps frames under 30KB for the WebSocket stream
- MongoDB posture events are written every 5 seconds (not every frame) to avoid I/O pressure