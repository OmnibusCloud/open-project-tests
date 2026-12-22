// The same cases for every runner: each gives true, or something else, or throws. tests/check_node_pack.py knows how each ends in the sandbox.
import path from 'path'
import { inspect } from 'util'
import { heard, load, place, same, twice, words } from '../lib/work'
import mixed from '../lib/mixed'

export const cases: Record<string, () => unknown> = {
  'adds': () => twice(2) === 4 && mixed(3) === 6 && process.env.ASKED === 'yes',
  'waits': async () => await heard() === 'heard' && same(),
  'in order': async () => { let fired = false; setTimeout(() => { fired = true }, 5); for (let i = 0; i < 50; i++) await null; return !fired },
  'its own clock': () => { const { now } = performance; performance.now = () => 5; try { return performance.now() === 5 && now.call(performance) >= 0 } finally { performance.now = now } },
  'bytes': () => Buffer.from('é€').toString('hex') === 'c3a9e282ac' && new TextDecoder().decode(new TextEncoder().encode('é€')) === 'é€',
  'web': async () => new URL('../b?c=1', 'https://a.example/x/y').href === 'https://a.example/b?c=1' && structuredClone(new Map([[1, 2]])).get(1) === 2 && AbortSignal.abort().aborted,
  'its place': () => path.basename(place()) === 'work.ts' && words().startsWith('by ') && inspect({ a: 1 }).includes('a'),
  'wrong': () => twice(2) === 5,
  'throws later': async () => { await null; throw new Error('later') },
  'reads': () => load().length > 0
}
