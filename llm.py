import json
import requests
from config import OLLAMA_URL,MODEL,THINK,OLLAMA_OPTIONS
from errors import ModelUnavailable

TIMEOUT=120

def call_model(payload_messages):
    try:
        response=requests.post(
            OLLAMA_URL,
            json={
                "model":MODEL,
                "messages":payload_messages,
                "stream":False,
                "think":THINK,
                "options":OLLAMA_OPTIONS,
            },
            timeout=TIMEOUT,
        )
        response.raise_for_status()
        return response.json()
    except requests.RequestException as e:
        raise ModelUnavailable(
            f"Could not reach the model ({e.__class__.__name__}). Nothing was saved; try again."
        )from e
    except ValueError as e:
        raise ModelUnavailable("Model returned an invalid response. Nothing was saved.") from e

def stream_model(payload_messages):
    """Yield ("token", text) per chunk, then ("final", {prompt_tokens, reply_tokens}).

    The request lives in a `with` block, so closing this generator (e.g. the
    client disconnects) closes the Ollama connection and stops generation.
    """
    done=False
    try:
        with requests.post(
            OLLAMA_URL,
            json={
                "model":MODEL,
                "messages":payload_messages,
                "stream":True,
                "think":THINK,
                "options":OLLAMA_OPTIONS,
            },
            timeout=TIMEOUT,
            stream=True,
        ) as response:
            response.raise_for_status()
            for line in response.iter_lines():
                if not line:
                    continue
                data=json.loads(line)
                if "error" in data:
                    raise ModelUnavailable(f"Model error: {data['error']}. Nothing was saved.")
                text=data.get("message",{}).get("content","")
                if text:
                    yield "token",text
                if data.get("done"):
                    done=True
                    yield "final",{
                        "prompt_tokens":data.get("prompt_eval_count"),
                        "reply_tokens":data.get("eval_count"),
                    }
                    break
    except requests.RequestException as e:
        raise ModelUnavailable(
            f"Could not reach the model ({e.__class__.__name__}). Nothing was saved; try again."
        )from e
    except ValueError as e:
        raise ModelUnavailable("Model returned an invalid response. Nothing was saved.") from e

    if not done:
        raise ModelUnavailable("Model stream ended early. Nothing was saved; try again.")

def ping():
    base=OLLAMA_URL.rsplit("/api/",1)[0]
    try:
        requests.get(f"{base}/api/tags",timeout=3).raise_for_status()
        return True
    except requests.RequestException:
        return False
