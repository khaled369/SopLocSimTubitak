"""Complex-baseband frequency-modulated signal generation."""

import numpy as np


class FmSignalGenerator:
    """Generate a continuous, single-tone FM complex-baseband waveform."""

    SAMPLE_RATE = 228_000
    MODULATION = "FM"

    def __init__(self, sample_rate=SAMPLE_RATE, audio_frequency=1_000.0,
                 frequency_deviation=75_000.0, amplitude=1.0, phase=0.0):
        self.sample_rate = float(sample_rate)
        self.audio_frequency = float(audio_frequency)
        self.frequency_deviation = float(frequency_deviation)
        self.amplitude = float(amplitude)
        self.phase = float(phase)
        self.sample_index = 0
        if self.sample_rate <= 0:
            raise ValueError("sample_rate must be positive")
        if not 0 <= self.audio_frequency < self.sample_rate / 2:
            raise ValueError("audio_frequency must be in [0, sample_rate / 2)")
        if self.frequency_deviation < 0:
            raise ValueError("frequency_deviation must be non-negative")

    def generate_samples(self, count):
        """Return exactly ``count`` continuous complex64 FM samples."""
        if count < 0:
            raise ValueError("count must be non-negative")
        count = int(count)
        if count == 0:
            return np.empty(0, dtype=np.complex64)

        indices = self.sample_index + np.arange(count, dtype=float)
        omega = 2.0 * np.pi * self.audio_frequency / self.sample_rate
        modulation_index = (self.frequency_deviation / self.audio_frequency
                            if self.audio_frequency else 0.0)
        phase = self.phase + modulation_index * np.sin(omega * indices)
        samples = self.amplitude * np.exp(1j * phase)
        self.sample_index += count
        return samples.astype(np.complex64)
