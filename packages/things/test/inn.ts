/** A small catalogue for the tests: an inn's taproom and a smithy, as a game would describe them. */
import type { Area, DressItem, KindSpec } from '../src/index';
import { Catalogue, Things } from '../src/index';

const sit = (n: number, w: number) =>
  Array.from({ length: n }, (_, i) => ({ x: n === 1 ? 0 : -w / 2 + (w / n) * (i + 0.5), z: 0, yaw: 0, posture: 'sit' as const }));

export const KINDS: KindSpec[] = [
  { id: 'furniture', tags: ['wooden'] },
  { id: 'seat', extends: 'furniture', offers: [{ activity: 'sit', satisfies: { rest: 0.5 }, minutes: 20, open: true, spots: sit(1, 0) }] },
  { id: 'loose', movable: true },
  {
    id: 'hearth', tags: ['warm', 'landmark'], size: { w: 1.6, d: 0.6, h: 1.2 },
    place: { layer: 0, stand: 'wall', far: [{ tags: 'door', beyond: 1.5 }] },
    state: { lit: 1 },
    offers: [{ activity: 'warm up', satisfies: { warmth: 0.8 }, open: true, when: { lit: 1 }, spots: [{ x: -0.5, z: 1.0 }, { x: 0.5, z: 1.0 }] }],
    words: { noun: 'hearth', also: ['fire', 'fireplace'], states: { lit: { 1: 'burning', 0: 'cold' } } },
  },
  {
    id: 'bar', tags: ['counter'], size: { w: 3.2, d: 0.7, h: 1.05 }, surfaces: [{ height: 1.05 }],
    place: { layer: 1, stand: 'wall', near: [{ tags: 'door', within: 4 }], far: [{ tags: 'hearth', beyond: 1 }] },
    offers: [
      { activity: 'order a drink', satisfies: { thirst: 0.6 }, minutes: 5, open: true, leaves: { kind: 'mug', on: { any: ['table', 'bar'] } }, spots: [{ x: -1, z: 0.8 }, { x: 0, z: 0.8 }, { x: 1, z: 0.8 }] },
      { activity: 'tend the bar', by: 'innkeeper', satisfies: { work: 0.7 }, minutes: 60, spots: [{ x: 1.4, z: 0.8, yaw: 0 }] },
    ],
    words: { noun: 'bar', also: ['counter'] },
  },
  {
    id: 'table', extends: 'furniture', size: { w: 1.2, d: 0.8, h: 0.75 }, surfaces: [{ height: 0.75 }],
    place: { stand: 'floor', far: [{ tags: 'door', beyond: 0.8 }], front: 0 },
    words: { noun: 'table' },
  },
  {
    id: 'chair', extends: 'seat', size: { w: 0.45, d: 0.45, h: 0.9 },
    place: { stand: { around: 'table', gap: 0.05 } },
    words: { noun: 'chair', also: ['stool'] },
  },
  {
    id: 'bench', extends: 'seat', size: { w: 1.6, d: 0.4, h: 0.45 },
    place: { stand: 'wall', near: [{ tags: 'hearth', within: 3, weight: 2 }] },
    offers: [{ activity: 'sit', satisfies: { rest: 0.5 }, minutes: 20, open: true, spots: sit(3, 1.6) }],
    words: { noun: 'bench', adjectives: ['long'] },
  },
  {
    id: 'notice_board', tags: ['landmark'], size: { w: 1.0, d: 0.05, h: 0.8 },
    place: { layer: 2, stand: 'hang', hang: 1.3, near: [{ tags: 'door', within: 2.5, need: true }] },
    offers: [{ activity: 'read the notices', open: true, satisfies: { news: 0.5 }, spots: [{ x: 0, z: 0.7 }] }],
    words: { noun: 'notice board', also: ['board'] },
  },
  {
    id: 'mug', extends: 'loose', size: { w: 0.09, d: 0.09, h: 0.12 },
    place: { layer: 3, stand: { surface: { any: ['table', 'bar'] } } },
    state: { full: 0 },
    words: { noun: 'mug', also: ['tankard'], states: { full: { 1: 'full', 0: 'empty' } } },
  },
  {
    id: 'ledger', extends: 'loose', size: { w: 0.25, d: 0.32, h: 0.04 },
    place: { layer: 3, stand: { surface: 'bar' } },
    words: { noun: 'ledger', also: ['book'] },
  },
  {
    id: 'forge', tags: ['landmark'], size: { w: 1.4, d: 1.0, h: 1.0 },
    place: { layer: 0, stand: 'wall', areas: 'smithy', far: [{ tags: 'door', beyond: 1 }] },
    state: { lit: 0 },
    offers: [
      { activity: 'light the forge', by: 'smith', when: { lit: 0 }, sets: { lit: 1 }, minutes: 15 },
      { activity: 'smith', by: 'smith', when: { lit: 1 }, satisfies: { work: 0.9 }, minutes: 60 },
    ],
    words: { noun: 'forge', states: { lit: { 1: 'lit', 0: 'cold' } } },
  },
  {
    id: 'anvil', size: { w: 0.35, d: 0.7, h: 0.8 },
    place: { stand: 'floor', areas: 'smithy', near: [{ tags: 'forge', within: 1.6, need: true }], face: 'forge', front: 0.6 },
    offers: [{ activity: 'smith', by: 'smith', satisfies: { work: 0.9 }, minutes: 60 }],
    words: { noun: 'anvil', adjectives: ['iron'] },
  },
  {
    id: 'workbench', extends: 'furniture', size: { w: 1.8, d: 0.7, h: 0.85 }, surfaces: [{ height: 0.85 }],
    place: { stand: 'wall', areas: 'smithy' },
    offers: [{ activity: 'mend', by: 'smith', satisfies: { work: 0.5 }, minutes: 30 }],
    words: { noun: 'workbench', also: ['bench'] },
  },
  {
    id: 'hammer', extends: 'loose', size: { w: 0.1, d: 0.35, h: 0.05 },
    place: { layer: 3, stand: { surface: 'workbench' } },
    words: { noun: 'hammer' },
  },
  {
    id: 'barrel', size: { w: 0.6, d: 0.6, h: 0.9 },
    place: { layer: 2, stand: 'floor', corner: true },
    words: { noun: 'barrel', also: ['cask'] },
  },
];

