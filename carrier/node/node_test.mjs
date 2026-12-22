import * as spies from '@vitest/spy'
import assert from 'node:assert'
import { add, call, describe as group, hook, run } from './runner.mjs'
import { asked } from './answer.mjs'
const parts = given => [given.find(x => typeof x === 'string'), given.find(x => typeof x === 'object' && x !== null) ?? {}, given.find(x => typeof x === 'function')]
const out = o => o.skip !== undefined && o.skip !== false || o.todo !== undefined && o.todo !== false
export const describe = (...given) => { const [title, o, body] = parts(given); if (!out(o)) group(title ?? body?.name ?? '<anonymous>', body) }
export const test = (...given) => { const [title, o, body] = parts(given); if (!out(o) && body) add(title ?? (body.name || '<anonymous>'), body) }
describe.skip = describe.todo = test.skip = test.todo = () => {}
describe.only = describe
test.only = test
export const suite = describe, it = test
export const [before, after, beforeEach, afterEach] = ['before', 'after', 'beforeEach', 'afterEach'].map(hook)
export const mock = {
  fn: (f = () => {}) => { const s = spies.fn(f); return Object.defineProperty(s, 'mock', { value: Object.defineProperty(s.mock, 'callCount', { value: () => s.mock.calls.length }) }) },
  method: (o, name, f) => f ? spies.spyOn(o, name).mockImplementation(f) : spies.spyOn(o, name),
  reset () { spies.restoreAllMocks() }, restoreAll () { spies.restoreAllMocks() },
  timers: { enable () { throw new Error("node:test's timers are not in the small runner") } }
}
class Context {
  constructor (name, state) { this.name = name; this.state = state; this.assert = assert; this.mock = mock; this.after = this.before = this.beforeEach = this.afterEach = () => {} }
  diagnostic () {}
  plan () {}
  skip () { throw new Error('the test skips itself') }
  async test (...given) {
    const [title, o, body] = parts(given), name = `${this.name} > ${title}`
    if (out(o) || !body || !(this.state.inside === name || this.state.inside?.startsWith(name + ' > '))) return
    const inner = new Context(name, this.state)
    await call(body, inner, [inner], 1)
    if (this.state.inside === name) this.state.done = true
  }
}
test.describe = describe; test.test = test; test.it = test; test.suite = describe; test.mock = mock
Object.assign(test, { before, after, beforeEach, afterEach })
export default test
export const go = file => run(asked().slice(file.length + 3), { joined: n => n.join(' > '), given: (t, state) => [state.context ??= new Context(state.joined, state)] })
