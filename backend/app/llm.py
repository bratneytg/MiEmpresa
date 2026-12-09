"""Proveedores de modelos: Anthropic, cualquier API compatible con OpenAI, y simulación (gratis)."""
from __future__ import annotations

import asyncio
import json
import random
import re
from dataclasses import dataclass
from typing import Any, Callable

import httpx

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"
RETRY_STATUS = {408, 409, 429, 500, 502, 503, 504, 529}


class LLMError(Exception):
    pass


# Proveedores admitidos. Los que no son Anthropic hablan el formato de OpenAI (chat/completions).
PROVIDERS: dict[str, dict] = {
    "anthropic": {"label": "Anthropic (Claude)", "protocol": "anthropic", "base_url": "https://api.anthropic.com"},
    "openai": {"label": "OpenAI (GPT)", "protocol": "openai", "base_url": "https://api.openai.com/v1"},
    "google": {"label": "Google (Gemini)", "protocol": "openai",
               "base_url": "https://generativelanguage.googleapis.com/v1beta/openai"},
    "deepseek": {"label": "DeepSeek", "protocol": "openai", "base_url": "https://api.deepseek.com"},
    "openai_compatible": {"label": "Otro compatible con OpenAI", "protocol": "openai", "base_url": ""},
    "simulacion": {"label": "Simulación", "protocol": "simulacion", "base_url": ""},
}
KEY_PROVIDERS = [p for p in PROVIDERS if p != "simulacion"] + ["github"]


@dataclass
class LLMResult:
    text: str
    tokens_in: int
    tokens_out: int
    truncated: bool = False  # el modelo se quedó sin tokens de respuesta


@dataclass
class ModelSpec:
    provider: str
    model_name: str
    base_url: str
    max_tokens: int
    price_in: float
    price_out: float
    label: str
    reasoning_effort: str = ""

    def cost(self, tin: int, tout: int) -> float:
        return (tin * self.price_in + tout * self.price_out) / 1_000_000


_client: httpx.AsyncClient | None = None


def client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(timeout=httpx.Timeout(180.0, connect=15.0))
    return _client


async def _post_with_retries(url: str, headers: dict, body: dict) -> httpx.Response:
    delay = 2.0
    for attempt in range(5):
        try:
            resp = await client().post(url, headers=headers, json=body)
        except httpx.TransportError as exc:
            if attempt == 4:
                raise LLMError(f"Error de red con el proveedor: {exc}") from exc
        else:
            if resp.status_code not in RETRY_STATUS:
                return resp
            if attempt == 4:
                return resp
            retry_after = resp.headers.get("retry-after")
            if retry_after and retry_after.replace(".", "", 1).isdigit():
                delay = max(delay, float(retry_after))
        await asyncio.sleep(delay + random.random())
        delay = min(delay * 2, 30)
    raise LLMError("Sin respuesta del proveedor")


async def _anthropic(spec: ModelSpec, key: str, system: str, user: str, temperature: float | None,
                     max_tokens: int) -> LLMResult:
    headers = {"x-api-key": key, "anthropic-version": ANTHROPIC_VERSION, "content-type": "application/json"}
    body: dict[str, Any] = {
        "model": spec.model_name,
        "max_tokens": max_tokens,
        # El prompt de sistema se reutiliza entre llamadas: se marca para caché y abarata la entrada.
        "system": [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
        "messages": [{"role": "user", "content": user}],
    }
    if temperature is not None:
        body["temperature"] = temperature
    url = (spec.base_url.rstrip("/") + "/v1/messages") if spec.base_url and "api.anthropic.com" not in spec.base_url else ANTHROPIC_URL
    resp = await _post_with_retries(url, headers, body)
    if resp.status_code == 400 and "temperature" in resp.text and "temperature" in body:
        body.pop("temperature")
        resp = await _post_with_retries(url, headers, body)
    if resp.status_code >= 400:
        raise LLMError(f"Anthropic {resp.status_code}: {_short(resp.text)}")
    data = resp.json()
    text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
    usage = data.get("usage", {})
    tin = (usage.get("input_tokens", 0) + usage.get("cache_creation_input_tokens", 0)
           + usage.get("cache_read_input_tokens", 0))
    return LLMResult(text, tin, usage.get("output_tokens", 0), data.get("stop_reason") == "max_tokens")


async def _openai_compatible(spec: ModelSpec, key: str | None, system: str, user: str,
                             temperature: float | None, max_tokens: int) -> LLMResult:
    base = spec.base_url or PROVIDERS.get(spec.provider, {}).get("base_url", "")
    if not base:
        raise LLMError("El modelo compatible con OpenAI necesita una URL base (p. ej. https://api.openai.com/v1)")
    headers = {"content-type": "application/json"}
    if key:
        headers["authorization"] = f"Bearer {key}"
    body: dict[str, Any] = {
        "model": spec.model_name,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }
    # OpenAI (modelos de razonamiento) usa max_completion_tokens; el resto, max_tokens.
    body["max_completion_tokens" if spec.provider == "openai" else "max_tokens"] = max_tokens
    if temperature is not None:
        body["temperature"] = temperature
    if spec.reasoning_effort:
        body["reasoning_effort"] = spec.reasoning_effort
    url = base.rstrip("/") + "/chat/completions"
    resp = await _post_with_retries(url, headers, body)
    # Algunos modelos no aceptan ciertos parámetros: se quitan y se reintenta (hasta 3 veces).
    for _ in range(3):
        if resp.status_code != 400:
            break
        txt = resp.text.lower()
        removed = False
        for param in ("temperature", "reasoning_effort", "max_completion_tokens", "max_tokens"):
            if param in body and param in txt:
                value = body.pop(param)
                if param == "max_tokens":
                    body["max_completion_tokens"] = value
                elif param == "max_completion_tokens" and "max_tokens" not in txt:
                    body["max_tokens"] = value
                removed = True
                break
        if not removed:
            break
        resp = await _post_with_retries(url, headers, body)
    if resp.status_code >= 400:
        raise LLMError(f"{PROVIDERS.get(spec.provider, {}).get('label', spec.provider)} {resp.status_code}: {_short(resp.text)}")
    data = resp.json()
    choice = data["choices"][0]
    text = choice["message"].get("content") or ""
    usage = data.get("usage", {})
    return LLMResult(text, usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0),
                     choice.get("finish_reason") == "length")


