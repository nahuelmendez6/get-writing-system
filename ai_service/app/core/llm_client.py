"""Unified LLM client supporting Google Gemini, OpenAI/Ollama, and offline mock modes.

Provides multimodal vision OCR and structured JSON / text generation with
Zero Data Retention (ZDR) compliance.
"""

import base64
import json
from typing import Any

import httpx

from app.core.anthropic_client import call_anthropic_messages
from app.core.config import settings
from app.core.logging import logger


def _strip_markdown_json(text: str) -> str:
    """Strips markdown code fences (e.g. ```json ... ```) from LLM output."""
    cleaned = text.strip()
    if cleaned.startswith("```json"):
        cleaned = cleaned[7:]
    elif cleaned.startswith("```"):
        cleaned = cleaned[3:]
    if cleaned.endswith("```"):
        cleaned = cleaned[:-3]
    return cleaned.strip()


class LLMClient:
    """Async unified client for LLM inference (Gemini, OpenAI, Mock)."""

    def __init__(self, provider: str | None = None) -> None:
        self.provider = provider or settings.LLM_PROVIDER
        self.timeout = float(settings.LLM_TIMEOUT_SECONDS)

    def _get_gemini_models_to_try(self) -> list[str]:
        preferred = settings.LLM_MODEL_NAME
        defaults = [
            preferred,
            "gemini-3.1-flash-lite",
            "gemini-3.5-flash-lite",
            "gemini-3-flash-preview",
            "gemini-3.5-flash",
        ]
        seen: set[str] = set()
        result: list[str] = []
        for m in defaults:
            if m and m not in seen:
                seen.add(m)
                result.append(m)
        return result

    async def transcribe_image(
        self,
        image_bytes: bytes,
        mime_type: str,
        system_prompt: str,
    ) -> str:
        """Transcribes handwritten text from image bytes with strict literal fidelity."""
        if self.provider == "mock":
            logger.info("LLMClient.transcribe_image running in mock mode.")
            return ""

        b64_str = base64.b64encode(image_bytes).decode("utf-8")

        if self.provider == "gemini":
            return await self._transcribe_gemini(b64_str, mime_type, system_prompt)
        elif self.provider == "openai":
            return await self._transcribe_openai(b64_str, mime_type, system_prompt)
        elif self.provider == "anthropic":
            return await self._transcribe_anthropic(b64_str, mime_type, system_prompt)
        else:
            raise ValueError(f"Unsupported LLM provider for vision OCR: {self.provider}")

    async def _transcribe_gemini(
        self,
        b64_str: str,
        mime_type: str,
        system_prompt: str,
    ) -> str:
        api_key = settings.GEMINI_API_KEY
        if not api_key:
            raise ValueError("GEMINI_API_KEY is not configured in settings/environment.")

        models_to_try = self._get_gemini_models_to_try()
        last_error: Exception | None = None

        payload: dict[str, Any] = {
            "contents": [
                {
                    "parts": [
                        {"text": system_prompt},
                        {"inlineData": {"mimeType": mime_type, "data": b64_str}},
                    ]
                }
            ],
            "generationConfig": {
                "temperature": 0.0,
            },
        }

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            for model in models_to_try:
                url = (
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
                    f"?key={api_key}"
                )
                try:
                    resp = await client.post(url, json=payload)
                    if resp.status_code == 200:
                        data = resp.json()
                        candidates = data.get("candidates", [])
                        if not candidates:
                            continue
                        text_parts: list[str] = []
                        for part in candidates[0].get("content", {}).get("parts", []):
                            if "text" in part:
                                text_parts.append(part["text"])
                        return "\n".join(text_parts).strip()

                    elif resp.status_code in {429, 503, 404}:
                        logger.warning(
                            "Gemini model %s returned status %d. Attempting fallback model...",
                            model,
                            resp.status_code,
                        )
                        last_error = ValueError(f"Gemini error ({resp.status_code}): {resp.text}")
                        continue
                    else:
                        resp.raise_for_status()
                except Exception as exc:
                    logger.warning("Error with Gemini model %s: %s", model, exc)
                    last_error = exc
                    continue

        if last_error:
            raise last_error
        raise ValueError("All Gemini candidate models failed for OCR transcription.")

    async def _transcribe_openai(
        self,
        b64_str: str,
        mime_type: str,
        system_prompt: str,
    ) -> str:
        api_key = settings.OPENAI_API_KEY or "no-key-required"
        base_url = (settings.OPENAI_API_BASE or "https://api.openai.com/v1").rstrip("/")
        model = settings.LLM_MODEL_NAME

        url = f"{base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

        payload: dict[str, Any] = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": "Transcribe the handwritten text from this image literally verbatim.",
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:{mime_type};base64,{b64_str}"
                            },
                        },
                    ],
                },
            ],
            "temperature": 0.0,
        }

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code != 200:
                logger.error(
                    "OpenAI-compatible OCR error (%d): %s",
                    resp.status_code,
                    resp.text,
                )
                resp.raise_for_status()

            data = resp.json()
            return str(data["choices"][0]["message"]["content"]).strip()

    async def _transcribe_anthropic(
        self,
        b64_str: str,
        mime_type: str,
        system_prompt: str,
    ) -> str:
        raw_text, _, _ = await call_anthropic_messages(
            model=settings.LLM_MODEL_NAME,
            system_prompt=system_prompt,
            user_content=[
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": mime_type,
                        "data": b64_str,
                    },
                },
                {
                    "type": "text",
                    "text": "Transcribe the handwritten text from this image literally verbatim.",
                },
            ],
            max_tokens=4096,
            timeout=self.timeout,
            temperature=0.0,
        )
        return raw_text.strip()

    async def generate_json(
        self,
        prompt: str,
        system_prompt: str | None = None,
        temperature: float | None = None,
    ) -> dict[str, Any]:
        """Generates structured JSON response parsing the result safely."""
        if self.provider == "mock":
            logger.info("LLMClient.generate_json running in mock mode.")
            return {}

        temp = temperature if temperature is not None else settings.LLM_TEMPERATURE

        if self.provider == "gemini":
            return await self._generate_json_gemini(prompt, system_prompt, temp)
        elif self.provider == "openai":
            return await self._generate_json_openai(prompt, system_prompt, temp)
        elif self.provider == "anthropic":
            return await self._generate_json_anthropic(prompt, system_prompt, temp)
        else:
            raise ValueError(f"Unsupported LLM provider for JSON generation: {self.provider}")

    async def _generate_json_gemini(
        self,
        prompt: str,
        system_prompt: str | None,
        temperature: float,
    ) -> dict[str, Any]:
        api_key = settings.GEMINI_API_KEY
        if not api_key:
            raise ValueError("GEMINI_API_KEY is not configured in settings/environment.")

        models_to_try = self._get_gemini_models_to_try()
        full_prompt = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt

        payload: dict[str, Any] = {
            "contents": [
                {
                    "parts": [{"text": full_prompt}]
                }
            ],
            "generationConfig": {
                "temperature": temperature,
                "responseMimeType": "application/json",
            },
        }

        last_error: Exception | None = None
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            for model in models_to_try:
                url = (
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
                    f"?key={api_key}"
                )
                try:
                    resp = await client.post(url, json=payload)
                    if resp.status_code == 200:
                        data = resp.json()
                        candidates = data.get("candidates", [])
                        if not candidates:
                            continue
                        raw_text = candidates[0].get("content", {}).get("parts", [{}])[0].get("text", "{}")
                        cleaned_text = _strip_markdown_json(raw_text)
                        result = json.loads(cleaned_text)
                        if isinstance(result, dict):
                            return result
                        return {"result": result}
                    elif resp.status_code in {429, 503, 404}:
                        logger.warning(
                            "Gemini model %s returned status %d. Trying fallback model...",
                            model,
                            resp.status_code,
                        )
                        last_error = ValueError(f"Gemini error ({resp.status_code}): {resp.text}")
                        continue
                    else:
                        resp.raise_for_status()
                except Exception as exc:
                    logger.warning("Error with Gemini model %s for JSON: %s", model, exc)
                    last_error = exc
                    continue

        if last_error:
            raise last_error
        raise ValueError("All Gemini candidate models failed for JSON generation.")

    async def _generate_json_openai(
        self,
        prompt: str,
        system_prompt: str | None,
        temperature: float,
    ) -> dict[str, Any]:
        api_key = settings.OPENAI_API_KEY or "no-key-required"
        base_url = (settings.OPENAI_API_BASE or "https://api.openai.com/v1").rstrip("/")
        model = settings.LLM_MODEL_NAME

        url = f"{base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

        messages: list[dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "response_format": {"type": "json_object"},
        }

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code != 200:
                logger.error(
                    "OpenAI-compatible generate_json error (%d): %s",
                    resp.status_code,
                    resp.text,
                )
                resp.raise_for_status()

            data = resp.json()
            raw_content = str(data["choices"][0]["message"]["content"])
            cleaned = _strip_markdown_json(raw_content)
            result = json.loads(cleaned)
            if isinstance(result, dict):
                return result
            return {"result": result}

    async def _generate_json_anthropic(
        self,
        prompt: str,
        system_prompt: str | None,
        temperature: float,
    ) -> dict[str, Any]:
        strict_system = (
            f"{system_prompt}\n\n"
            "Respond ONLY with a single valid JSON object. "
            "Do not wrap it in markdown or add commentary."
            if system_prompt
            else (
                "Respond ONLY with a single valid JSON object. "
                "Do not wrap it in markdown or add commentary."
            )
        )
        raw_content, _, _ = await call_anthropic_messages(
            model=settings.LLM_MODEL_NAME,
            system_prompt=strict_system,
            user_content=prompt,
            max_tokens=8192,
            timeout=self.timeout,
            temperature=temperature,
        )
        cleaned = _strip_markdown_json(raw_content)
        result = json.loads(cleaned)
        if isinstance(result, dict):
            return result
        return {"result": result}

    async def generate_text(
        self,
        prompt: str,
        system_prompt: str | None = None,
        temperature: float | None = None,
    ) -> str:
        """Generates plain text completion."""
        if self.provider == "mock":
            logger.info("LLMClient.generate_text running in mock mode.")
            return ""

        temp = temperature if temperature is not None else settings.LLM_TEMPERATURE

        if self.provider == "gemini":
            api_key = settings.GEMINI_API_KEY
            if not api_key:
                raise ValueError("GEMINI_API_KEY is not configured.")

            models_to_try = self._get_gemini_models_to_try()
            full_prompt = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt
            payload: dict[str, Any] = {
                "contents": [{"parts": [{"text": full_prompt}]}],
                "generationConfig": {"temperature": temp},
            }

            last_error: Exception | None = None
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                for model in models_to_try:
                    url = (
                        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
                        f"?key={api_key}"
                    )
                    try:
                        resp = await client.post(url, json=payload)
                        if resp.status_code == 200:
                            data = resp.json()
                            return str(
                                data["candidates"][0]["content"]["parts"][0]["text"]
                            ).strip()
                        elif resp.status_code in {429, 503, 404}:
                            last_error = ValueError(f"Gemini error ({resp.status_code})")
                            continue
                        else:
                            resp.raise_for_status()
                    except Exception as exc:
                        last_error = exc
                        continue

            if last_error:
                raise last_error
            raise ValueError("All Gemini models failed for text generation.")

        elif self.provider == "openai":
            api_key = settings.OPENAI_API_KEY or "no-key-required"
            base_url = (settings.OPENAI_API_BASE or "https://api.openai.com/v1").rstrip("/")
            model = settings.LLM_MODEL_NAME

            url = f"{base_url}/chat/completions"
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            }
            messages: list[dict[str, str]] = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})

            payload = {
                "model": model,
                "messages": messages,
                "temperature": temp,
            }

            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
                return str(data["choices"][0]["message"]["content"]).strip()
        elif self.provider == "anthropic":
            raw_text, _, _ = await call_anthropic_messages(
                model=settings.LLM_MODEL_NAME,
                system_prompt=system_prompt or "",
                user_content=prompt,
                max_tokens=4096,
                timeout=self.timeout,
                temperature=temp,
            )
            return raw_text.strip()
        else:
            raise ValueError(f"Unsupported LLM provider: {self.provider}")


def get_llm_client() -> LLMClient:
    return LLMClient()
