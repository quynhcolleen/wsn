"""First-order radio energy costs in joules for packet bits and distances in meters."""

from math import sqrt
from pathlib import Path

from .config import load_config


E_ELEC = 5e-8      # J/bit
EPS_FS = 1e-11     # J/(bit m²)
EPS_MP = 1.3e-15   # J/(bit m⁴)


def d0(*, eps_fs: float = EPS_FS, eps_mp: float = EPS_MP) -> float:
    """Return the distance in meters at which both propagation models agree."""
    return sqrt(eps_fs / eps_mp)


def e_rx(k: int, *, e_elec: float = E_ELEC) -> float:
    """Energy in joules to receive k bits."""
    return k * e_elec


def e_tx(
    k: int,
    d: float,
    *,
    e_elec: float = E_ELEC,
    eps_fs: float = EPS_FS,
    eps_mp: float = EPS_MP,
) -> float:
    """Energy in joules to transmit k bits over d meters."""
    if d < d0(eps_fs=eps_fs, eps_mp=eps_mp):
        amplifier = eps_fs * d**2
    else:
        amplifier = eps_mp * d**4
    return k * (e_elec + amplifier)


def main() -> None:
    config = load_config(Path(__file__).resolve().parents[1] / "configs" / "base.yaml")
    radio = config["radio"]
    crossover = d0(eps_fs=radio["eps_fs"], eps_mp=radio["eps_mp"])
    print(f"Packet size: {config['packet_bits']} bits")
    print("Distance (m)    E_Tx (µJ)")
    for distance in sorted({0, 30, crossover, 100}):
        joules = e_tx(config["packet_bits"], distance, **radio)
        print(f"{distance:12.3f} {joules * 1e6:12.3f}")


if __name__ == "__main__":
    main()
