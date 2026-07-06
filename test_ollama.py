# test_ollama.py
import httpx
import asyncio
import sys
import os

# Set PYTHONPATH to include project root
sys.path.insert(0, os.path.dirname(__file__))
from backend.config import cfg

async def main():
    url = f"{cfg.ollama_base}/api/generate"
    model = cfg.ollama_model
    payload = {
        "model": model,
        "prompt": "Say hello in one word",
        "stream": False,
    }
    
    print(f"Connecting to Ollama at {url} with model '{model}'...")
    try:
        async with httpx.AsyncClient(timeout=cfg.llm_timeout) as client:
            r = await client.post(url, json=payload)
            r.raise_for_status()
            data = r.json()
            response = data.get("response", "").strip()
            print("OLLAMA SUCCESS!")
            print(f"Response: {response}")
    except httpx.HTTPStatusError as exc:
        print(f"OLLAMA HTTP FAILURE! Status: {exc.response.status_code}")
        print(f"Response body: {exc.response.text}")
    except Exception as exc:
        print(f"OLLAMA CONNECTION / TIMEOUT ERROR! Details: {exc}")

if __name__ == "__main__":
    asyncio.run(main())
