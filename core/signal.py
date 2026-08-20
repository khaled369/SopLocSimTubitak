
import numpy as np  
from transmissionTypes.pal import PalSignalGenerator
from core.channel import Channel
import core.position
import base64
import json


class Signal:
    """
    A class representing a signal with associated metadata.
    Attributes: data, timestamp, frequency, modulation, duration
    Methods: filter(), resample(), apply_channel(channel), visualize()
    Purpose: Represents a signal and provides tools for processing and analysis.
    """
    def __init__(self, data=None, sample_rate=None, carrier_frequency=None, timestamp=None, modulation=None, standard=None, duration=0.1):
        self.data = data
        self.timestamp = timestamp
        self.sample_rate = sample_rate
        self.carrier_frequency = carrier_frequency
        self.modulation = modulation
        self.standard = standard
        self.duration = duration
        self.num_of_frames = int(self.duration *PalSignalGenerator.FPS_I)  # Assuming 50 fps for video signals

        if data is None and (standard == "PAL" or standard is None): # Generate PAL signal if standard is PAL
            if self.sample_rate is None:
                self.sample_rate = PalSignalGenerator.SAMP_RATE #13.5e6  Default PAL sample rate
            self.palSignalGenerator = PalSignalGenerator()
            self.data = self.palSignalGenerator.generate_signals(fs=self.sample_rate, num_of_frames=self.num_of_frames, include_chroma=False, save_sig=False)


    def apply_channel(self, channel:Channel, tx_position:core.position.Position, rx_position, tx_id=None, rx_id=None):
        self.data= channel.apply(self.data, self.carrier_frequency, tx_position=tx_position, rx_position=rx_position, sample_rate=self.sample_rate, tx_id=tx_id, rx_id=rx_id)

    def visualize(self):
        """
        Plot the real part of self.data versus time.
        Time axis starts at self.timestamp (or 0.0 if None) and increments by 1/self.sample_rate.
        """
        if self.data is None:
            raise ValueError("No data to visualize")
        import matplotlib.pyplot as plt
        data = np.asarray(self.data)
        n = data.size
        if n == 0:
            raise ValueError("Data array is empty")
        if self.sample_rate is None or self.sample_rate <= 0:
            raise ValueError("sample_rate must be a positive number")

        t0 = 0.0 if self.timestamp is None else float(self.timestamp)
        dt = 1.0 / float(self.sample_rate)
        time = t0 + np.arange(n) * dt

        plt.figure()
        plt.plot(time, np.real(data), linewidth=1)
        plt.xlabel("Time (s)")
        plt.ylabel("Real part")
        plt.title("Signal (real part)")
        plt.grid(True)
        plt.tight_layout()
        plt.show()


    def to_dict(self):
        """Convert Signal object to dictionary for JSON serialization."""
        return {
            'data': base64.b64encode(self.data.tobytes()).decode('utf-8') if self.data is not None else None,
            'data_dtype': str(self.data.dtype) if self.data is not None else None,
            'data_shape': self.data.shape if self.data is not None else None,
            'timestamp': self.timestamp,
            'carrier_frequency': self.carrier_frequency,
            'modulation': self.modulation,
            'standard': self.standard,
            'sample_rate': self.sample_rate,
            'duration': self.duration
        }

    @classmethod
    def from_dict(cls, d):
        """Create Signal object from dictionary."""
        # Supply an empty array so deserialization does not trigger implicit
        # PAL waveform generation before restoring the serialized samples.
        signal = cls(data=np.empty(0), sample_rate=d.get('sample_rate'),
                     carrier_frequency=d.get('carrier_frequency'),
                     timestamp=d.get('timestamp'), modulation=d.get('modulation'),
                     standard=d.get('standard'), duration=d.get('duration', 0.1))
        if d.get('data') is not None:
            data_bytes = base64.b64decode(d['data'])
            signal.data = np.frombuffer(data_bytes, dtype=np.dtype(d['data_dtype']))
            if d.get('data_shape'):
                signal.data = signal.data.reshape(d['data_shape'])
        signal.timestamp = d.get('timestamp')
        signal.carrier_frequency = d.get('carrier_frequency')
        signal.modulation = d.get('modulation')
        signal.standard = d.get('standard')
        signal.sample_rate = d.get('sample_rate')
        signal.duration = d.get('duration')
        return signal

    def to_json(self):
        """Convert Signal object to JSON string."""
        return json.dumps(self.to_dict())

    @classmethod
    def from_json(cls, json_str):
        """Create Signal object from JSON string."""
        return cls.from_dict(json.loads(json_str))
