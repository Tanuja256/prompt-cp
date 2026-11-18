"""
llm_client.py - the ONLY file that talks to the LLM provider (Groq).

To switch provider, rewrite call_llm() here; nothing else needs to change,
as long as it returns the same dict:
    {"text", "input_tokens", "output_tokens", "latency"}
"""
import os
import random
import time

import groq
from dotenv import load_dotenv

import config

# Load variables from prompt-benchmark/.env into os.environ (if the file exists).
# We give the full path so it works no matter which folder you run Python from.
# override=True: the .env value WINS over an old value already in the environment
# (e.g. a stale key saved earlier with `setx`). In Colab there is no .env, so
# nothing is overridden there.
load_dotenv(os.path.join(config.BASE_DIR, ".env"), override=True)

_client = None   # created once, on first use


def get_api_key():
    """
    Find the API key. Order:
      1. Environment variable / .env file (local runs)
      2. Colab Secrets (Google Colab)
    The key itself is never printed.
    """
    key = os.environ.get(config.API_KEY_ENV_VAR)
    if key:
        return key

    # Colab: add the key under the "key" icon (Secrets) in the left sidebar.
    # Outside Colab this import fails, and we simply move on (no crash).
    try:
        from google.colab import userdata
        key = userdata.get(config.API_KEY_ENV_VAR)
        if key:
            return key
    except Exception:
        pass   # not in Colab, or the secret is missing / access not granted

    raise RuntimeError(
        f"API key not found. Add {config.API_KEY_ENV_VAR}=your_key to your .env file, "
        "or add it to Colab Secrets."
    )


def get_client():
    global _client
    if _client is None:
        _client = groq.Groq(api_key=get_api_key())
    return _client


# Errors worth retrying (temporary). Others, like a wrong key or a bad
# model name, will never succeed, so we stop immediately.
RETRYABLE = (
    groq.RateLimitError,
    groq.APIConnectionError,
    groq.APITimeoutError,
    groq.InternalServerError,
)


def has_api_key():
    """True if an API key can be found (never raises, never prints the key)."""
    try:
        return bool(get_api_key())
    except RuntimeError:
        return False


def friendly_error(exc):
    """Turn an exception from call_llm() into a short message for people."""
    if isinstance(exc, RuntimeError) and "API key not found" in str(exc):
        return str(exc)
    if isinstance(exc, groq.AuthenticationError):
        return f"The API key was rejected. Check {config.API_KEY_ENV_VAR} in your .env file."
    if isinstance(exc, groq.RateLimitError):
        return "Groq rate limit reached. Wait a minute and try again."
    if isinstance(exc, groq.NotFoundError):
        return "Model not found. It may have been retired: update MODELS in config.py."
    if isinstance(exc, groq.PermissionDeniedError):
        return "This API key is not allowed to use that model."
    if isinstance(exc, (groq.APIConnectionError, groq.APITimeoutError)):
        return "Could not reach Groq. Check your internet connection."
    if isinstance(exc, groq.BadRequestError):
        return f"Groq rejected the request: {exc}"
    return f"{type(exc).__name__}: {exc}"


_USE_CONFIG = object()   # marker: "use the value from config.py"


def call_llm(model, prompt, temperature=config.TEMPERATURE, max_tokens=config.MAX_TOKENS,
             reasoning_effort=_USE_CONFIG):
    """
    Send one prompt to the model and return a dict with the response text,
    hidden reasoning text, token counts, finish reason and latency in seconds.
    Retries temporary errors with exponential backoff.
    reasoning_effort: "low" / "medium" / "high", None to omit, or leave out to use config.
    """
    if reasoning_effort is _USE_CONFIG:
        reasoning_effort = config.REASONING_EFFORT
    client = get_client()
    attempts = max(1, config.MAX_RETRIES)
    for attempt in range(attempts):
        try:
            extra = {}
            if reasoning_effort:   # only for reasoning models (e.g. gpt-oss)
                extra["reasoning_effort"] = reasoning_effort
            start = time.time()
            resp = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                temperature=temperature,
                max_tokens=max_tokens,
                **extra,
            )
            latency = time.time() - start
            time.sleep(config.SLEEP_BETWEEN_CALLS)   # be polite to the API
            usage = resp.usage
            # output_tokens INCLUDES hidden reasoning; we also record reasoning alone.
            details = getattr(usage, "completion_tokens_details", None) if usage else None
            choice = resp.choices[0]
            return {
                "text": choice.message.content or "",
                # The model's private thinking (gpt-oss returns it; other models may not).
                "reasoning_text": getattr(choice.message, "reasoning", None) or "",
                # "stop" = finished normally, "length" = cut off by max_tokens.
                "finish_reason": choice.finish_reason,
                "input_tokens": usage.prompt_tokens if usage else None,
                "output_tokens": usage.completion_tokens if usage else None,
                "reasoning_tokens": getattr(details, "reasoning_tokens", None) if details else None,
                "latency": round(latency, 3),
            }
        except RETRYABLE as e:
            if attempt == attempts - 1:
                raise
            # Exponential backoff: 2, 4, 8, 16... seconds, plus a little randomness
            wait = config.BACKOFF_BASE ** (attempt + 1) + random.uniform(0, 1)
            print(f"\n[retry {attempt + 1}/{attempts}] {type(e).__name__}; waiting {wait:.1f}s")
            time.sleep(wait)


if __name__ == "__main__":
    # Quick check: python llm_client.py
    for m in config.MODELS:
        print(m, "->", call_llm(m, "What is 2+2? Reply with: Final answer: <number>"))
