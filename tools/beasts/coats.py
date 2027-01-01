"""The looks of one kind of animal: what differs between individuals, as data the skin is painted from.

All coats share the mesh, the scales and the folds, and so the normal and ORM maps: another individual costs only
its colour map. Colours are linear.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Coat:
    flank: tuple = (0.185, 0.148, 0.058)
    back: tuple = (0.052, 0.046, 0.028)
    belly: tuple = (0.430, 0.345, 0.200)
    drift: tuple = (0.150, 0.082, 0.032)  # the warmer clouds low on the sides
    face: tuple = (0.175, 0.138, 0.055)
    band: tuple = (0.026, 0.023, 0.017)
    rim: tuple = (0.270, 0.205, 0.080)
    bands: float = 1.0  # how dark the saddles are; 0: none
    spacing: float = 1.0  # of the saddles
    broken: float = 0.0  # 0 whole saddles .. 1 broken up into blotches
    casque: tuple = (0.470, 0.120, 0.018)
    casque_amount: float = 0.88
    pouch: tuple = (0.400, 0.075, 0.038)
    plate_tip: tuple = (0.240, 0.110, 0.042)
    big_scale: tuple = (0.270, 0.215, 0.105)
    algae: float = 1.0
    wallow: float = 0.0  # metres up to which it has lain in mud
    scars: int = 0  # old claw marks
    life: int = 0  # shifts every pattern, so that no two have the same saddles


COATS = {
    "bull": Coat(),
    "cow": Coat(flank=(0.165, 0.112, 0.058), back=(0.058, 0.042, 0.028), belly=(0.400, 0.300, 0.190), drift=(0.120, 0.058, 0.030), face=(0.150, 0.105, 0.055),
                band=(0.034, 0.024, 0.017), rim=(0.240, 0.165, 0.085), bands=0.80, spacing=0.74, casque=(0.215, 0.100, 0.040), casque_amount=0.75,
                pouch=(0.245, 0.120, 0.075), plate_tip=(0.150, 0.088, 0.045), algae=0.7, life=101),
    "old": Coat(flank=(0.125, 0.118, 0.082), back=(0.050, 0.050, 0.040), belly=(0.330, 0.295, 0.215), drift=(0.085, 0.070, 0.048), face=(0.130, 0.120, 0.082),
                band=(0.040, 0.038, 0.030), rim=(0.190, 0.170, 0.110), bands=0.55, spacing=1.12, casque=(0.300, 0.072, 0.022), casque_amount=0.80,
                pouch=(0.270, 0.062, 0.040), plate_tip=(0.130, 0.090, 0.055), algae=1.7, scars=11, life=202),
    "russet": Coat(flank=(0.235, 0.105, 0.036), back=(0.070, 0.034, 0.018), belly=(0.470, 0.330, 0.180), drift=(0.190, 0.060, 0.020), face=(0.200, 0.095, 0.036),
                   band=(0.028, 0.017, 0.012), rim=(0.330, 0.190, 0.070), spacing=0.90, broken=0.55, casque=(0.500, 0.200, 0.020), pouch=(0.420, 0.130, 0.030),
                   plate_tip=(0.300, 0.150, 0.045), big_scale=(0.340, 0.215, 0.100), algae=0.5, life=303),
    "wallower": Coat(flank=(0.170, 0.138, 0.064), bands=0.9, spacing=1.05, broken=0.25, casque=(0.380, 0.100, 0.022), algae=0.6, wallow=1.62, scars=3, life=404),
    "calf": Coat(flank=(0.225, 0.190, 0.080), back=(0.085, 0.072, 0.036), belly=(0.480, 0.400, 0.240), drift=(0.190, 0.130, 0.055), face=(0.215, 0.180, 0.080),
                 band=(0.036, 0.030, 0.018), rim=(0.360, 0.300, 0.130), bands=1.0, spacing=0.62, broken=0.85, casque=(0.260, 0.150, 0.050), casque_amount=0.55,
                 pouch=(0.300, 0.190, 0.110), plate_tip=(0.200, 0.140, 0.065), algae=0.15, life=505),
}
