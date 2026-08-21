Classes

1. Signal

Attributes: data, timestamp, frequency, modulation, duration
Methods: filter(), resample(), apply_channel(channel), visualize()
Purpose: Represents a signal and provides tools for processing and analysis.


2. Transmitter

Attributes: id, position, clock, signal
Methods: generate_signal(), transmit()
Purpose: Models a transmitting device with a signal and clock.


3. Receiver

Attributes: id, position, clock, received_signal
Methods: receive(signal, channel), timestamp_signal()
Purpose: Models a receiving device with its own clock and signal reception logic.


4. Clock

Attributes: offset, skew, reference_time
Methods: get_local_time(global_time), synchronize(reference_clock)
Purpose: Represents the internal clock of a device, including offset and skew.


5. Position

Attributes: x, y, z (or lat, lon, alt)
Methods: distance_to(other), as_vector()
Purpose: Encapsulates spatial information and geometric operations.


6. Channel

Attributes: path_loss, fading, noise, delay
Methods: apply(signal, tx_position, rx_position)
Purpose: Models the wireless channel between transmitter and receiver.


7. Experiment

Attributes: transmitters, receivers, channels, metadata
Methods: run(), log_results(), analyze()
Purpose: Coordinates the simulation or collection of signal data across devices.


8. DatasetBuilder

Attributes: experiments, output_path, format
Methods: build(), save(), load()
Purpose: Aggregates and stores data from experiments in a structured format.


🔄 Object Interactions

Transmitter generates and sends a Signal.
Channel modifies the signal based on environmental effects.
Receiver receives the signal and timestamps it using its Clock.
Experiment orchestrates the interactions and logs the results.
DatasetBuilder compiles the data into a usable dataset.
For simplicity, the dataset is fully prepared then written to the file(s), which consumes RAM quickly. Thus, enhancement is needed.


🧪 Optional Enhancements

Logging: Add a Logger class for tracking events and debugging.
Visualization: Add a Visualizer class for plotting signal paths, positions, and timing.
Configuration: Use a ConfigManager to load parameters from YAML/JSON files.

signal_dataset/
|-- core/
|   |-- signal.py                # Signal class
|   |-- clock.py                 # Clock class
|   |-- position.py              # Position class
|   |-- channel.py               # Channel class
|   |-- transmitter.py           # Transmitter class
|   |-- receiver.py              # Receiver class
|-- experiment/
|   |-- experiment.py        # Experiment class
|   |-- dataset_builder.py   # DatasetBuilder class
|--utils/
|   |-- visualization.py          # Optional: plotting tools
|   |-- logger.py                 # Optional: logging utilities
|
|-- main.py                     # Entry point to run experiments

To do: 
-1. dataset of full scenario given the speed, the position, and the simulation duration. Work in done in DatasetBuilder or Experiment.
0. Unique clocks
0.1. Trim the generated signals to match the signal_duration exactly and update the timestamps accordingly
1. Unique channel between every Tx and Rx
2. include in config file: simulation time duration, entry time durations
3. Hybrid transmission types


Included simulation effects:
0. Ideal coherent receiver: phase offset due to propagation is included but frequency up/down conversion is not included.
1. Clock mismatch between receivers.
2. PAL signal generation from parameters
3. Same transmission type from multiple transmitters.
4. DAB Mode-I-like complex-baseband OFDM generation (QPSK, 2.048 MHz).
5. DAB+ Mode-I-like complex-baseband OFDM generation (QPSK, 2.048 MHz).
6. Complex-baseband wideband FM generation.

## Transmission types

`PAL` is the default transmission type.  Select a type per transmitter in
`config.yaml`:

```yaml
transmission:
  default: PAL
  transmitters: [PAL, DAB, DAB+]
  pal:
    seed: 41
  dab:
    seed: 42
  dab_plus:
    seed: 43
  fm:
    sample_rate: 228000
    frequency_deviation: 75000
    stereo: true
    preemphasis_us: 50
    pilot_amplitude: 0.1
```

The DAB generator implements Mode-I timing (96 ms frames, a 2,656-sample null
symbol, 2,048-point OFDM, 1,536 active carriers, a 504-sample guard interval,
frequency interleaving, and differential QPSK). It is suitable for
propagation, timing, and Doppler simulation. The ETSI phase-reference symbol,
FIC/MSC framing, coding, and audio payload remain to be implemented before it
can be used for interoperability or conformance testing.

DAB+ uses the same Mode-I RF waveform as DAB, but is recorded as a separate
`DAB+` signal type with an independent payload sequence. It does not yet
encode HE-AAC v2 programme audio or construct a complete DAB+ multiplex.

PAL produces a 625-line, 25 fps composite-colour baseband waveform at
13.5 MHz. It includes horizontal sync, blanking, colour burst, and PAL's
line-by-line V-axis phase reversal; its active video is random RGB data. Each
field includes 2.5 H pre-equalization, 2.5 H serrated broad sync, and 2.5 H
post-equalization; the second field starts at 312.5 H for 2:1 interlace.

FM produces a continuous stereo broadcast multiplex: random L/R programme
audio is low-pass filtered and pre-emphasized, then combined as L+R, a 19 kHz
pilot, and DSB-SC L-R at 38 kHz before 75 kHz-deviation complex FM modulation.

Excluded simulation effects:
1. Sample drop at receivers.
2. Signal loading from extra file
3. carrier frequency offset
4. Unique Tx clocks
