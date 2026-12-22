// A small runner in the place of mocha, uvu and node:test: it takes down the tests of the file and runs the one it is asked for, with its hooks.
import { failed, passed, which } from './answer.mjs'
const suite = (title, above) => ({ title, above, before: [], after: [], beforeEach: [], afterEach: [], context: {} })
const root = suite('', null)
let current = root
export const tests = []
export const now = () => current

export function describe (title, body, context) {
  const mine = suite(title, current), was = current
  Object.setPrototypeOf(mine.context, was.context)
  current = mine
  try { return body?.call(context ?? mine.context, mine.context) } finally { current = was }
}
export function add (title, body, more = {}) { tests.push({ title, body, suite: current, ...more }) }
export const hook = kind => (...given) => { current[kind].push(given.find(x => typeof x === 'function')) }

const above = s => { const found = []; for (; s; s = s.above) found.unshift(s); return found }
export const names = t => [...above(t.suite).map(s => s.title), t.title].filter(x => x !== '')

/** Calls it as its runner would: with a function to say it is done, when it takes one. */
export function call (body, context, given, takes) {
  if (body.length <= takes) return body.call(context, ...given)
  return new Promise((resolve, reject) => { body.call(context, ...given, e => e ? reject(e) : resolve()) })
}

export async function run (asked, { joined, given = () => [], context = s => s.context }) {
  const [plain, number] = which(asked)
  let found = tests.filter(t => joined(names(t)) === plain), inside = null
  if (!found.length) {   // a test begun inside another one
    found = tests.filter(t => plain.startsWith(joined(names(t)) + ' > '))
    inside = plain
  }
  if (!found.length) return failed(`no test "${plain}" among ${tests.length}: ${tests.slice(0, 5).map(t => joined(names(t))).join(' | ')}`)
  const test = found[Math.min(number, found.length) - 1], chain = above(test.suite), its = context(test.suite)
  const state = { inside, done: false, joined: joined(names(test)) }
  try {
    for (const s of chain) for (const h of s.before) await call(h, context(s), given(test, state), given(test, state).length)
    for (const s of chain) for (const h of s.beforeEach) await call(h, its, given(test, state), given(test, state).length)
    await call(test.body, its, given(test, state), given(test, state).length)
    for (const s of chain.toReversed()) for (const h of s.afterEach) await call(h, its, given(test, state), given(test, state).length)
    for (const s of chain.toReversed()) for (const h of s.after) await call(h, context(s), given(test, state), given(test, state).length)
  } catch (e) {
    return failed(e)
  }
  if (inside && !state.done) return failed(`"${inside}" was not run by the test around it`)
  passed()
}
