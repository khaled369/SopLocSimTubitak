import numpy as np  
from experiment.experiment import Experiment
from experiment.dataset_builder import DatasetBuilder
from core.transmitter import Transmitter
from core.receiver import Receiver
from core.channel import Channel
from core.clock import Clock
from core.position import Position

import argparse
import logging
import sys
import os
import json



def load_config(path):
    """
    Load JSON or YAML config file. Returns a dict. If path is None return empty dict.
    """
    if path is None:
        return {}
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Config file not found: {path}")
    ext = os.path.splitext(path)[1].lower()
    if ext in (".yaml", ".yml"):
        
        try:
            import yaml
        except Exception as e:
            raise RuntimeError("PyYAML is required to read YAML config files") from e
        with open(path, "r") as f:
            return yaml.safe_load(f) or {}
    else:
        with open(path, "r") as f:
            return json.load(f) or {}

def _make_clock_from_cfg(cfg, rng=None):
    """
    Create a Clock from explicit values or normally distributed offset/drift.
    """
    cfg = cfg or {}
    rng = rng or np.random.default_rng()
    if "offset" in cfg or "skew" in cfg:
        return Clock(offset=float(cfg.get("offset", 0.0)), skew=float(cfg.get("skew", 1.0)))
    return Clock(
        offset=float(rng.normal(0.0, float(cfg.get("offset_std", 0.0)))),
        skew=1.0 + float(rng.normal(0.0, float(cfg.get("drift_std", 0.0)))),
    )

def  build_components(args, config):
    """
    Instantiate default components. Supports multiple transmitters and receivers.
    Returns: dataset_builder, transmitters(list), receivers(list), channel, clock
    """
    """
    Instantiate default components. Supports multiple transmitters and receivers.
    Each transmitter/receiver gets its own Clock created from config.

    Returns: dataset_builder, transmitters(list), receivers(list), channel, clock_lists (tx_clocks, rx_clocks)
    """
    num_tx = max(1, int(config.get("transmitters", getattr(args, "transmitters", 1))))
    num_rx = max(1, int(config.get("receivers", getattr(args, "receivers", 1))))
    
    simulation_cfg = config.get("simulation", {}) or {}
    signal_duration = simulation_cfg.get("signal_duration", 0.01)
    simulation_duration = simulation_cfg.get("simulation_duration", 1.0)
    
    # clock config layout:
    # config['clock']['default'] -> default clock params
    # config['clock']['transmitters'] -> list of dicts per-transmitter (overrides defaults)
    # config['clock']['receivers'] -> list of dicts per-receiver
    clock_cfg = config.get("clock", {}) or {}
    tx_clock_cfgs = clock_cfg.get("transmitters", []) or []
    rx_clock_cfgs = clock_cfg.get("receivers", []) or []
    default_cfg = clock_cfg.get("default", {})
    rng = np.random.default_rng((config.get("dataset", {}) or {}).get("seed"))

    position_cfg = config.get("position", {}) or {}
    tx_positions = position_cfg.get("transmitters", []) or []
    rx_positions = position_cfg.get("receivers", []) or []  
    
    velocity_cgf = config.get("velocity", {}) or {}
    tx_velocity = velocity_cgf.get("transmitters", []) or []
    rx_velocity = velocity_cgf.get("receivers", []) or []

    carriers_cfg = config.get("carrier", {}) or {}
    carrier_frequencies = carriers_cfg.get("frequencies", []) or []
    carrier_powers = carriers_cfg.get("powers", []) or []

    transmission_cfg = config.get("transmission", {}) or {}
    default_transmission = transmission_cfg.get("default", "PAL")
    tx_transmissions = transmission_cfg.get("transmitters", []) or []
    pal_cfg = transmission_cfg.get("pal", {}) or {}
    dab_cfg = transmission_cfg.get("dab", {}) or {}
    dab_plus_cfg = transmission_cfg.get("dab_plus", {}) or {}
    fm_cfg = transmission_cfg.get("fm", {}) or {}

    transmitters = []
    # tx_clocks = []
    for i in range(num_tx):
        cfg_i = tx_clock_cfgs[i] if i < len(tx_clock_cfgs) else default_cfg
        clk = _make_clock_from_cfg(cfg_i, rng)
        
        # Correctly initialize Position with both coordinates and velocity
        pos_val = tx_positions[i] if i < len(tx_positions) else [0, 0, 0]
        vel_val = tx_velocity[i] if i < len(tx_velocity) else [0, 0, 0]
        pos_obj = Position(np.array(pos_val), np.array(vel_val))
        transmission_type = tx_transmissions[i] if i < len(tx_transmissions) else default_transmission
        type_cfg = {
            "PAL": pal_cfg,
            "DAB": dab_cfg,
            "DAB+": dab_plus_cfg,
            "FM": fm_cfg,
        }.get(str(transmission_type).upper(), {})
        
        t = Transmitter(id=i,
                        position=pos_obj,
                        clock=clk,
                        carrier_frequency=float(carrier_frequencies[i]) if i < len(carrier_frequencies) else None,
                        power=carrier_powers[i] if i < len(carrier_powers) else None,
                        transmission_type=transmission_type,
                        transmission_config=type_cfg)
        transmitters.append(t)
        # tx_clocks.append(clk)

    receivers = []
    rx_clocks = []
    for i in range(num_rx):
        cfg_i = rx_clock_cfgs[i] if i < len(rx_clock_cfgs) else default_cfg
        clk = _make_clock_from_cfg(cfg_i, rng)
        
        pos_val = rx_positions[i] if i < len(rx_positions) else [0, 0, 0]
        vel_val = rx_velocity[i] if i < len(rx_velocity) else [0, 0, 0]
        pos_obj = Position(np.array(pos_val), np.array(vel_val))
        
        r = Receiver(id=i, position=pos_obj, clock=clk)
        receivers.append(r)
        rx_clocks.append(clk)

    channel = Channel(**(config.get("channel", {}) or {}))
    clock = None  # legacy single clock removed in favor of per-device clocks

    dataset_builder = DatasetBuilder()
    return dataset_builder, np.array(transmitters, dtype=object), np.array(receivers, dtype=object), channel, np.array(rx_clocks)

    # num_tx = max(1, int(getattr(args, "transmitters", 1)))
    # num_rx = max(1, int(getattr(args, "receivers", 1)))

    
    # transmitters = np.array([Transmitter() for _ in range(num_tx)])
    # receivers = [Receiver() for _ in range(num_rx)]
    # channel = Channel()
    # clock = Clock()
    # experiment = Experiment()
    # dataset_builder = DatasetBuilder()
    # return dataset_builder, transmitters, receivers, channel, clock

