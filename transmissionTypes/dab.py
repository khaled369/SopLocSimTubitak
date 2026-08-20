"""A lightweight DAB Mode-I complex-baseband signal generator.

This generates continuous OFDM symbols using the key ETSI DAB Mode-I waveform
parameters (2.048 MHz sampling rate, 2,048-point IFFT, 1,536 active carriers,
and a 504-sample guard interval).  It intentionally does not implement the
complete DAB protocol stack: PRS, FIC/MSC framing, convolutional coding,
interleaving, and audio coding are outside this simulator waveform generator.
"""

import numpy as np


class DabSignalGenerator:
    """Produce deterministic, QPSK-modulated DAB Mode-I-like OFDM samples."""

    SAMPLE_RATE = 2_048_000
    FFT_SIZE = 2_048
    ACTIVE_CARRIERS = 1_536
    GUARD_SAMPLES = 504
    MODULATION = "QPSK-OFDM"

    def __init__(self, seed=None):
        self.rng = np.random.default_rng(seed)

    def generate_symbols(self, count=1):
        """Generate ``count`` cyclic-prefix OFDM symbols as complex64 samples."""
        if count < 1:
            return np.empty(0, dtype=np.complex64)

        # DAB Mode I uses 1,536 active subcarriers around DC.  Keep DC null.
        qpsk = (self.rng.integers(0, 2, (count, self.ACTIVE_CARRIERS)) * 2 - 1
                + 1j * (self.rng.integers(0, 2, (count, self.ACTIVE_CARRIERS)) * 2 - 1))
        qpsk = qpsk / np.sqrt(2.0)

        spectrum = np.zeros((count, self.FFT_SIZE), dtype=np.complex128)
        half = self.ACTIVE_CARRIERS // 2
        spectrum[:, 1:half + 1] = qpsk[:, :half]
        spectrum[:, -half:] = qpsk[:, half:]
        useful = np.fft.ifft(spectrum, axis=1) * np.sqrt(self.FFT_SIZE)
        with_guard = np.concatenate((useful[:, -self.GUARD_SAMPLES:], useful), axis=1)
        return with_guard.astype(np.complex64, copy=False).reshape(-1)

    def generate_samples(self, count):
        """Generate at least ``count`` samples and trim to that exact length."""
        if count < 0:
            raise ValueError("count must be non-negative")
        symbol_length = self.FFT_SIZE + self.GUARD_SAMPLES
        symbols = int(np.ceil(count / symbol_length))
        return self.generate_symbols(symbols)[:count]
