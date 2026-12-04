# @futuremagic/land

Natural land as pure functions of position, the same in a worker, on the main thread and in a test. Moved here from
MasterWorld's `src/world` (skeleton, water, landforms, volcanoes and the land's height) so that other worlds can be
built on it; MasterWorld's land comes out of it unchanged (its `test/landGolden.test.ts` pins 9,800 points). The
references in the comments (D50, D55, S7, W3, plan 5.2 …) are MasterWorld's design notes, where each part was decided.

## What is in it

| Part | What | File |
| --- | --- | --- |
| `LandShape` | what a game tells the land: the skeleton's parameters, biomes, landforms, kinds of country, islands. A game's own types extend `LandBiome` and `LandKind` and come back as given (`Skeleton.kinds`, `Land.biomes`) | `shape.ts` |
| `Skeleton` | the big fields: continents and seas (or a drawn coastline), the shore's profile and sea cliffs, mountain ranges, kinds of country (mesas, swells), islands, temperature, moisture, biomes | `skeleton.ts` |
| `Hydrology` | rivers and lakes traced over drainage tiles (`HYDRO`), brooks over finer ones (`BROOKS`); `query` answers the nearest running water | `hydro.ts`, `lakes.ts` |
| `Landforms` | the small shapes (knolls, dells with ponds, gullies, ravines, ridges, scarps, tors, cinder cones …), placed per cell from the seed | `landforms.ts` |
| `Volcanoes` | cones with craters, lava lakes and flows in volcanic country (a kind with the id `volcanic`) | `volcano.ts` |
| `Land` | all of it as one height field (`height`), with `biomeAt`, `waterDepth`, `pondAt`, `lavaAt`, `steepness`, `climbable` | `land.ts` |
| `Outline` | a coastline the game draws instead of the noise continents: `drawnOutline` (polygons, strokes whose width may change along them, pieces of sea cut out for inlets, ridges for mountains along a line with a `lift` for a saddle that must stand high, a fractal `rough` coast with islets), `peninsula` (a seeded one in a square map after Banks Peninsula: drowned valleys from all round, an isthmus narrowing to a saddle) | `outline.ts` |

## Using it

```ts
import { Land, drawnOutline, peninsula } from '@futuremagic/land';

// Noise continents, as MasterWorld:
const land = new Land(seed, myShape);
// A peninsula in a 24 km map, sea on three sides, one isthmus with a saddle to the mainland beyond the map:
const pen = peninsula(seed, { size: 24_000 });
const world = new Land(seed, myShape, { outline: drawnOutline(seed, pen), hydro: { cell: 500, core: 128, margin: 32, minArea: 15 } });
world.height(x, z); world.biomeAt(x, z); world.waterDepth(x, z);
```

What people build stays the game's: extend `Land`, tell it where settlements calm the ground (`calmAround`: their
middle levelled, no landforms or volcanoes within `calmReach`), lay roads after the water in `shapeBuilt`, and
override `height` for what stands on top. Everything in the land (ponds, lava lakes, steepness, water depth) reads the
height through the override. MasterWorld's `Terrain` is the example.

Drainage tiles: `HYDRO` (1024 km tiles of 2 km cells) suits a world without edges; a small world wants small cells
and catchments (as above) so that its rivers show. Brooks trace 32 km tiles (0.2–0.3 s each); pass `brooks: null` to
leave them out.

## Determinism

Same seed, same shape, same land, whatever order it is asked in (`test/land.test.ts` pins heights). A change to the
land's numbers changes every world built from a seed: MasterWorld's golden test must stay green, or say why it moves.
