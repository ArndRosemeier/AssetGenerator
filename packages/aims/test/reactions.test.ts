/**
 * The reaction layer: rain, a fight nearby, a greeting interrupt what he is doing by priority; when they pass he
 * takes it up again, or chooses afresh if it no longer makes sense.
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Person, type Decision, type PersonSpec } from '../src/index';
import { type Options, Smithy, smithSpec } from './smithy';

const H = (day: number, hour: number) => day * 1440 + hour * 60;

function smith(opts: Options = {}, seed = 1, over: Partial<PersonSpec> = {}) {
  const world = new Smithy(seed, { ore: 40, ...opts });
  const p = new Person(smithSpec({ memory: 400, ...over }), world, { seed });
  return { world, p };
}

function rain(world: Smithy, p: Person, from: number, to: number, id = 'rain') {
  world.state.rain.push({ from, to });
  p.notice({ id, kind: 'rain', t: from, until: to });
}

test('rain sends the smith working in the yard under a roof, and he goes back out when it stops', () => {
  for (const seed of [1, 2, 3]) {
    const { world, p } = smith({ forge: false }, seed);
    const t = H(1, 10);
    p.advance(t);
    assert.equal(`${p.now().activity}@${p.now().place}`, 'work@yard', `seed ${seed}`);
    const endBefore = p.now().until;
    rain(world, p, t, t + 60);
    p.advance(t + 5);
    assert.equal(p.now().activity, 'shelter');
    assert.ok(['smithy', 'home'].includes(p.now().place), 'under the nearest roof');
    assert.equal(p.now().reaction, 'rain');
    p.advance(t + 61);
    const v = p.now();
    assert.equal(`${v.activity}@${v.place}`, 'work@yard', `seed ${seed}: back to work`);
    assert.ok(p.state.log.some((e) => e.what === 'resume' && e.activity === 'work' && e.t === t + 60));
    // He finishes what was left of his hour, after walking back.
    const walk = v.until - (t + 60) - (endBefore - t);
    assert.ok(walk > 0 && walk < 1, `the rest of the hour after a walk of ${walk} min`);
  }
});

test('rain on the roof of the smithy: he notices and keeps working', () => {
  const { world, p } = smith({ yard: false });
  const t = H(1, 10);
  p.advance(t);
  assert.equal(`${p.now().activity}@${p.now().place}`, 'work@smithy');
  rain(world, p, t, t + 60);
  p.advance(t + 30);
  assert.equal(`${p.now().activity}@${p.now().place}`, 'work@smithy');
  assert.ok(p.state.log.some((e) => e.what === 'notice' && e.reaction === 'rain'));
});

test('a fight nearby: the bold stop and watch, the cautious flee; both take up their work after', () => {
  const bold = { curiosity: 1.3, boldness: 1.8, caution: 0.6 };
  const cautious = { curiosity: 0.8, boldness: 0.5, caution: 2.2 };
  for (const seed of [1, 2, 3, 4]) {
    for (const [lean, response, place] of [[bold, 'watch', 'yard'], [cautious, 'flee', 'home']] as const) {
      const { p } = smith({ forge: false, leanings: { brannoc: lean } }, seed);
      const t = H(1, 15);
      p.advance(t);
      assert.equal(p.now().activity, 'work');
      p.notice({ id: 'brawl', kind: 'fight', t, until: t + 15, place: 'market', data: { near: 0.8 } });
      p.advance(t + 1);
      assert.equal(`${p.now().activity}@${p.now().place}`, `${response}@${place}`, `seed ${seed}`);
      p.advance(t + 120);
      assert.ok(p.state.log.some((e) => e.t > t && e.what === 'resume' && e.activity === 'work'), `seed ${seed}: ${response}, then back to work`);
    }
  }
});

test('a greeting: the sociable stop for a word, the reserved nod and work on', () => {
  for (const [sociability, greets] of [[1.8, true], [0.4, false]] as const) {
    const { p } = smith({}, 1);
    const q = new Person(p.spec, new Smithy(1, { ore: 40, leanings: { brannoc: { sociability } } }), { seed: 1 });
    const t = H(1, 9.5);
    q.advance(t);
    q.notice({ id: 'g', kind: 'greeting', t, data: { who: 'neighbour' } });
    q.advance(t + 1);
    assert.equal(q.now().activity === 'greet', greets);
    q.advance(t + 10);
    assert.equal(q.now().activity, 'work');
  }
});

test('a word on the way does not change his mind: after a greeting he goes on to the same place, whatever the seed', () => {
  for (const seed of [1, 2, 3, 4, 5, 6, 7, 8]) {
    let was = '';
    let held: number | undefined;
    // Taken up again, what he was doing weighs twice (`resumed`), not only the 30% of going on with something.
    const onDecision = (d: Decision) => { if (d.why === 'resume') held = d.options.find((o) => o.key === was)?.inertia; };
    const p = new Person(smithSpec({ memory: 400 }), new Smithy(seed, { ore: 40, leanings: { brannoc: { sociability: 1.8 } } }), { seed, onDecision });
    const t = H(1, 9.5);
    p.advance(t);
    was = `${p.now().activity}@${p.now().place}`;
    p.notice({ id: 'g', kind: 'greeting', t, data: { who: 'neighbour' } });
    p.advance(t + 1);
    assert.equal(p.now().activity, 'greet', `seed ${seed}`);
    p.advance(t + 4);
    assert.equal(`${p.now().activity}@${p.now().place}`, was, `seed ${seed}: back to what he was doing`);
    assert.equal(held, 2, `seed ${seed}`);
  }
});

test('reactions stack: a fight while sheltering from rain, then back under the roof, then back to work', () => {
  const { world, p } = smith({ forge: false, leanings: { brannoc: { caution: 2.5, boldness: 0.4 } } });
  const t = H(1, 10);
  p.advance(t);
  rain(world, p, t, t + 80);
  p.advance(t + 20);
  assert.equal(p.now().activity, 'shelter');
  p.notice({ id: 'brawl', kind: 'fight', t: t + 20, until: t + 30, data: { near: 0.9 } });
  p.advance(t + 21);
  assert.equal(p.now().activity, 'flee');
  p.advance(t + 70);
  assert.equal(p.now().activity, 'shelter', 'the rain is still on');
  p.advance(t + 81);
  assert.equal(`${p.now().activity}@${p.now().place}`, 'work@yard');
});

test('when it no longer makes sense he does not go back: rain past the end of the working day', () => {
  const { world, p } = smith({ forge: false });
  const t = H(1, 17.25);
  p.advance(t);
  assert.equal(p.now().activity, 'work');
  rain(world, p, t, H(1, 19.25));
  p.advance(H(1, 19.25) + 1);
  const after = p.state.log.find((e) => e.t >= H(1, 19.25) && (e.what === 'do' || e.what === 'resume'))!;
  assert.notEqual(after.activity, 'work');
  assert.equal(after.what, 'do');
});

test('what is lower than what he is doing is only noticed: a greeting on the way to the next village', () => {
  const p = new Person(smithSpec({ memory: 400 }), new Smithy(1, { ore: 1 }), { seed: 1, start: H(1, 5.5) });
  const t = H(1, 6.5);
  p.advance(t);
  assert.equal(p.now().aim, 'fetch_ore');
  p.notice({ id: 'g', kind: 'greeting', t });
  p.advance(t + 5);
  assert.equal(p.now().aim, 'fetch_ore');
  assert.ok(p.state.log.some((e) => e.what === 'notice' && e.reaction === 'g'));
});

test('a walk cut short stops where they are when the world can name that spot, and they walk on from there after', () => {
  // A world that names a spot on the way (`road:<from>><to>@<share>`), and walks from it by the rest of the way.
  class Roads extends Smithy {
    override walk(from: string, to: string): number {
      const m = /^road:(\w+)>(\w+)@([\d.]+)$/.exec(from);
      return m ? (m[2] === to ? (1 - Number(m[3])) * super.walk(m[1], to) : super.walk(m[2], to) + (1 - Number(m[3])) * super.walk(m[1], m[2])) : super.walk(from, to);
    }
    stopAt(_id: string, d: { from: string; place: string; began: number; arrive: number }, t: number): string {
      return `road:${d.from}>${d.place}@${((t - d.began) / (d.arrive - d.began)).toFixed(2)}`;
    }
  }
  const world = new Roads(1, { ore: 40, leanings: { brannoc: { sociability: 2 } } });
  const p = new Person(smithSpec({ memory: 400 }), world, { seed: 1 });
  let t = H(1, 5);
  for (; t < H(2, 0) && !(p.now().walking && p.now().progress > 0.05 && p.now().progress < 0.4 && p.now().until - t > 3); t += 0.25) p.advance(t);
  const going = p.now();
  assert.ok(going.walking, 'he walks somewhere that day');
  p.notice({ id: 'g', kind: 'greeting', t, data: { who: 'stranger' } });
  p.advance(t + 0.5);
  const v = p.now();
  assert.equal(v.activity, 'greet');
  assert.match(v.place, new RegExp(`^road:${going.from}>${going.place}@`), `stopped on the way, not at an end: ${v.place}`);
  assert.equal(v.walking, false);
  p.advance(t + 6);
  assert.equal(p.now().place, going.place, 'and on to where he was going');
});
