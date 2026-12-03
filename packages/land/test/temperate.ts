/**
 * A temperate land for the tests: a few biomes from the snow line down to meadows, the common landforms, and kinds of
 * country with each of the big shapes (downs' swells, mesas, volcanic country). Modelled on MasterWorld's classic
 * setting, smaller.
 */
import type { HydroOptions, LandShape } from '../src';

export const TEMPERATE: LandShape = {
  continentSpacing: 900_000,
  landFraction: 0.45,
  seaDepth: 3_500,
  mountainHeight: 3_600,
  rangeSpacing: 70_000,
  drama: 0.75,
  baseTemperature: 11,
  northCooling: 0.012,
  islands: { cell: 5_000, chance: 0.4, radius: [600, 1_400], off: 2_500 },
  biomes: [
    { id: 'alpine', temperature: [-40, 2], moisture: [0, 1], elevation: [1_800, 9_000] },
    { id: 'taiga', temperature: [-2, 5], moisture: [0.35, 1], landforms: { perKm2: 42, relief: 8, mix: { knoll: 3, tor: 2, dell: 2, gully: 3, ridge: 2, boulders: 2 } } },
    { id: 'steppe', temperature: [-2, 14], moisture: [0, 0.35], landforms: { perKm2: 38, relief: 6, mix: { knoll: 3, dell: 2, gully: 3, scarp: 2 } } },
    { id: 'meadow', temperature: [5, 16], moisture: [0.35, 0.6], landforms: { perKm2: 46, relief: 7, mix: { knoll: 4, dell: 3, gully: 2, scarp: 1, tor: 1 } } },
    { id: 'forest', temperature: [5, 16], moisture: [0.6, 1], landforms: { perKm2: 46, relief: 9, mix: { knoll: 3, dell: 3, gully: 3, ridge: 1, boulders: 2 } } },
    { id: 'heath', temperature: [14, 22], moisture: [0.2, 0.5], landforms: { perKm2: 44, relief: 7, mix: { knoll: 3, tor: 3, dell: 2, boulders: 2 } } },
  ],
  landforms: [
    { id: 'knoll', shape: 'knoll', size: [80, 260], height: [5, 16] },
    { id: 'tor', shape: 'tor', size: [80, 220], height: [10, 26], rock: 1 },
    { id: 'dell', shape: 'dell', size: [50, 160], height: [3, 8], pond: 0.35 },
    { id: 'gully', shape: 'gully', size: [150, 400], width: [20, 45], height: [3, 9], rock: 0.2 },
    { id: 'ridge', shape: 'ridge', size: [220, 500], width: [60, 120], height: [10, 26], rock: 0.4 },
    { id: 'scarp', shape: 'scarp', size: [160, 450], width: [14, 30], height: [5, 14], rock: 0.5 },
    { id: 'boulders', shape: 'boulders', size: [30, 90], height: [0, 0], rock: 1 },
    { id: 'cinderCone', shape: 'cone', size: [90, 240], height: [28, 70], rock: 0.5 },
  ],
  kinds: [
    { id: 'open', share: 0.5 },
    { id: 'downs', share: 0.15, swell: { height: 38, size: 1_300 }, bare: 0.99 },
    { id: 'mesa', share: 0.3, mesa: { height: [40, 200], cover: 0.42, size: 2_400, steep: [4.5, 6.5], passes: 0.2, climbable: 0.3, tiers: 2 } },
    { id: 'volcanic', share: 0.05, swell: { height: 30, size: 700 }, bare: 0.93, landforms: { perKm2: 58, relief: 7, mix: { cinderCone: 4, boulders: 4, knoll: 1 } } },
  ],
};

/** Small drainage tiles, as MasterWorld's tests use: a 192 km tile instead of 1024 km (fast to trace). */
export const SMALL: HydroOptions = { cell: 2_000, core: 96, margin: 32, minArea: 120 };
