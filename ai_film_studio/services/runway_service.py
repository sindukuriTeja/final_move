"""
AI Film Studio - Runway Video Generation Service

Uses Runway Dev API for high-quality video generation via Gen-4.5 and Seedance 2.5.
Supports text-to-video and image-to-video workflows.

Endpoint: https://api.dev.runwayml.com/v1/image_to_video
"""

import base64
import time
import requests
from pathlib import Path

from core.config import Config
from core.logger import logger


class RunwayService:
    """Runway Video Generation Service."""

    IMAGE_TO_VIDEO_URL = "https://api.dev.runwayml.com/v1/image_to_video"
    TEXT_TO_VIDEO_URL = "https://api.dev.runwayml.com/v1/text_to_video"
    TASK_STATUS_URL = "https://api.dev.runwayml.com/v1/tasks/{task_id}"
    TASK_OUTPUT_URL = "https://api.dev.runwayml.com/v1/tasks/{task_id}/output"
    VERSION_HEADER = "2024-11-06"

    def __init__(self):
        self.api_key = Config.RUNWAY_API_KEY
        self.model = Config.RUNWAY_VIDEO_MODEL
        self.ratio = Config.VIDEO_RATIO
        self.default_duration = Config.DEFAULT_SCENE_DURATION
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "X-Runway-Version": self.VERSION_HEADER,
        }
        logger.video(f"Initialized Runway service with model: {self.model}")

    def _image_to_base64(self, image_path: Path) -> str:
        """Convert an image file to a base64 data URI."""
        with open(image_path, "rb") as f:
            img_bytes = f.read()
        b64 = base64.b64encode(img_bytes).decode("utf-8")
        ext = image_path.suffix.lower()
        mime_map = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
        mime = mime_map.get(ext, "image/png")
        return f"data:{mime};base64,{b64}"

    def generate_video(
        self,
        prompt: str,
        image_path: Path = None,
        output_path: Path = None,
        duration: int = None,
        retry: int = 3,
        poll_interval: int = 10,
    ) -> Path:
        """
        Generate a video from text + optional image using Runway API.

        Args:
            prompt: Text prompt describing the video/motion.
            image_path: Optional starting frame image (for image-to-video).
            output_path: Where to save the video. If None, auto-generated.
            duration: Video duration in seconds (2-10 for most models).
            retry: Number of retries on failure.
            poll_interval: Seconds between polling for task status.

        Returns:
            Path to the saved video file.
        """
        duration = duration or self.default_duration

        if output_path is None:
            output_path = Config.VIDEOS_DIR / f"scene_{len(list(Config.VIDEOS_DIR.glob('*.mp4')))+1:03d}.mp4"
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Build payload
        payload = {
            "promptText": prompt,
            "model": self.model,
            "ratio": self.ratio,
            "duration": duration,
        }

        # Add image if provided (image-to-video mode)
        if image_path and image_path.exists():
            logger.video(f"Encoding image to base64: {image_path}")
            payload["promptImage"] = self._image_to_base64(image_path)
            endpoint = self.IMAGE_TO_VIDEO_URL
            logger.video("Using image-to-video mode")
        else:
            endpoint = self.TEXT_TO_VIDEO_URL
            logger.video("Using text-to-video mode")

        last_error = None
        for attempt in range(1, retry + 1):
            try:
                logger.video(f"Submitting video generation (attempt {attempt}/{retry})")
                logger.video(f"Prompt: {prompt[:100]}...")

                response = requests.post(
                    endpoint,
                    headers=self.headers,
                    json=payload,
                    timeout=120,
                )

                if response.status_code != 200:
                    logger.error(f"Runway API error {response.status_code}: {response.text}")
                    last_error = response.raise_for_status()
                    time.sleep(2 ** attempt)
                    continue

                result = response.json()
                task_id = result.get("id") or result.get("task_id")

                if not task_id:
                    logger.error(f"No task ID in response: {result}")
                    last_error = ValueError("Missing task ID")
                    continue

                logger.video(f"Task submitted: {task_id}")

                # Poll for completion
                video_url = self._wait_for_task(task_id, poll_interval=poll_interval)

                if not video_url:
                    raise RuntimeError(f"Task {task_id} completed but no output URL found")

                # Download the video
                logger.video(f"Downloading video from: {video_url[:80]}...")
                video_response = requests.get(video_url, timeout=300)
                video_response.raise_for_status()
                output_path.write_bytes(video_response.content)

                logger.video(f"✓ Video saved to {output_path}")
                return output_path

            except requests.exceptions.Timeout:
                logger.error(f"Request timed out on attempt {attempt}")
                last_error = TimeoutError(f"Attempt {attempt} timed out")
                if attempt < retry:
                    time.sleep(2 ** attempt)
                continue
            except requests.exceptions.RequestException as e:
                logger.error(f"Request failed: {e}")
                last_error = e
                if attempt < retry:
                    time.sleep(2 ** attempt)
                continue
            except RuntimeError as e:
                logger.error(f"Runtime error: {e}")
                last_error = e
                if attempt < retry:
                    time.sleep(2 ** attempt)
                continue
            except Exception as e:
                logger.error(f"Unexpected error: {e}")
                last_error = e
                if attempt < retry:
                    time.sleep(2 ** attempt)
                continue

        raise RuntimeError(
            f"Failed to generate video after {retry} attempts. "
            f"Last error: {last_error}"
        )

    def _wait_for_task(self, task_id: str, poll_interval: int = 10, max_wait: int = 1200) -> str:
        """
        Poll the Runway API for task completion.

        Args:
            task_id: The task ID to poll.
            poll_interval: Seconds between polls.
            max_wait: Maximum seconds to wait (default 10 min).

        Returns:
            URL of the generated video.
        """
        start_time = time.time()
        status_url = self.TASK_STATUS_URL.format(task_id=task_id)
        output_url = self.TASK_OUTPUT_URL.format(task_id=task_id)

        poll_count = 0
        while True:
            elapsed = time.time() - start_time
            if elapsed > max_wait:
                raise TimeoutError(f"Task {task_id} timed out after {elapsed:.0f}s")

            poll_count += 1
            logger.video(f"  Polling task status ({poll_count})... [{elapsed:.0f}s elapsed]")

            # Check task status
            status_resp = requests.get(status_url, headers=self.headers, timeout=30)
            if status_resp.status_code == 200:
                status_data = status_resp.json()
                status = status_data.get("status", "unknown")

                status_lower = status.lower() if isinstance(status, str) else ""

                if status_lower in ("completed", "succeeded"):
                    logger.video(f"  ✓ Task completed!")
                    # Extract URL from status response
                    # The Runway API returns: {"output": ["https://...mp4"]}
                    # (a list of plain URL strings, NOT objects)
                    outputs = status_data.get("output", [])
                    if not outputs:
                        outputs = status_data.get("outputs", [])

                    if outputs:
                        first = outputs[0]
                        if isinstance(first, str):
                            # Plain URL string (the actual Runway API format)
                            return first
                        elif isinstance(first, dict):
                            # Object format (fallback for other APIs)
                            url = first.get("url") or first.get("video_url")
                            if url:
                                return url

                    logger.error(f"No URL found in completed task response: {status_data}")
                    raise RuntimeError("No output URL in completed task response")

                elif status_lower in ("failed", "error"):
                    error_msg = status_data.get("error", "Unknown error")
                    raise RuntimeError(f"Task {task_id} failed: {error_msg}")

                elif status_lower in ("pending", "running", "processing", "queued"):
                    time.sleep(poll_interval)
                    continue
                else:
                    logger.warn(f"  Unknown status: {status}")
                    time.sleep(poll_interval)
                    continue

            elif status_resp.status_code == 404:
                # Task might still be initializing
                time.sleep(poll_interval)
                continue
            else:
                logger.error(f"Status check failed: {status_resp.status_code}")
                time.sleep(poll_interval)
                continue

    def generate_scene_videos(
        self,
        scenes: list,
        image_paths: list,
        output_dir: Path = None,
    ) -> list:
        """
        Generate videos for all scenes.

        Args:
            scenes: List of scene dicts with 'motion_prompt' and 'duration'.
            image_paths: List of paths to scene images (one per scene).
            output_dir: Directory to save videos.

        Returns:
            List of paths to generated videos.
        """
        output_dir = output_dir or Config.VIDEOS_DIR
        output_dir.mkdir(parents=True, exist_ok=True)
        video_paths = []

        for i, scene in enumerate(scenes):
            motion_prompt = scene.get("motion_prompt", "")
            visual_prompt = scene.get("visual_prompt", "")

            # Build a rich motion prompt
            if motion_prompt:
                full_prompt = motion_prompt
            else:
                full_prompt = f"Cinematic shot: {visual_prompt}. Slow camera movement, dramatic lighting."

            duration = scene.get("duration", self.default_duration)
            # Group scripts provide every character reference. Runway image-to-video
            # accepts one primary image only, so deliberately use the first (leader)
            # reference while the group prompt supplies the full ensemble direction.
            candidate = image_paths[i] if i < len(image_paths) else None
            image_path = candidate[0] if isinstance(candidate, (list, tuple)) and candidate else candidate
            image_path = Path(image_path) if image_path else None

            output_path = output_dir / f"scene_{i+1:03d}.mp4"

            logger.section(f"Scene {i+1}/{len(scenes)} - Video Generation")
            logger.info(f"Duration: {duration}s")
            logger.info(f"Motion: {full_prompt[:100]}...")

            try:
                path = self.generate_video(
                    prompt=full_prompt,
                    image_path=image_path,
                    output_path=output_path,
                    duration=duration,
                )
                video_paths.append(path)
            except Exception as e:
                logger.error(f"Failed to generate video for scene {i+1}: {e}")
                video_paths.append(None)

        return video_paths