"""
rl_brain/ppo_agent.py
────────────────────────────────────────────────────────────────
Proximal Policy Optimisation agent that governs WHEN and HOW
to deliver posture nudges.

State vector (9 dims):
  [0] posture_score          (0–1)
  [1] seconds_since_alert    (normalised 0–1, max=1800s)
  [2] consecutive_bad_frames (normalised, max=300)
  [3] hour_of_day            (0–1)
  [4] is_deep_work           (0/1)  — user in IDE/terminal
  [5] session_length_norm    (0–1)
  [6] alert_dismissed_ratio  (0–1)  — annoyance proxy
  [7] avg_score_last_5min    (0–1)
  [8] weekend_flag           (0/1)

Action space (discrete, 4):
  0 → do_nothing
  1 → gentle_nudge    (short overlay toast)
  2 → firm_nudge      (bigger interrupt)
  3 → break_reminder  (5-min break suggestion)

Reward:
  +1.0  for good posture maintained without recent alert
  -0.5  for unnecessary alert (user dismissed quickly)
  +0.3  for alert that led to posture improvement
  -0.2  for interrupting deep-work context
"""

import torch
import torch.nn as nn
import torch.optim as optim
from torch.distributions import Categorical
import numpy as np
import logging
import os
import time
from dataclasses import dataclass, field
from typing import Optional, List, Tuple
from pathlib import Path

logger = logging.getLogger(__name__)

STATE_DIM  = 9
ACTION_DIM = 4
HIDDEN_DIM = 128


# ── Neural network ────────────────────────────────────────────────────────────

class ActorCritic(nn.Module):
    """Shared-trunk Actor-Critic for PPO."""

    def __init__(self, state_dim: int = STATE_DIM, action_dim: int = ACTION_DIM,
                 hidden: int = HIDDEN_DIM):
        super().__init__()
        self.trunk = nn.Sequential(
            nn.Linear(state_dim, hidden),
            nn.LayerNorm(hidden),
            nn.ReLU(),
            nn.Linear(hidden, hidden),
            nn.LayerNorm(hidden),
            nn.ReLU(),
        )
        self.actor  = nn.Linear(hidden, action_dim)
        self.critic = nn.Linear(hidden, 1)

        self._init_weights()

    def _init_weights(self):
        for m in self.modules():
            if isinstance(m, nn.Linear):
                nn.init.orthogonal_(m.weight, gain=np.sqrt(2))
                nn.init.constant_(m.bias, 0)
        nn.init.orthogonal_(self.actor.weight, gain=0.01)

    def forward(self, x: torch.Tensor):
        h = self.trunk(x)
        return self.actor(h), self.critic(h)

    def act(self, state: torch.Tensor) -> Tuple[int, torch.Tensor, torch.Tensor]:
        logits, value = self(state)
        dist   = Categorical(logits=logits)
        action = dist.sample()
        return action.item(), dist.log_prob(action), value


# ── Rollout buffer ────────────────────────────────────────────────────────────

@dataclass
class Transition:
    state:      np.ndarray
    action:     int
    reward:     float
    log_prob:   float
    value:      float
    done:       bool


class RolloutBuffer:
    def __init__(self):
        self._buf: List[Transition] = []

    def add(self, t: Transition):
        self._buf.append(t)

    def __len__(self):
        return len(self._buf)

    def clear(self):
        self._buf = []

    def compute_returns(self, gamma=0.99, lam=0.95) -> Tuple[
            torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor]:
        """GAE-lambda returns. Returns (states, actions, log_probs, returns, advantages)."""
        states, actions, log_probs, values, rewards, dones = [], [], [], [], [], []
        for t in self._buf:
            states.append(t.state)
            actions.append(t.action)
            log_probs.append(t.log_prob)
            values.append(t.value)
            rewards.append(t.reward)
            dones.append(float(t.done))

        values = np.array(values + [0.0])
        advantages = np.zeros(len(rewards))
        gae = 0.0
        for i in reversed(range(len(rewards))):
            delta = rewards[i] + gamma * values[i+1] * (1 - dones[i]) - values[i]
            gae   = delta + gamma * lam * (1 - dones[i]) * gae
            advantages[i] = gae

        returns = advantages + np.array(values[:-1])

        return (
            torch.FloatTensor(np.array(states)),
            torch.LongTensor(actions),
            torch.FloatTensor(log_probs),
            torch.FloatTensor(returns),
            torch.FloatTensor(advantages),
        )


