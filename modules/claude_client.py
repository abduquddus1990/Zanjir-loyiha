"""Claude (Anthropic) uchun umumiy yordamchi: rasmlar + matn -> JSON javob.

Gemini akkaunti bloklangani sababli koinot tahlili shu klient orqali ishlaydi. Claude videoni to'g'ridan-to'g'ri
qabul qilmaydi, shuning uchun videodan bir nechta kadr olinib, rasm sifatida yuboriladi.

Qat'iy Fail-Safe: javob olinmasa RuntimeError ("... javob bermadi ...") ko'tariladi - chaqiruvchi nashrni to'xtatadi.
"""
import os
import re
import json
import time
import base64

DEFAULT_MODEL = "claude-sonnet-5-5"
USAGE_LOG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "claude_usage.jsonl")
# Server tomonidagi refusal-fallback faqat shu modellarda qo'llanadi
FALLBACK_MODELS = {"claude-sonnet-5-5", "claude-opus-5-5", "claude-fable-5-1"}
# 1M token uchun narx ($): (kirish, chiqish)
PRICES = {"claude-sonnet-5-5": (2.0, 10.0), "claude-haiku-4-5": (1.0, 5.0), "claude-opus-5-5": (4.0, 20.0)}


class ClaudeClient:
    def __init__(self, api_key: str, model: str = ""):
        import anthropic

        if not api_key:
            raise RuntimeError("anthropic_api_key config.json da yo'q")
        # SDK 429/5xx/tarmoq xatolarini o'zi qayta urinadi (max_retries); boshqa xatoda darhol to'xtaymiz -
        # tugagan kvota yoki balansga tinimsiz so'rov yuborilmaydi.
        self.client = anthropic.Anthropic(api_key=api_key, max_retries=3, timeout=300.0)
        self.model = model or DEFAULT_MODEL

    @staticmethod
    def video_frames(video_path: str, count: int = 8, width: int = 540) -> list[dict]:
        """Videodan teng oraliqda kadrlar olib, Claude rasm bloklariga aylantiradi."""
        import cv2

        cap = cv2.VideoCapture(video_path)
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
        blocks = []
        for i in range(count):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(total * (0.04 + 0.92 * i / max(1, count - 1))))
            ok, frame = cap.read()
            if not ok:
                continue
            height = int(frame.shape[0] * width / frame.shape[1])
            ok, buf = cv2.imencode(".jpg", cv2.resize(frame, (width, height)), [cv2.IMWRITE_JPEG_QUALITY, 85])
            if ok:
                blocks.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                           "data": base64.standard_b64encode(buf.tobytes()).decode()}})
        cap.release()
        if not blocks:
            raise RuntimeError(f"Videodan kadr olinmadi: {video_path}")
        return blocks

    def _log_usage(self, model: str, resp, tag: str) -> None:
        u = resp.usage
        pin, pout = PRICES.get(model, (0, 0))
        row = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "model": model, "tag": tag,
               "input": u.input_tokens, "output": u.output_tokens,
               "usd": round(u.input_tokens * pin / 1e6 + u.output_tokens * pout / 1e6, 5)}
        try:
            with open(USAGE_LOG, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
        except OSError:
            pass

    def json(self, prompt: str, images: list | None = None, cache_path: str = "", tag: str = "",
             max_tokens: int = 16000) -> dict:
        """cache_path berilsa, muvaffaqiyatli javob diskka saqlanadi va keyingi urinishda qayta pul to'lanmaydi."""
        import anthropic

        if cache_path and os.path.exists(cache_path):
            with open(cache_path, encoding="utf-8") as f:
                print(f"♻️ Claude javobi keshdan olindi: {os.path.basename(cache_path)}", flush=True)
                return json.load(f)

        content = list(images or []) + [{"type": "text", "text": prompt + "\n\nReturn ONLY one JSON object."}]
        extra = {}
        if self.model in FALLBACK_MODELS:
            # Xavfsizlik filtri so'rovni rad etsa, server o'zi mos zaxira modelda qayta ishlaydi
            extra = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}
        try:
            resp = self.client.beta.messages.create(
                model=self.model, max_tokens=max_tokens,
                messages=[{"role": "user", "content": content}], **extra,
            )
        except anthropic.APIStatusError as e:
            raise RuntimeError(f"Claude javob bermadi (Fail-Safe, nashr to'xtatildi): {e.status_code} {e.message}")
        except anthropic.APIConnectionError as e:
            raise RuntimeError(f"Claude javob bermadi (Fail-Safe, tarmoq): {e}")

        if resp.stop_reason == "refusal":
            raise RuntimeError("Claude so'rovni rad etdi (refusal)")
        self._log_usage(self.model, resp, tag)
        text = "".join(b.text for b in resp.content if b.type == "text")
        match = re.search(r"\{.*\}", text, re.S)
        if not match:
            raise RuntimeError(f"Claude javobida JSON topilmadi: {text[:200]}")
        try:
            data = json.loads(match.group(0))
        except json.JSONDecodeError:
            data, _ = json.JSONDecoder().raw_decode(match.group(0))
        if cache_path:
            with open(cache_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
        return data
