"""NVIDIA image-to-image scene-composition service.

The supplied PDF character art is encoded and sent as the source image.  This
service never creates a character from a text-only request.
"""
import base64
import json
import time
from pathlib import Path
import requests
from core.config import Config
from core.logger import logger

class NVIDIAService:
    MODEL_ENDPOINTS = {
        "flux.1-dev": "black-forest-labs/flux.1-dev",
        "flux.1-kontext-dev": "black-forest-labs/flux.1-kontext-dev",
        "default": "black-forest-labs/flux.1-dev",
    }

    def __init__(self):
        self.model = Config.NVIDIA_IMAGE_MODEL
        model_path = self.MODEL_ENDPOINTS.get(self.model, self.MODEL_ENDPOINTS["default"])
        self.url = f"https://ai.api.nvidia.com/v1/genai/{model_path}"
        self.headers = {"Authorization": f"Bearer {Config.NVIDIA_API_KEY}", "Content-Type": "application/json", "Accept": "application/json"}

    @staticmethod
    def _data_uri(image_path: Path) -> str:
        image_path = Path(image_path)
        if not image_path.is_file():
            raise FileNotFoundError(f"Character source image does not exist: {image_path}")
        mime = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}.get(image_path.suffix.lower(), "image/png")
        return f"data:{mime};base64,{base64.b64encode(image_path.read_bytes()).decode('ascii')}"

    @staticmethod
    def _response_image(data: dict) -> bytes:
        """Extract base64 image bytes from an NVIDIA API response.

        The NVIDIA NIM API returns images in several possible shapes depending
        on the model endpoint.  We try the most common layouts first:

        1. ``{"data": [{"b64_json": "..."}]}``  — standard OpenAI-compatible shape
        2. ``{"artifacts": [{"base64": "..."}]}`` — some NIM endpoints
        3. ``{"choices": [{"message": {"content": "..."}}]}`` — chat-style endpoints
           (content may be a JSON string containing ``b64_json``)
        """
        # 1. Standard data array (most common for FLUX)
        items = data.get("data")
        if isinstance(items, list) and items:
            value = items[0].get("b64_json")
            if value:
                return base64.b64decode(value)

        # 2. Artifacts array
        items = data.get("artifacts")
        if isinstance(items, list) and items:
            value = items[0].get("base64")
            if value:
                return base64.b64decode(value)

        # 3. Top-level b64_json (older endpoints)
        value = data.get("b64_json")
        if value:
            return base64.b64decode(value)

        # 4. result.b64_json
        result = data.get("result")
        if isinstance(result, dict):
            value = result.get("b64_json")
            if value:
                return base64.b64decode(value)

        # 5. Chat-style: choices[].message.content may contain JSON with b64_json
        choices = data.get("choices")
        if isinstance(choices, list) and choices:
            content = choices[0].get("message", {}).get("content", "")
            if content:
                try:
                    inner = json.loads(content)
                    value = inner.get("b64_json")
                    if value:
                        return base64.b64decode(value)
                except (json.JSONDecodeError, TypeError):
                    pass

        raise ValueError(f"NVIDIA response contains no image bytes (keys: {list(data)})")

    def compose_scene(self, source_image: Path, visual_prompt: str, output_path: Path, *, retry: int = 3) -> Path:
        """Use NVIDIA image-to-image with *source_image* in ``images``.

        The text prompt only supplies Dublin context; character identity comes
        from the original source image.
        """
        output_path = Path(output_path); output_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"prompt": visual_prompt, "images": [self._data_uri(source_image)], "width": Config.IMAGE_WIDTH, "height": Config.IMAGE_HEIGHT, "samples": 1, "seed": 0}
        error = None
        for attempt in range(1, retry + 1):
            try:
                response = requests.post(self.url, headers=self.headers, json=payload, timeout=180)
                response.raise_for_status()
                output_path.write_bytes(self._response_image(response.json()))
                logger.image(f"Image-to-image scene saved to {output_path}")
                return output_path
            except Exception as exc:
                error = exc
                logger.warn(f"NVIDIA image-to-image attempt {attempt}/{retry} failed: {exc}")
                if attempt < retry: time.sleep(2 ** attempt)
        raise RuntimeError(f"NVIDIA image-to-image failed for {source_image}: {error}")

    def compose_scene_images(self, scenes: list, output_dir: Path) -> list:
        """Optional scene-background composites; requires ``character_image`` per scene."""
        output_dir = Path(output_dir); output_dir.mkdir(parents=True, exist_ok=True)
        result = []
        for index, scene in enumerate(scenes, 1):
            try:
                result.append(self.compose_scene(scene["character_image"], scene["visual_prompt"], output_dir / f"scene_{index:03d}_composite.png"))
            except Exception as exc:
                logger.error(f"Scene {index} composition failed: {exc}"); result.append(None)
        return result