# ── PPO Agent ─────────────────────────────────────────────────────────────────

ACTION_NAMES = ["do_nothing", "gentle_nudge", "firm_nudge", "break_reminder"]

class PPOAgent:
    """
    Governs notification timing and intensity.
    Persists weights to disk so the model improves across sessions.
    """

    def __init__(
        self,
        weights_path: str = "rl_brain/weights/ppo_posture.pt",
        lr: float = 3e-4,
        clip_eps: float = 0.2,
        entropy_coef: float = 0.01,
        value_coef: float = 0.5,
        update_epochs: int = 4,
        min_buffer_size: int = 64,
    ):
        self.device = torch.device("cpu")   # CPU is fine; state is tiny
        self.net    = ActorCritic().to(self.device)
        self.optim  = optim.Adam(self.net.parameters(), lr=lr)
        self.buffer = RolloutBuffer()

        self.clip_eps       = clip_eps
        self.entropy_coef   = entropy_coef
        self.value_coef     = value_coef
        self.update_epochs  = update_epochs
        self.min_buffer_size = min_buffer_size

        self.weights_path = Path(weights_path)
        self.weights_path.parent.mkdir(parents=True, exist_ok=True)
        self._load_weights()

        # Cooldown tracking
        self._last_alert_ts: float = 0.0
        self._prev_alert_ts: float = 0.0
        self._alert_count:   int   = 0
        self._dismiss_count: int   = 0

        logger.info("PPO Agent ready | device=%s | weights=%s", self.device, weights_path)

    def record_alert(self, ts: Optional[float] = None):
        """Record that an alert was delivered, shifting the last alert timestamp."""
        if ts is None:
            ts = time.time()
        self._prev_alert_ts = self._last_alert_ts
        self._last_alert_ts = ts
        self._alert_count += 1

    # ── Inference ─────────────────────────────────────────────────────────────

    def decide(self, obs: "PostureObservation") -> str:
        """
        Given a PostureObservation, return an action name string.
        Records transition for later training.
        """
        state_vec = self._obs_to_state(obs)
        state_t   = torch.FloatTensor(state_vec).unsqueeze(0).to(self.device)

        self.net.eval()
        with torch.no_grad():
            action, log_prob, value = self.net.act(state_t)

        self._pending = (state_vec, action, log_prob.item(), value.item())
        return ACTION_NAMES[action]

    def feedback(self, reward: float, done: bool = False):
        """
        Call after observing the outcome of the last action.
        Positive reward = good outcome, negative = annoyance signal.
        """
        if not hasattr(self, "_pending"):
            return
        state, action, log_prob, value = self._pending
        self.buffer.add(Transition(state, action, reward, log_prob, value, done))
        del self._pending

        if reward < 0:
            self._dismiss_count += 1

        if len(self.buffer) >= self.min_buffer_size:
            self._train()

    # ── Training ──────────────────────────────────────────────────────────────

    def _train(self):
        self.net.train()
        states, actions, old_log_probs, returns, advantages = self.buffer.compute_returns()
        advantages = (advantages - advantages.mean()) / (advantages.std() + 1e-8)

        for _ in range(self.update_epochs):
            logits, values = self.net(states)
            dist     = Categorical(logits=logits)
            log_probs = dist.log_prob(actions)
            entropy   = dist.entropy().mean()

            ratio       = (log_probs - old_log_probs).exp()
            surr1       = ratio * advantages
            surr2       = torch.clamp(ratio, 1 - self.clip_eps, 1 + self.clip_eps) * advantages
            actor_loss  = -torch.min(surr1, surr2).mean()
            critic_loss = (returns - values.squeeze()).pow(2).mean()
            loss        = actor_loss + self.value_coef * critic_loss - self.entropy_coef * entropy

            self.optim.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(self.net.parameters(), 0.5)
            self.optim.step()

        self.buffer.clear()
        self._save_weights()
        logger.debug("PPO update complete | loss=%.4f", loss.item())

    # ── Reward helpers ────────────────────────────────────────────────────────

    def compute_reward(
        self,
        action_name: str,
        score_before: float,
        score_after: float,
        was_dismissed: bool,
        was_in_deep_work: bool,
    ) -> float:
        reward = 0.0

        if action_name == "do_nothing":
            if score_before >= 0.65:
                reward += 1.0       # correctly stayed quiet during good posture
            else:
                reward -= 0.3       # missed a needed intervention

        else:  # an alert was delivered
            now = time.time()
            # Fallback if record_alert wasn't called beforehand (e.g. in tests)
            if now - self._last_alert_ts > 5.0:
                self.record_alert(now)

            # Spacing between the current alert and the previous alert
            time_since_prev = float('inf')
            if self._prev_alert_ts > 0:
                time_since_prev = self._last_alert_ts - self._prev_alert_ts

            improvement = score_after - score_before
            reward += improvement * 3.0          # reward proportional to posture gain

            if was_dismissed:
                reward -= 0.5                    # annoyance penalty
            if was_in_deep_work:
                reward -= 0.2                    # deep-work interrupt penalty
            if improvement > 0.10:
                reward += 0.3                    # bonus for measurable improvement

            # Heavily penalize the model if it fired a nudge too soon after a previous one (< 300s)
            if time_since_prev < 300.0:
                reward -= 2.0

        return float(np.clip(reward, -2.0, 2.0))

    # ── State construction ────────────────────────────────────────────────────

    def _obs_to_state(self, obs: "PostureObservation") -> np.ndarray:
        now = time.time()
        secs_since = now - self._last_alert_ts
        dismiss_ratio = (
            self._dismiss_count / max(self._alert_count, 1)
        )

        return np.array([
            obs.posture_score,
            min(secs_since / 1800.0, 1.0),
            min(obs.consecutive_bad_frames / 300.0, 1.0),
            obs.hour_of_day / 24.0,
            float(obs.is_deep_work),
            min(obs.session_minutes / 480.0, 1.0),
            dismiss_ratio,
            obs.avg_score_5min,
            float(obs.is_weekend),
        ], dtype=np.float32)

    # ── Persistence ───────────────────────────────────────────────────────────

    def _save_weights(self):
        torch.save({
            "model":     self.net.state_dict(),
            "optimizer": self.optim.state_dict(),
            "alerts":    self._alert_count,
            "dismisses": self._dismiss_count,
        }, self.weights_path)

    def _load_weights(self):
        if self.weights_path.exists():
            ckpt = torch.load(self.weights_path, map_location=self.device)
            self.net.load_state_dict(ckpt["model"])
            self.optim.load_state_dict(ckpt["optimizer"])
            self._alert_count  = ckpt.get("alerts",    0)
            self._dismiss_count = ckpt.get("dismisses", 0)
            logger.info("Loaded PPO weights from %s", self.weights_path)
        else:
            logger.info("No saved weights found — starting fresh")


# ── Observation schema ────────────────────────────────────────────────────────

@dataclass
class PostureObservation:
    posture_score:          float
    consecutive_bad_frames: int
    hour_of_day:            float
    is_deep_work:           bool
    session_minutes:        float
    avg_score_5min:         float
    is_weekend:             bool = False