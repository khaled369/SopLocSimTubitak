import numpy as np
# import core.signal
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from core.signal import Signal
import copy
class Channel:
    """
    A class representing a communication channel.
    Attributes: path_loss, fading, noise, delay
    Methods: apply(signal_data): Applies channel effects to signal data. Returns modified signal data: core.Signal, original signal:core.Signal.
    Purpose: Models the wireless channel between transmitter and receiver.
    """
    def __init__(self, path_loss=1.0, noise_level=0.0, delay=0.0, fading_scale=0.0):
        self.path_loss = float(path_loss)
        self.noise_level = float(noise_level)
        self.delay = float(delay)
        self.fading_scale = float(fading_scale)
        # Store state per (tx_id, rx_id)
        # Each state: {'tx_buffer': np.ndarray, 'tx_buffer_start_time': float}
        self.states = {}

    def _get_complex_data(self, data):
        """Convert interleaved IQ or real data to complex numpy array."""
        arr = np.asarray(data)
        # Signal samples are either real-valued (PAL) or a native complex
        # array (DAB).  Length alone is not enough to identify interleaved IQ.
        return arr.astype(complex), False

    def _get_interleaved_data(self, complex_arr):
        """Convert complex array back to interleaved IQ [I0, Q0, ...]"""
        res = np.empty(len(complex_arr) * 2, dtype=float)
        res[0::2] = complex_arr.real
        res[1::2] = complex_arr.imag
        return res

    def propagation_delay(self, tx_position, rx_position, delay=None):
        """Return geometric propagation delay plus an optional channel delay."""
        if tx_position is None or rx_position is None:
            raise ValueError("tx_position and rx_position are required")
        extra_delay = self.delay if delay is None else float(delay)
        return tx_position.distance_to(rx_position) / 3e8 + extra_delay

    def apply(self, signal, carrier_frequency=0, sample_rate=1e6, delay=None, 
              per_sample_fading=False, tx_position=None, rx_position=None, 
              tx_id=0, rx_id=1):
        """
        Apply channel effects with Doppler and continuous motion.
        Uses a buffer to ensure no gaps between chunks.
        """
        # 1. Identify simulation time and context
        current_time = tx_position.timestamp if tx_position else 0.0
        tx_complex, is_interleaved = self._get_complex_data(signal)
        n_samples = len(tx_complex)
        dt = 1.0 / sample_rate
        
        pair_id = (tx_id, rx_id)
        if pair_id not in self.states:
            # First time: initialize with a small amount of silence if delay is expected
            self.states[pair_id] = {
                'tx_buffer': np.array([], dtype=complex),
                'tx_buffer_start_time': current_time
            }
        
        state = self.states[pair_id]
        
        # 2. Update transmitter history
        # If there's a jump in simulation time, pad with zeros to maintain continuity
        gap = current_time - (state['tx_buffer_start_time'] + len(state['tx_buffer']) * dt)
        if gap > 1e-9:
            gap_samples = int(round(gap * sample_rate))
            state['tx_buffer'] = np.concatenate((state['tx_buffer'], np.zeros(gap_samples, dtype=complex)))
        
        state['tx_buffer'] = np.concatenate((state['tx_buffer'], tx_complex))
        
        # 3. Calculate per-sample coordinates and delay (Doppler model)
        # Time vector for output samples [current_time, current_time + duration]
        t_out = current_time + np.arange(n_samples) * dt
        
        # Calculate distance at each sample time
        # pos(t) = pos_start + vel * (t - t_start)
        # Receiver position at each t_out
        rx_p = np.array([rx_position.x, rx_position.y, rx_position.z]) if rx_position.z is not None else np.array([rx_position.x, rx_position.y, 0])
        rx_v = np.array([rx_position.velX, rx_position.velY, rx_position.velZ])
        tx_p = np.array([tx_position.x, tx_position.y, tx_position.z]) if tx_position.z is not None else np.array([tx_position.x, tx_position.y, 0])
        tx_v = np.array([tx_position.velX, tx_position.velY, tx_position.velZ])
        
        # Relative velocity and position
        rel_p0 = rx_p - tx_p
        rel_v = rx_v - tx_v
        
        # pos_rel(t) = rel_p0 + rel_v * (t - current_time)
        t_rel = np.arange(n_samples) * dt
        dist_vec = np.sqrt(np.sum((rel_p0[None, :] + rel_v[None, :] * t_rel[:, None])**2, axis=1))
        
        # Propagation delay tau(t) = dist(t) / c
        extra_delay = self.delay if delay is None else float(delay)
        tau_vec = dist_vec / 3e8 + extra_delay
        t_ref = t_out - tau_vec # The time the signal was transmitted
        
        # 4. Resample transmitter buffer
        # Convert absolute time t_ref to indices in tx_buffer
        tx_indices = (t_ref - state['tx_buffer_start_time']) / dt
        
        # Interpolate IQ values
        # tx_indices can be fractional. Use np.interp on real and imag parts.
        src_indices = np.arange(len(state['tx_buffer']))
        rx_real = np.interp(tx_indices, src_indices, state['tx_buffer'].real, left=0.0, right=0.0)
        rx_imag = np.interp(tx_indices, src_indices, state['tx_buffer'].imag, left=0.0, right=0.0)
        rx_data = rx_real + 1j * rx_imag
        
        # 5. Apply propagation phase and Doppler shift
        if carrier_frequency and carrier_frequency > 0:
            # Phase rotation = exp(-j * 2 * pi * fc * tau(t))
            phase_rot = np.exp(-1j * 2.0 * np.pi * float(carrier_frequency) * tau_vec)
            rx_data *= phase_rot
            
        # 6. Apply traditional channel effects (path loss, fading, noise)
        if self.path_loss != 1.0:
            rx_data *= self.path_loss
            
        if self.fading_scale > 0.0:
            if per_sample_fading:
                fading = np.random.rayleigh(self.fading_scale, size=n_samples)
            else:
                fading = float(np.random.rayleigh(self.fading_scale))
            rx_data *= fading
            
        if self.noise_level > 0.0:
            noise = (np.random.normal(0.0, self.noise_level, size=n_samples) + 
                     1j * np.random.normal(0.0, self.noise_level, size=n_samples))
            rx_data += noise
            
        # 7. Cleanup buffer
        # Keep samples that might be needed for the next chunk
        # Minimum time needed is (next_T_start - max_tau). 
        # To be safe, keep at least 1 second or 10x current max delay.
        max_tau = np.max(tau_vec)
        keep_time = t_out[0] - max_tau - 0.1 # 100ms safety margin
        if keep_time > state['tx_buffer_start_time']:
            samples_to_drop = int((keep_time - state['tx_buffer_start_time']) / dt)
            if samples_to_drop > 0:
                state['tx_buffer'] = state['tx_buffer'][samples_to_drop:]
                state['tx_buffer_start_time'] += samples_to_drop * dt

        
        # return self._get_interleaved_data(rx_data)
        return rx_data
