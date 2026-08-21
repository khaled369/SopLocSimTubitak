"""DAB Mode-I complex-baseband physical-layer waveform generation.

The generator implements Mode-I sample timing, transmission-frame boundaries,
the null symbol, frequency interleaving, and differential QPSK for randomly
generated payload bits. The phase-reference symbol is still a deterministic
placeholder, so this remains unsuitable for receiver interoperability or
formal conformance testing until the ETSI PRS table and FIC/MSC chain are
implemented.
"""

import numpy as np


class DabSignalGenerator:
    """Produce continuous Mode-I DAB samples from a random payload source."""

    SAMPLE_RATE = 2_048_000
    FFT_SIZE = 2_048
    ACTIVE_CARRIERS = 1_536
    GUARD_SAMPLES = 504
    SYMBOL_SAMPLES = FFT_SIZE + GUARD_SAMPLES
    NULL_SAMPLES = 2_656
    SYMBOLS_PER_FRAME = 76
    FRAME_SAMPLES = 196_608
    MODULATION = "D-QPSK-OFDM"

    def __init__(self, seed=None):
        self.rng = np.random.default_rng(seed)
        self._sample_buffer = np.empty(0, dtype=np.complex64)
        self._previous_carriers = np.ones(self.ACTIVE_CARRIERS, dtype=np.complex128)
        self._carrier_bins = self._mode_i_carrier_bins()

    @classmethod
    def _mode_i_carrier_bins(cls):
        """Return the ETSI Mode-I frequency-interleaved carrier bin mapping."""
        permutation = [0]
        for _ in range(1, cls.FFT_SIZE):
            permutation.append((13 * permutation[-1] + 511) % cls.FFT_SIZE)
        carriers = [value for value in permutation if 256 <= value <= 1792 and value != 1024]
        if len(carriers) != cls.ACTIVE_CARRIERS:
            raise RuntimeError("invalid DAB Mode-I carrier interleaver")
        return np.asarray(carriers, dtype=int) - 1024

    def _ofdm_symbol(self, carriers):
        """Map frequency-interleaved carriers to one cyclic-prefix OFDM symbol."""
        spectrum = np.zeros(self.FFT_SIZE, dtype=np.complex128)
        spectrum[np.mod(self._carrier_bins, self.FFT_SIZE)] = carriers
        useful = np.fft.ifft(spectrum) * np.sqrt(self.FFT_SIZE)
        return np.concatenate((useful[-self.GUARD_SAMPLES:], useful)).astype(np.complex64)

    def _phase_reference_symbol(self):
        """Return the current deterministic PRS placeholder.

        The all-one carrier vector seeds differential modulation correctly but
        is not the ETSI-defined PRS sequence; see the module docstring.
        """
        self._previous_carriers = np.ones(self.ACTIVE_CARRIERS, dtype=np.complex128)
        return self._ofdm_symbol(self._previous_carriers)

    def _data_symbol(self):
        """Generate one random, differentially QPSK-modulated OFDM symbol."""
        phase_indices = self.rng.integers(0, 4, size=self.ACTIVE_CARRIERS)
        differential_phases = np.exp(1j * (np.pi / 2.0) * phase_indices)
        self._previous_carriers *= differential_phases
        return self._ofdm_symbol(self._previous_carriers)

    def generate_symbols(self, count=1):
        """Generate ``count`` cyclic-prefix OFDM symbols as complex64 samples."""
        if count < 1:
            return np.empty(0, dtype=np.complex64)

        return np.concatenate([self._data_symbol() for _ in range(count)])

    def generate_frame(self):
        """Generate one 96 ms Mode-I transmission frame (196,608 samples)."""
        symbols = [self._phase_reference_symbol()]
        symbols.extend(self._data_symbol() for _ in range(self.SYMBOLS_PER_FRAME - 1))
        frame = np.concatenate((np.zeros(self.NULL_SAMPLES, dtype=np.complex64), *symbols))
        if len(frame) != self.FRAME_SAMPLES:
            raise RuntimeError("invalid DAB Mode-I frame length")
        return frame

    def generate_samples(self, count):
        """Generate at least ``count`` samples and trim to that exact length."""
        if count < 0:
            raise ValueError("count must be non-negative")
        while len(self._sample_buffer) < count:
            self._sample_buffer = np.concatenate((self._sample_buffer, self.generate_frame()))
        samples = self._sample_buffer[:count]
        self._sample_buffer = self._sample_buffer[count:]
        return samples
