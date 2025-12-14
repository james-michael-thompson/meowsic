"""
Renderer abstraction for MIDI-to-audio conversion.

This module defines the base interface for audio renderers, allowing
different backends (Sfizz, Carla for LV2, etc.) to be swapped in.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class RenderResult:
    """Result of a render operation."""
    wav_path: Path
    sample_rate: int
    duration_seconds: float


class Renderer(ABC):
    """
    Abstract base class for MIDI-to-audio renderers.

    Implementations should handle rendering MIDI files to WAV format
    using their respective audio engines.
    """

    @abstractmethod
    def render(
        self,
        midi_path: Path,
        output_path: Path,
        instrument_path: Path,
        sample_rate: int = 44100,
        gain: float = 1.0,
    ) -> RenderResult:
        """
        Render a MIDI file to WAV audio.

        Args:
            midi_path: Path to the input MIDI file
            output_path: Path for the output WAV file
            instrument_path: Path to the instrument definition (e.g., .sfz file)
            sample_rate: Audio sample rate in Hz
            gain: Output gain multiplier (0.1-2.0)

        Returns:
            RenderResult with output file info

        Raises:
            RenderError: If rendering fails
        """
        pass

    @abstractmethod
    def get_instrument_extension(self) -> str:
        """Return the file extension for instrument definitions (e.g., '.sfz')."""
        pass

    @abstractmethod
    def validate_instrument(self, instrument_path: Path) -> bool:
        """Check if an instrument definition is valid for this renderer."""
        pass


class RenderError(Exception):
    """Raised when audio rendering fails."""
    pass
