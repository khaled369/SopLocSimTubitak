from core.signal import Signal
import core.clock
from transmissionTypes.pal import PalSignalGenerator
import numpy as np

class Transmitter:
    """
    A class representing a transmitter device.
    Attributes: id, position, clock, signal
    Methods: generate_signal(), transmit()
    Purpose: Models a transmitting device with a signal and clock.
    """
    def __init__(self, id, position, clock:core.clock.Clock, carrier_frequency=None, power=None):
        self.id = id
        self.position = position
        self.clock = clock
        self.carrier_frequency = carrier_frequency
        self.power = power
        self.signals = []
        # Persistent generator and buffer for streaming
        self.pal_gen = PalSignalGenerator()
        self.signal_buffer = np.array([], dtype=np.float64)
        # self.timestamps = []

    def generate_signal(self, data=None, frequency=None, modulation=None, timestamp=0, config:dict =None):
        # timestamp = self.clock.get_local_time(timestamp)
        duration = config.get("signal_duration", 0.1) if config else 0.1
        
        # Determine sample rate (assuming PAL default if not specified)
        sample_rate = PalSignalGenerator.SAMP_RATE
        required_samples = int(duration * sample_rate)
        
        # Refill buffer if we don't have enough samples
        while len(self.signal_buffer) < required_samples:
            # Generate 1 frame at a time to append to stream
            new_data = self.pal_gen.generate_signals(fs=sample_rate, num_of_frames=1)
            self.signal_buffer = np.concatenate((self.signal_buffer, new_data))
            
        # Extract the exact chunk needed
        chunk = self.signal_buffer[:required_samples]
        self.signal_buffer = self.signal_buffer[required_samples:]
        
        # Generate a signal object with given parameters. 
        # We pass the pre-generated data so Signal doesn't generate it again.
        signal = Signal(data=chunk, sample_rate=sample_rate, carrier_frequency=self.carrier_frequency, timestamp=timestamp, modulation=None, standard='PAL', duration=duration)
        self.signals.append((signal, timestamp))
        # self.timestamps.append(timestamp)   
        return signal
