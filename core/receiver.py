from core.position import Position
from core.clock import Clock
from core.signal import Signal
from core.channel import Channel
from core.transmitter import Transmitter
import copy
class Receiver:
    """
    A class representing a receiver device.
    Attributes: id, position, clock, received_signal
    Methods: receive(signal, channel), timestamp_signal()
    Purpose: Models a receiving device with its own clock and signal reception logic.
    """
    def __init__(self, id, position: Position, clock:Clock):
        self.id = id
        self.position = position
        self.clock = clock
        self.received_signals = []

    def receive(self, signal:Signal, channel:Channel, transmitter: Transmitter):

        # Update the position of the receiver. The position is updated based on the absolute time.
        self.position.update(delta_t=None, new_timestamp=signal.timestamp)

        # make a copy of the signal to avoid modifying the original
        # rx_signal=copy.deepcopy(signal)
        rx_signal = Signal(data=signal.data.view(), sample_rate=signal.sample_rate,
                           carrier_frequency=signal.carrier_frequency,
                           timestamp=signal.timestamp,
                           modulation=signal.modulation,
                           standard=signal.standard)

        # Receive the signal through the channel
        rx_signal.apply_channel(channel, transmitter.position, self.position, tx_id=transmitter.id, rx_id=self.id)

        # Timestamp the received signal using the receiver's clock
        arrival_time = signal.timestamp + channel.propagation_delay(
            transmitter.position, self.position)
        rx_signal.timestamp = arrival_time
        timestamp = self.clock.get_local_time(arrival_time)

        # Store the received signal and its timestamp
        # Overwrite the list to prevent memory accumulation
        self.received_signals = [(rx_signal, timestamp)]
