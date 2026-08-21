"""Broadcast-FM stereo multiplex and complex-baseband modulation."""

import numpy as np


class FmSignalGenerator:
    """Generate a continuous broadcast-FM stereo composite waveform.

    Random left/right audio is low-pass filtered to the audio band, pre-
    emphasized, and multiplexed as L+R, a 19 kHz pilot, and DSB-SC L-R at
    38 kHz before complex-baseband FM modulation.
    """

    SAMPLE_RATE = 228_000
    MODULATION = "WBFM stereo multiplex"

    def __init__(self, sample_rate=SAMPLE_RATE, audio_frequency=1_000.0,
                 frequency_deviation=75_000.0, amplitude=1.0, phase=0.0,
                 stereo=True, preemphasis_us=50.0, pilot_amplitude=0.1, seed=None):
        self.sample_rate = float(sample_rate)
        self.audio_frequency = float(audio_frequency)
        self.frequency_deviation = float(frequency_deviation)
        self.amplitude = float(amplitude)
        self.phase = float(phase)
        self.sample_index = 0
        self.stereo = bool(stereo)
        self.preemphasis_us = float(preemphasis_us)
        self.pilot_amplitude = float(pilot_amplitude)
        self.rng = np.random.default_rng(seed)
        self._left_state = 0.0
        self._right_state = 0.0
        self._left_previous = 0.0
        self._right_previous = 0.0
        if self.sample_rate <= 0:
            raise ValueError("sample_rate must be positive")
        if not 0 <= self.audio_frequency < self.sample_rate / 2:
            raise ValueError("audio_frequency must be in [0, sample_rate / 2)")
        if self.frequency_deviation < 0:
            raise ValueError("frequency_deviation must be non-negative")
        if self.stereo and self.sample_rate < 120_000:
            raise ValueError("stereo FM multiplex generation requires at least a 120 kHz sample rate")
        if self.preemphasis_us < 0:
            raise ValueError("preemphasis_us must be non-negative")
        if not 0 <= self.pilot_amplitude <= 0.2:
            raise ValueError("pilot_amplitude must be between 0 and 0.2")

    def _random_audio(self, count, channel):
        """Generate random audio with a one-pole 15 kHz low-pass response."""
        alpha = 1.0 - np.exp(-2.0 * np.pi * 15_000.0 / self.sample_rate)
        state = self._left_state if channel == "left" else self._right_state
        samples = np.empty(count, dtype=np.float64)
        noise = self.rng.uniform(-1.0, 1.0, count)
        for i, value in enumerate(noise):
            state += alpha * (value - state)
            samples[i] = state
        if channel == "left":
            self._left_state = state
        else:
            self._right_state = state
        return samples

    def _preemphasize(self, samples, channel):
        """Apply the selected 50/75 microsecond broadcast pre-emphasis."""
        previous = self._left_previous if channel == "left" else self._right_previous
        coefficient = self.preemphasis_us * 1e-6 * self.sample_rate
        result = np.empty_like(samples)
        for i, value in enumerate(samples):
            result[i] = value + coefficient * (value - previous)
            previous = value
        if channel == "left":
            self._left_previous = previous
        else:
            self._right_previous = previous
        return result

    def generate_multiplex(self, count):
        """Return a normalized stereo multiplex baseband signal."""
        left = self._preemphasize(self._random_audio(count, "left"), "left")
        right = self._preemphasize(self._random_audio(count, "right"), "right")
        indices = self.sample_index + np.arange(count, dtype=float)
        pilot = self.pilot_amplitude * np.sin(2.0 * np.pi * 19_000.0 * indices / self.sample_rate)
        multiplex = 0.45 * (left + right) + pilot
        if self.stereo:
            multiplex += 0.45 * (left - right) * np.cos(2.0 * np.pi * 38_000.0 * indices / self.sample_rate)
        peak = np.max(np.abs(multiplex))
        return multiplex / peak if peak else multiplex

    def generate_samples(self, count):
        """Return exactly ``count`` continuous complex64 FM samples."""
        if count < 0:
            raise ValueError("count must be non-negative")
        count = int(count)
        if count == 0:
            return np.empty(0, dtype=np.complex64)

        multiplex = self.generate_multiplex(count)
        phase_steps = 2.0 * np.pi * self.frequency_deviation * multiplex / self.sample_rate
        phase = self.phase + np.cumsum(phase_steps)
        samples = self.amplitude * np.exp(1j * phase)
        self.phase = float(phase[-1] % (2.0 * np.pi))
        self.sample_index += count
        return samples.astype(np.complex64)
