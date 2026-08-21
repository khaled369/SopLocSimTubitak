"""DAB+ complex-baseband waveform generation.

DAB+ uses the same ETSI DAB physical layer as DAB.  The distinction is the
encoded programme payload (DAB+ uses HE-AAC v2 rather than the original DAB
audio coding), which is represented here through its own generator and signal
metadata.  Audio encoding and multiplex construction remain outside the RF
propagation simulator.
"""

from transmissionTypes.dab import DabSignalGenerator


class DabPlusSignalGenerator(DabSignalGenerator):
    """Produce a DAB+ Mode-I-like OFDM waveform with an independent payload RNG."""

    MODULATION = "D-QPSK-OFDM (DAB+)"
