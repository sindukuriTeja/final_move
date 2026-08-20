"""
AI Film Studio - Logging Utility
Provides consistent, color-coded logging across the pipeline.
"""

import sys
from datetime import datetime
from pathlib import Path


class Logger:
    """Simple colored logger for the film studio pipeline."""

    COLORS = {
        "RESET": "\033[0m",
        "BOLD": "\033[1m",
        "RED": "\033[91m",
        "GREEN": "\033[92m",
        "YELLOW": "\033[93m",
        "BLUE": "\033[94m",
        "MAGENTA": "\033[95m",
        "CYAN": "\033[96m",
        "WHITE": "\033[97m",
    }

    PHASE_COLORS = {
        "INIT": "CYAN",
        "IMAGE": "BLUE",
        "VIDEO": "MAGENTA",
        "VOICE": "GREEN",
        "AUDIO": "YELLOW",
        "COMPOSE": "RED",
        "DONE": "GREEN",
        "ERROR": "RED",
        "WARN": "YELLOW",
        "INFO": "BLUE",
    }

    def __init__(self, name="Studio", log_file=None):
        self.name = name
        self.log_file = log_file
        self.start_time = datetime.now()

        if log_file:
            Path(log_file).parent.mkdir(parents=True, exist_ok=True)
            with open(log_file, "w") as f:
                f.write(f"AI Film Studio Log - {self.start_time.isoformat()}\n")
                f.write("=" * 60 + "\n")

    def _color(self, text, color_name):
        if color_name in self.COLORS:
            return f"{self.COLORS[color_name]}{text}{self.COLORS['RESET']}"
        return text

    def _format(self, message, phase="INFO"):
        elapsed = datetime.now() - self.start_time
        seconds = elapsed.total_seconds()
        phase_tag = f"[{phase}]"
        colored_phase = self._color(phase_tag, self.PHASE_COLORS.get(phase, "WHITE"))
        return f"[{seconds:6.1f}s] {colored_phase} {self._color(f'[{self.name}]', 'BOLD')} {message}"

    def log(self, message, phase="INFO"):
        formatted = self._format(message, phase)
        print(formatted, flush=True)

        if self.log_file:
            # Write plain text (no colors) to file
            with open(self.log_file, "a") as f:
                f.write(formatted.replace("\033[0m", "").replace("\033[1m", "").replace("\033[91m", "").replace("\033[92m", "").replace("\033[93m", "").replace("\033[94m", "").replace("\033[95m", "").replace("\033[96m", "").replace("\033[97m", "") + "\n")

    def init(self, message):
        self.log(message, "INIT")

    def image(self, message):
        self.log(message, "IMAGE")

    def video(self, message):
        self.log(message, "VIDEO")

    def voice(self, message):
        self.log(message, "VOICE")

    def audio(self, message):
        self.log(message, "AUDIO")

    def compose(self, message):
        self.log(message, "COMPOSE")

    def done(self, message):
        self.log(message, "DONE")

    def error(self, message):
        self.log(message, "ERROR")

    def warn(self, message):
        self.log(message, "WARN")

    def info(self, message):
        self.log(message, "INFO")

    def section(self, title):
        """Print a visual section divider."""
        line = f"{'=' * 60}"
        self.log(self._color(line, "CYAN"))
        self.log(self._color(f"  {title}", "BOLD"))
        self.log(self._color(line, "CYAN"))

    def progress(self, current, total, message=""):
        """Print a progress bar."""
        pct = current / total * 100 if total > 0 else 0
        bar_len = 30
        filled = int(bar_len * current / total) if total > 0 else 0
        bar = "█" * filled + "░" * (bar_len - filled)
        self.info(f"[{bar}] {current}/{total} ({pct:.0f}%) {message}")


# Global logger instance
logger = Logger("Studio")