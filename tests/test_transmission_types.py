import unittest

import numpy as np

from core.channel import Channel
from core.clock import Clock
from core.position import Position
from core.receiver import Receiver
from core.signal import Signal
from core.transmitter import Transmitter
from experiment.experiment import Experiment
from transmissionTypes.dab import DabSignalGenerator


class TransmissionTypeTests(unittest.TestCase):
    def test_pal_retains_exact_requested_duration(self):
        transmitter = Transmitter(0, Position([0, 0, 0]), Clock(), transmission_type="PAL")
        signal = transmitter.generate_signal(
            timestamp=0.0, config={"simulation": {"signal_duration": 1e-6}},
        )
        self.assertEqual(signal.standard, "PAL")
        self.assertEqual(len(signal.data), int(1e-6 * signal.sample_rate))

    def test_fm_dab_and_dab_plus_are_complex_and_serializable(self):
        cases = (
            ("FM", {"sample_rate": 80_000, "audio_frequency": 1_000,
                    "frequency_deviation": 10_000}),
            ("DAB", {"seed": 7}),
            ("DAB+", {"seed": 8}),
        )
        for standard, config in cases:
            with self.subTest(standard=standard):
                transmitter = Transmitter(
                    0, Position([0, 0, 0]), Clock(), carrier_frequency=100e6,
                    transmission_type=standard, transmission_config=config,
                )
                signal = transmitter.generate_signal(
                    timestamp=0.0, config={"simulation": {"signal_duration": 0.002}},
                )
                self.assertEqual(signal.standard, standard)
                self.assertTrue(np.iscomplexobj(signal.data))
                self.assertEqual(len(signal.data), round(0.002 * signal.sample_rate))

                restored = Signal.from_dict(signal.to_dict())
                self.assertEqual(restored.standard, standard)
                self.assertEqual(restored.sample_rate, signal.sample_rate)
                self.assertTrue(np.array_equal(restored.data, signal.data))

    def test_dab_mode_i_frame_structure(self):
        frame = DabSignalGenerator(seed=1).generate_frame()
        self.assertEqual(len(frame), DabSignalGenerator.FRAME_SAMPLES)
        self.assertTrue(np.all(frame[:DabSignalGenerator.NULL_SAMPLES] == 0))
        self.assertEqual(
            DabSignalGenerator.FRAME_SAMPLES,
            DabSignalGenerator.NULL_SAMPLES
            + DabSignalGenerator.SYMBOLS_PER_FRAME * DabSignalGenerator.SYMBOL_SAMPLES,
        )
        carrier_bins = DabSignalGenerator._mode_i_carrier_bins()
        self.assertEqual(len(carrier_bins), DabSignalGenerator.ACTIVE_CARRIERS)
        self.assertEqual(len(set(carrier_bins.tolist())), DabSignalGenerator.ACTIVE_CARRIERS)
        self.assertNotIn(0, carrier_bins)

    def test_receiver_timestamp_includes_propagation_and_channel_delay(self):
        transmitter = Transmitter(
            0, Position([0, 0, 0]), Clock(), transmission_type="FM",
            transmission_config={"sample_rate": 80_000, "frequency_deviation": 10_000},
        )
        receiver = Receiver(0, Position([300, 0, 0]), Clock())
        channel = Channel(delay=1e-3)
        signal = transmitter.generate_signal(
            timestamp=2.0, config={"simulation": {"signal_duration": 0.001}},
        )

        receiver.receive(signal, channel, transmitter)
        received_signal, local_timestamp = receiver.received_signals[-1]
        self.assertAlmostEqual(local_timestamp, 2.001001, places=12)
        self.assertAlmostEqual(received_signal.timestamp, local_timestamp, places=12)

    def test_mixed_fm_experiment_and_position_round_trip(self):
        transmitter = Transmitter(
            0, Position([0, 0, 0]), Clock(), transmission_type="FM",
            transmission_config={"sample_rate": 80_000, "frequency_deviation": 10_000},
        )
        receiver = Receiver(0, Position([100, 0, 0]), Clock())
        experiment = Experiment(
            [transmitter], [receiver], Channel(),
            config={"simulation": {"signal_duration": 0.001, "simulation_duration": 0.002}},
        )
        records = list(experiment.run())
        self.assertEqual(len(records), 2)
        self.assertTrue(all(record["standard"] == "FM" for record in records))

        position = Position([1, 2, 3], [4, 5, 6])
        self.assertEqual(Position.from_dict(position.to_dict()).to_dict(), position.to_dict())


if __name__ == "__main__":
    unittest.main()
