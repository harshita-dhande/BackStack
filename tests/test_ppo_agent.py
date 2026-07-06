"""
tests/test_ppo_agent.py — unit tests for the RL brain (no camera needed)
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pytest
from rl_brain.ppo_agent import PPOAgent, PostureObservation, ActorCritic, ACTION_NAMES
import torch


@pytest.fixture
def agent(tmp_path):
    return PPOAgent(weights_path=str(tmp_path / "test_weights.pt"), min_buffer_size=8)


def make_obs(**kwargs):
    defaults = dict(
        posture_score=0.8,
        consecutive_bad_frames=0,
        hour_of_day=14.0,
        is_deep_work=False,
        session_minutes=30.0,
        avg_score_5min=0.75,
        is_weekend=False,
    )
    defaults.update(kwargs)
    return PostureObservation(**defaults)


class TestActorCritic:
    def test_forward_shape(self):
        net = ActorCritic()
        x   = torch.randn(4, 9)
        logits, value = net(x)
        assert logits.shape == (4, 4)
        assert value.shape  == (4, 1)

    def test_act_returns_valid_action(self):
        net   = ActorCritic()
        state = torch.randn(1, 9)
        action, log_prob, value = net.act(state)
        assert action in range(4)
        assert log_prob.squeeze().shape == ()


class TestPPOAgent:
    def test_decide_returns_valid_action(self, agent):
        obs    = make_obs()
        action = agent.decide(obs)
        assert action in ACTION_NAMES

    def test_feedback_stores_transition(self, agent):
        obs = make_obs(posture_score=0.3)
        agent.decide(obs)
        agent.feedback(reward=-0.5)
        assert len(agent.buffer) == 1

    def test_training_triggers_at_buffer_limit(self, agent):
        for _ in range(10):
            obs = make_obs(posture_score=np.random.uniform(0.2, 1.0))
            agent.decide(obs)
            agent.feedback(reward=np.random.uniform(-1, 1))
        # After 10 transitions with min_buffer_size=8, buffer should have been cleared
        assert len(agent.buffer) < 10

    def test_reward_computation_good_posture(self, agent):
        reward = agent.compute_reward(
            action_name="do_nothing",
            score_before=0.9,
            score_after=0.9,
            was_dismissed=False,
            was_in_deep_work=False,
        )
        assert reward > 0

    def test_reward_penalises_dismissed_alerts(self, agent):
        reward = agent.compute_reward(
            action_name="gentle_nudge",
            score_before=0.4,
            score_after=0.4,
            was_dismissed=True,
            was_in_deep_work=False,
        )
        assert reward < 0

    def test_weights_persist(self, agent, tmp_path):
        obs = make_obs()
        agent.decide(obs)
        agent._save_weights()
        assert (tmp_path / "test_weights.pt").exists()


class TestObsToState:
    def test_state_vector_shape(self, agent):
        obs   = make_obs()
        state = agent._obs_to_state(obs)
        assert state.shape == (9,)
        assert np.all(state >= 0.0)

    def test_deep_work_flag(self, agent):
        obs_dw  = make_obs(is_deep_work=True)
        obs_ndw = make_obs(is_deep_work=False)
        s_dw  = agent._obs_to_state(obs_dw)
        s_ndw = agent._obs_to_state(obs_ndw)
        assert s_dw[4] == 1.0
        assert s_ndw[4] == 0.0