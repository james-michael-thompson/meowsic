"""
Sfizz-based renderer for SFZ instruments.
"""

import subprocess
import wave
from pathlib import Path

from . import Renderer, RenderError, RenderResult


class SfizzRenderer(Renderer):
    """
    Renderer implementation using sfizz_render CLI tool.

    Sfizz is an SFZ-compatible sample player that can render MIDI files
    to audio offline using the sfizz_render command-line tool.
    """

    def __init__(self, sfizz_path: str = "sfizz_render"):
        """
        Initialize the Sfizz renderer.

        Args:
            sfizz_path: Path to the sfizz_render executable
        """
        self.sfizz_path = sfizz_path

    def render(
        self,
        midi_path: Path,
        output_path: Path,
        instrument_path: Path,
        sample_rate: int = 44100,
        gain: float = 1.0,
    ) -> RenderResult:
        """Render MIDI to WAV using sfizz_render CLI."""
        if not midi_path.exists():
            raise RenderError(f"MIDI file not found: {midi_path}")

        if not instrument_path.exists():
            raise RenderError(f"Instrument file not found: {instrument_path}")

        # Build sfizz_render command
        # Note: sfizz_render doesn't support gain, apply it in post-processing
        cmd = [
            self.sfizz_path,
            "--sfz", str(instrument_path),
            "--midi", str(midi_path),
            "--wav", str(output_path),
            "--samplerate", str(sample_rate),
        ]

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300,  # 5 minute timeout
            )

            if result.returncode != 0:
                error_msg = result.stderr or result.stdout or "Unknown error"
                raise RenderError(f"sfizz_render failed: {error_msg}")

            if not output_path.exists():
                raise RenderError("sfizz_render completed but output file not created")

        except subprocess.TimeoutExpired:
            raise RenderError("Render timed out after 5 minutes")
        except FileNotFoundError:
            raise RenderError(
                f"sfizz_render not found at '{self.sfizz_path}'. "
                "Ensure sfizz is installed."
            )

        # Get duration from the WAV file
        duration = self._get_wav_duration(output_path)

        return RenderResult(
            wav_path=output_path,
            sample_rate=sample_rate,
            duration_seconds=duration,
        )

    def get_instrument_extension(self) -> str:
        """SFZ instruments use the .sfz extension."""
        return ".sfz"

    def validate_instrument(self, instrument_path: Path) -> bool:
        """Check if the instrument file exists and has correct extension."""
        return (
            instrument_path.exists()
            and instrument_path.suffix.lower() == ".sfz"
        )

    def _get_wav_duration(self, wav_path: Path) -> float:
        """Get the duration of a WAV file in seconds."""
        try:
            with wave.open(str(wav_path), "rb") as wav_file:
                frames = wav_file.getnframes()
                rate = wav_file.getframerate()
                return frames / float(rate)
        except Exception:
            return 0.0
