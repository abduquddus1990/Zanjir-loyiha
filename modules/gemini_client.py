"""Gemini (google.genai) uchun umumiy yordamchi: JSON javob, qayta urinish, katta videolar uchun Files API.

Qat'iy Fail-Safe: barcha modellar javob bermasa RuntimeError ko'tariladi - chaqiruvchi nashrni to'xtatadi.
"""
import os
import json
import time

# gemini-2.5-flash(-lite) retired for this project ("no longer available to new users" - 404);
# ordered by published per-token price among models this key can actually reach.
DEFAULT_MODELS = ["gemini-flash-latest", "gemini-3.6-flash", "gemini-3.8-flash", "gemini-3.5-flash"]
LITE_MODELS = ["gemini-flash-lite-latest", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]
TRANSIENT_MARKERS = ("503", "429", "500", "UNAVAILABLE", "RESOURCE_EXHAUSTED", "disconnected", "timed out", "deadline")
INLINE_LIMIT = 19 * 1024 * 1024


class GeminiClient:
    def __init__(self, api_key: str, models: list | None = None):
        from google import genai

        if not api_key:
            raise RuntimeError("gemini_api_key config.json da yo'q")
        self.client = genai.Client(api_key=api_key)
        self.models = models or DEFAULT_MODELS

    def video_part(self, video_path: str):
        """Kichik videoni inline, kattasini Files API orqali yuboradi."""
        from google.genai import types

        if os.path.getsize(video_path) <= INLINE_LIMIT:
            with open(video_path, "rb") as f:
                return types.Part.from_bytes(data=f.read(), mime_type="video/mp4")
        uploaded = self.client.files.upload(file=video_path)
        for _ in range(60):
            state = str(getattr(uploaded, "state", "")).upper()
            if "ACTIVE" in state:
                return uploaded
            if "FAILED" in state:
                raise RuntimeError(f"Gemini Files API videoni qabul qilmadi: {video_path}")
            time.sleep(5)
            uploaded = self.client.files.get(name=uploaded.name)
        raise RuntimeError("Gemini Files API: video tayyor bo'lmadi (timeout)")

    def json(self, contents, temperature: float = 0.2, lite: bool = False, models: list | None = None) -> dict:
        from google.genai import types

        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=temperature,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )
        candidate_models = models or (LITE_MODELS if lite else self.models)
        last_err = None
        for model in candidate_models:
            for attempt in range(3):
                try:
                    resp = self.client.models.generate_content(model=model, contents=contents, config=config)
                    data = json.loads(resp.text)
                    if isinstance(data, list) and data and isinstance(data[0], dict):
                        data = data[0]
                    return data
                except Exception as e:
                    last_err = e
                    print(f"⚠️ Gemini ({model}, {attempt + 1}/3): {str(e)[:120]}", flush=True)
                    if not any(m in str(e) for m in TRANSIENT_MARKERS):
                        break
                    if "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e):
                        break  # shu model kvotasi tugagan - keyingi modelga o'tamiz
                    time.sleep(10 * (attempt + 1))
        raise RuntimeError(f"Gemini javob bermadi (Fail-Safe, nashr to'xtatildi): {last_err}")
