from core.signal import Signal
import core.clock
from transmissionTypes.pal import PalSignalGenerator
from transmissionTypes.dab import DabSignalGenerator
from transmissionTypes.dab_plus import DabPlusSignalGenerator
from transmissionTypes.fm import FmSignalGenerator
import numpy as np

class Transmitter:
    """
    A class representing a transmitter device.
    Attributes: id, position, clock, signal
    Methods: generate_signal(), transmit()
    Purpose: Models a transmitting device with a signal and clock.
    """
    def __init__(self, id, position, clock:core.clock.Clock, carrier_frequency=None,
                 power=None, transmission_type="PAL", transmission_config=None):
        self.id = id
        self.position = position
        self.clock = clock
        self.carrier_frequency = carrier_frequency
        self.power = power
        self.transmission_type = str(transmission_type).upper()
        self.transmission_config = transmission_config or {}
        if self.transmission_type not in {"PAL", "DAB", "DAB+", "FM"}:
            raise ValueError(f"Unsupported transmission type: {transmission_type}")
        self.signals = []
        # Persistent generator and buffer for streaming
        self.pal_gen = PalSignalGenerator(seed=self.transmission_config.get("seed"))
        dab_generator = DabPlusSignalGenerator if self.transmission_type == "DAB+" else DabSignalGenerator
        self.dab_gen = dab_generator(seed=self.transmission_config.get("seed"))
        self.fm_gen = FmSignalGenerator(**self.transmission_config) if self.transmission_type == "FM" else None
        self.signal_buffer = np.array([], dtype=np.float64)
        # self.timestamps = []

    def generate_signal(self, data=None, frequency=None, modulation=None, timestamp=0, config:dict =None):
        # timestamp = self.clock.get_local_time(timestamp)
        simulation_cfg = (config or {}).get("simulation", config or {})
        duration = float(simulation_cfg.get("signal_duration", 0.1))

        if data is not None:
            chunk = np.asarray(data)
            sample_rate = self.transmission_config.get("sample_rate", PalSignalGenerator.SAMP_RATE)
            signal = Signal(data=chunk, sample_rate=sample_rate,
                            carrier_frequency=self.carrier_frequency, timestamp=timestamp,
                            modulation=modulation, standard=self.transmission_type,
                            duration=len(chunk) / sample_rate)
            self.signals = [(signal, timestamp)]
            return signal
        
        if self.transmission_type in {"DAB", "DAB+"}:
            sample_rate = self.dab_gen.SAMPLE_RATE
            required_samples = int(round(duration * sample_rate))
            chunk = self.dab_gen.generate_samples(required_samples)
            signal = Signal(data=chunk, sample_rate=sample_rate,
                            carrier_frequency=self.carrier_frequency, timestamp=timestamp,
                            modulation=self.dab_gen.MODULATION, standard=self.transmission_type,
                            duration=duration)
            self.signals = [(signal, timestamp)]
            return signal

        if self.transmission_type == "FM":
            sample_rate = self.fm_gen.sample_rate
            required_samples = int(round(duration * sample_rate))
            chunk = self.fm_gen.generate_samples(required_samples)
            signal = Signal(data=chunk, sample_rate=sample_rate,
                            carrier_frequency=self.carrier_frequency, timestamp=timestamp,
                            modulation=FmSignalGenerator.MODULATION, standard="FM",
                            duration=duration)
            self.signals = [(signal, timestamp)]
            return signal

        # PAL signal generation uses its persistent frame buffer for continuity.
        sample_rate = PalSignalGenerator.SAMP_RATE
        required_samples = int(duration * sample_rate)
        
        # Refill buffer if we don't have enough samples
        while len(self.signal_buffer) < required_samples:
            # Generate 1 frame at a time to append to stream
            new_data = self.pal_gen.generate_signals(fs=sample_rate, num_of_frames=1, include_chroma=True)
            self.signal_buffer = np.concatenate((self.signal_buffer, new_data))
            
        # Extract the exact chunk needed
        chunk = self.signal_buffer[:required_samples]
        self.signal_buffer = self.signal_buffer[required_samples:]
        
        # Generate a signal object with given parameters. 
        # We pass the pre-generated data so Signal doesn't generate it again.
        signal = Signal(data=chunk, sample_rate=sample_rate, carrier_frequency=self.carrier_frequency, timestamp=timestamp, modulation="PAL composite colour", standard='PAL', duration=duration)
        self.signals = [(signal, timestamp)]
        # self.timestamps.append(timestamp)   
        return signal
