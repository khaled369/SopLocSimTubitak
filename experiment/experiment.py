from core.transmitter import Transmitter
from core.receiver import Receiver  
from core.channel import Channel
from core.clock import Clock
from core.signal import Signal
import math

class Experiment:
    """
    A class to run communication experiments between transmitters and receivers through a channel.
    Attributes: transmitters, receivers, channel, metadata
    Methods: run(), 
    Purpose:  Coordinates the simulation or collection of signal data across devices.
    """
    def __init__(self, transmitters: Transmitter = None, receivers: Receiver = None, channel: Channel = None, clocks: Clock=None, config=None):
        self.transmitters = transmitters
        self.receivers = receivers
        self.channel = channel
        self.clocks = clocks
        self.config = config
        self.signal_duration = float(config.get("simulation", {}).get("signal_duration", 0.1) if config else 0.1)
        self.simuation_duration = float(config.get("simulation", {}).get("simulation_duration", 1.0) if config else 1.0)
        self.num_entries = math.ceil(self.simuation_duration / self.signal_duration) 

    def run(self):
        # We need to store more details about each received/transmitted signal and its timestamp, the position, the clock and anything else that can be useful for later analysis
        for iteration in range(self.num_entries):
            # current_time is the actual simulation time
            current_time = iteration * self.signal_duration

            # Update positions of all moving objects for this time step
            for tx in self.transmitters:
                # Update transmitter position to current simulation time
                tx.position.update(delta_t=None, new_timestamp=current_time)
                
                signal = tx.generate_signal(frequency=2.4e9, modulation="PAL", timestamp=current_time, config=self.config) 
                
                for rx in self.receivers:
                    # Receiver position update is handled inside rx.receive
                    rx.receive(signal, self.channel, tx)
        
    # collect and return structured results
    # for large datasets, consider writing to file incrementally
    # to avoid high memory usage

                # store detailed results
                # for rx_signal, timestamp in rx.received_signals:
                    rx_signal, timestamp = rx.received_signals[-1]  # get the last received signal
                    yield {
                        "iteration": iteration,
                        "simulation_time": current_time,
                        "transmitter_id": tx.id,
                        "receiver_id": rx.id,
                        "transmitted_signal": signal.to_dict(),
                        "received_signal": rx_signal.to_dict(),
                        "reception_timestamp": timestamp,
                        "transmitter_position": tx.position.to_dict(),
                        "receiver_position": rx.position.to_dict(),
                        "transmitter_clock": tx.clock.to_dict(),
                        "receiver_clock": rx.clock.to_dict(),
                        "modulation": signal.modulation,
                        "standard": signal.standard,
                        "carrier_frequency": signal.carrier_frequency
                    }