def main():
    parser = argparse.ArgumentParser(description="Run localization experiment")
    parser.add_argument("-c", "--config", help="Path to experiment config file", default=None)
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable debug logging")
    parser.add_argument("-T", "--transmitters", type=int, default=1, help="Number of transmitters to create")
    parser.add_argument("-R", "--receivers", type=int, default=1, help="Number of receivers to create")

    parser.set_defaults(config='config.yaml')
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s: %(message)s",
    )
    logger = logging.getLogger(__name__)
    # logger.info("Starting experiment (tx=%d rx=%d)", args.transmitters, args.receivers)

    # dataset_builder, transmitters, receivers, channel, clock = build_components(args)

    try:
        config = load_config(args.config)
        logger.info("Loaded config: %s", args.config if args.config else "none")
    except Exception as e:
        logger.exception("Failed to load config: %s", e)
        sys.exit(1)

    effective_tx = int(config.get("transmitters", args.transmitters))
    effective_rx = int(config.get("receivers", args.receivers))

    logger.info("Starting experiment (tx=%d rx=%d)", effective_tx, effective_rx)

    dataset_builder, transmitters, receivers, channel, rx_clocks= build_components(args, config)

    # exp = None
    # Try several reasonable Experiment constructor signatures to be compatible with different implementations.
    # 1) named plural args
    # try:
    exp = Experiment(
            transmitters=transmitters,
            receivers=receivers,
            channel=channel,
            clocks=rx_clocks,
            config=config
        )
    logger.debug("Constructed Experiment with transmitters/receivers lists (named plural args).")
    # except TypeError:
    # logger.debug("Failed to construct Experiment: %s", e)
    # exit(1)

    dataset_builder.set_experiments([exp])
    dataset = dataset_builder.build(run_experiments=True)
    
    

    logger.info("Experiment finished successfully")

if __name__ == "__main__":
    main()
# ...existing code...