async def complete(spec: ModelSpec, key: str | None, system: str, user: str, *, temperature: float | None,
                   simulate: Callable[[], dict], max_tokens: int | None = None) -> LLMResult:
    max_tokens = max_tokens or spec.max_tokens or 1500
    if spec.provider == "simulacion":
        await asyncio.sleep(random.uniform(0.4, 1.4))
        sim = simulate()
        text = sim["__raw__"] if isinstance(sim, dict) and "__raw__" in sim else json.dumps(sim, ensure_ascii=False)
        return LLMResult(text, len(system + user) // 4, len(text) // 4)
    if spec.provider == "anthropic":
        if not key:
            raise LLMError(f"No hay API key de Anthropic para «{spec.label}». Añádela en RRHH → Claves API.")
        return await _anthropic(spec, key, system, user, temperature, max_tokens)
    if PROVIDERS.get(spec.provider, {}).get("protocol") == "openai":
        if not key and spec.provider != "openai_compatible":
            raise LLMError(f"No hay API key de {PROVIDERS[spec.provider]['label']} para «{spec.label}». Añádela en RRHH → Claves API.")
        return await _openai_compatible(spec, key, system, user, temperature, max_tokens)
    raise LLMError(f"Proveedor desconocido: {spec.provider}")


def extract_json(text: str) -> dict:
    """Extrae el primer objeto JSON de la respuesta, tolerando ```json ... ``` y texto alrededor."""
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    if fence:
        text = fence.group(1)
    start = text.find("{")
    if start == -1:
        raise ValueError("La respuesta no contiene JSON")
    depth, in_str, esc = 0, False, False
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return json.loads(text[start:i + 1])
    repaired = repair_truncated_json(text[start:])
    if repaired is not None:
        return repaired
    raise ValueError("JSON incompleto en la respuesta")


def repair_truncated_json(text: str) -> dict | None:
    """Rescata un JSON cortado a medias (el modelo se quedó sin tokens): se queda con todo lo completo
    hasta el último elemento terminado y cierra comillas, listas y llaves."""
    stack: list[str] = []
    in_str = esc = False
    cuts: list[tuple[int, str]] = []  # (posición, cierres necesarios) en puntos seguros para cortar
    for i, ch in enumerate(text):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch in "{[":
            stack.append("}" if ch == "{" else "]")
        elif ch in "}]":
            if stack:
                stack.pop()
            cuts.append((i + 1, "".join(reversed(stack))))
        elif ch == ",":
            cuts.append((i, "".join(reversed(stack))))
    # Si se cortó dentro de un texto, cerrarlo también es una opción (conserva casi todo el contenido)
    if in_str:
        tail = text + '"' + "".join(reversed(stack))
        try:
            data = json.loads(tail)
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            pass
    for pos, closers in reversed(cuts):
        try:
            data = json.loads(text[:pos] + closers)
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict):
            return data
    return None


def _short(s: str, n: int = 300) -> str:
    return s if len(s) <= n else s[:n] + "…"
