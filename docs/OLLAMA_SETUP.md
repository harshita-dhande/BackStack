# Ollama Setup Guide

Posture Guardian uses a locally-running LLM via [Ollama](https://ollama.ai)
to generate context-aware posture nudges. This is **optional** — the app
works without it using built-in fallback messages.

## 1. Install Ollama

| Platform | Command |
|---|---|
| macOS | `brew install ollama` or download from https://ollama.ai |
| Linux | `curl -fsSL https://ollama.ai/install.sh \| sh` |
| Windows | Download installer from https://ollama.ai |

## 2. Pull a model

```bash
# Recommended (best quality, ~4.7GB)
ollama pull llama3

# Lightweight alternative (~2.4GB, fast on CPU)
ollama pull phi3

# Fast + good (3.8GB)
ollama pull mistral
```

## 3. Start the server

```bash
ollama serve
# Server starts on http://localhost:11434
```

## 4. Configure Posture Guardian

Open the Settings page in the UI and set:
- **Model Name** → `llama3` (or whichever model you pulled)

Or set in `.env`:
```
OLLAMA_MODEL=llama3
```

## Model Comparison

| Model | Size | Speed (CPU) | Nudge Quality |
|---|---|---|---|
| llama3 | 4.7GB | Moderate | Excellent |
| phi3 | 2.4GB | Fast | Very Good |
| mistral | 3.8GB | Fast | Good |
| llama3:70b | 40GB | Slow | Best (GPU recommended) |

## Fallback Behaviour

When Ollama is offline or unavailable, the system automatically falls back
to a rotating set of pre-written nudge messages. The app never blocks on LLM
availability. The Settings page shows a warning when Ollama isn't detected.