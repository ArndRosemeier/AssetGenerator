/**
 * What a game tells the land: the shape of its world (the skeleton's parameters), its biomes, landforms and kinds of
 * country, as data. A game's own setting extends these types with what else it keeps about them (a biome's plants, a
 * kind's ground) and passes its world as a `LandShape`: the land reads only the fields named here.
 *
 * All lengths in metres. x runs east, z runs south, y is up; the sea surface is y = 0.
 */

/** A biome as the land sees it: where it grows (the skeleton picks it by climate) and its small shapes. */
export interface LandBiome {
  readonly id: string;
  /** Mean annual temperature range in °C where this biome grows. */
  readonly temperature: readonly [number, number];
  /** Moisture range, 0 (desert) to 1 (rainforest). */
  readonly moisture: readonly [number, number];
  /** Optional elevation range in metres above the sea. */
  readonly elevation?: readonly [number, number];
  /** The small shapes of the land here; none if absent. */
  readonly landforms?: LandformMix;
}

/**
 * The shapes a landform can take: each is a rule in landforms.ts that bends the height field over 30-500 m. Round
 * ones: knoll, tor (a knoll with rock breaking through its crown), dell, sinkhole, cone (a cinder cone: steep sides to a
 * rim round a crater). Long ones run along an axis: gully and ravine (cut downhill), ridge, scarp (a step in the land),
 * dry valley, bank and sunken lane (old work of hands). Boulders and erratics leave the ground as it is; their rock is
 * all.
 */
export const LANDFORM_SHAPES = ['knoll', 'tor', 'dell', 'sinkhole', 'gully', 'ravine', 'ridge', 'scarp', 'dryValley', 'bank', 'sunkenLane', 'boulders', 'erratic', 'cone'] as const;
export type LandformShape = (typeof LANDFORM_SHAPES)[number];

/** One kind of landform: its shape and how big it comes. */
export interface LandformDef {
  readonly id: string;
  readonly shape: LandformShape;
  /** Length (long shapes) or width (round ones), metres: at most 500. */
  readonly size: readonly [number, number];
  /** Width of a long shape, metres (round ones are as wide as long). */
  readonly width?: readonly [number, number];
  /** Rise (or depth, for hollows and cuts), metres. */
  readonly height: readonly [number, number];
  /** Share of dells that hold a pond, 0..1 (on level ground only). */
  readonly pond?: number;
  /** How much bare rock it shows, 0 (none) .. 1 (a crown of rock): where a game stands its rocks. */
  readonly rock?: number;
}

/** A biome's (or a kind's) landforms: how many and which. */
export interface LandformMix {
  /** Landforms per square kilometre. */
  readonly perKm2: number;
  /** Height of the middle band of relief (waves 200-600 m across), metres. */
  readonly relief: number;
  /** Relative share of each landform (by id in `LandShape.landforms`). */
  readonly mix: Readonly<Record<string, number>>;
}

/**
 * Islands out at sea: the sea is cut into square cells, and a share of them holds an island well off any coast, a rise
 * of the sea floor whose top stands above the water, with its own beaches and cliffs.
 */
export interface IslandsDef {
  /** The cells' side (m); an island stays inside its cell. */
  readonly cell: number;
  /** Share of the cells with an island (where the sea is open enough). */
  readonly chance: number;
  /** Its rise's radius (m), least and most; the land above water is some 0.4-0.7 of it. */
  readonly radius: readonly [number, number];
  /** How far from the mainland's shore its middle lies at least (m): open water between. */
  readonly off: number;
}

/**
 * A kind of country: the skeleton gives each stretch of 5-20 km one, by share, with a border a kilometre or two wide.
 * A kind sets the big shapes (mesa country's plateaus) and the landforms; one with neither is the open country of
 * hills, plains and the biomes' own landforms.
 */
export interface LandKind {
  readonly id: string;
  /** Relative share of the land. */
  readonly share: number;
  /** Mesa country: flat-topped plateaus with cliff walls. */
  readonly mesa?: MesaDef;
  /** Its own landforms (instead of the biome's), on the valley floors and plateau tops alike. */
  readonly landforms?: LandformMix;
  /** Its own big shapes over the land (downs' rounded hills, badlands' knife ridges). */
  readonly swell?: SwellDef;
  /** How bare of trees and bushes it is, 0..1 (a moor, badlands): the biome's plants thinned by this much. */
  readonly bare?: number;
}

/** A landscape kind's big shapes: hills `height` metres high, `size` metres across; `sharp`: knife ridges with gullies between instead of rounded hills. */
export interface SwellDef {
  readonly height: number;
  readonly size: number;
  readonly sharp?: boolean;
}

/** Mesa country: plateaus with cliff walls, talus at their feet, valleys and canyons between. */
export interface MesaDef {
  /** Height of the plateaus over the valley floors, metres (each plateau its own). */
  readonly height: readonly [number, number];
  /** Share of the land the plateaus cover, 0..1. */
  readonly cover: number;
  /** Typical width of a plateau, metres. */
  readonly size: number;
  /** Steepness of the cliff walls, rise per metre. */
  readonly steep: readonly [number, number];
  /** Share of the cliff line that is a pass (a ramp of fallen rock or a gully up), 0..1. */
  readonly passes: number;
  /** Share of the cliff line whose rock offers holds (cracks, ledges, broken faces), 0..1. */
  readonly climbable: number;
  /** How many steps the walls come in, at most (a bench between). */
  readonly tiers: number;
}

/**
 * The shape of the land: the skeleton's parameters. `B` and `K` are the game's own biome and kind types (they keep
 * more than the land reads); the land hands them back as they were given (`Skeleton.kinds`, `Land.biomes`).
 */
export interface LandShape<B extends LandBiome = LandBiome, K extends LandKind = LandKind> {
  /** Typical distance between continents' centres (the noise continents; an `Outline` sets its own). */
  readonly continentSpacing: number;
  /** Share of the surface that is land, 0..1 (the noise continents). */
  readonly landFraction: number;
  /** Deepest sea. */
  readonly seaDepth: number;
  /** Highest peaks above the sea. */
  readonly mountainHeight: number;
  /** Typical distance between mountain ranges. */
  readonly rangeSpacing: number;
  /** 0 = gentle and realistic, 1 = dramatic: steeper ranges, terraces, sharper cliffs. */
  readonly drama: number;
  /** Mean temperature at sea level at the latitude of z = 0, °C. */
  readonly baseTemperature: number;
  /** Temperature change per kilometre northwards (negative z), °C. */
  readonly northCooling: number;
  /** Every biome. The skeleton takes the first whose ranges all hold, else the closest fit. */
  readonly biomes: readonly B[];
  /** The landforms the biomes' and kinds' mixes name; none if absent. */
  readonly landforms?: readonly LandformDef[];
  /** The kinds of country, each stretch of 5-20 km one of them; all open country if absent. */
  readonly kinds?: readonly K[];
  /**
   * How far apart the stretches of the kinds of country lie, metres (default 11 km: stretches 5-20 km across). A
   * small world wants them smaller, to hold a mix; their borders and wandering scale with them.
   */
  readonly kindCell?: number;
  /** Islands out at sea; none if absent. */
  readonly islands?: IslandsDef;
}

/** The biome type of a shape. */
export type BiomeOf<S extends LandShape> = S['biomes'][number];
/** The kind type of a shape. */
export type KindOf<S extends LandShape> = NonNullable<S['kinds']>[number];