export const catalogue = (): Catalogue => new Catalogue(KINDS);

export function taproom(): Area {
  return {
    id: 'taproom',
    outline: [[0, 0], [10, 0], [10, 8], [0, 8]],
    floor: 0,
    height: 3,
    doors: [
      { id: 'front', x: 5, z: 0, width: 1.2, yaw: 0 },
      { id: 'kitchen', x: 10, z: 6, width: 1, yaw: -Math.PI / 2 },
    ],
    tags: ['inn', 'taproom', 'indoors'],
    noun: 'taproom',
    owner: 'innkeeper',
  };
}

export function smithy(): Area {
  return {
    id: 'smithy',
    outline: [[20, 0], [26, 0], [26, 5], [20, 5]],
    floor: 0,
    height: 3,
    doors: [{ id: 'smithy_door', x: 23, z: 0, width: 1.4, yaw: 0 }],
    tags: ['smithy', 'indoors'],
    noun: 'smithy',
    owner: 'household:brannoc',
  };
}

export const TAPROOM: DressItem[] = [
  { kind: 'forge' },
  { kind: 'hearth' },
  { kind: 'bar' },
  { kind: 'table', count: 4 },
  { kind: 'chair', count: [2, 4], per: 'table' },
  { kind: 'bench', count: 2 },
  { kind: 'notice_board' },
  { kind: 'barrel', count: 2 },
  { kind: 'mug', count: [0, 3], per: 'table' },
  { kind: 'mug', count: [2, 4], per: 'bar' },
  { kind: 'ledger', per: 'bar' },
];

export const SMITHY: DressItem[] = [
  { kind: 'forge' },
  { kind: 'anvil' },
  { kind: 'workbench' },
  { kind: 'hammer', per: 'workbench', count: 2 },
  { kind: 'barrel' },
];

export function world(kinds: readonly KindSpec[] = KINDS): Things {
  const w = new Things(new Catalogue([...kinds]));
  w.addArea(taproom());
  w.addArea(smithy());
  return w;
}
