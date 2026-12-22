// vitest without its server and its workers: its own collecting and running, its own expect, spies and snapshots.
import * as chai from 'chai'
import { ASYMMETRIC_MATCHERS_OBJECT, addCustomEqualityTesters, customMatchers, equals, getState, GLOBAL_EXPECT, iterableEquality, JestAsymmetricMatchers, JestChaiExpect, JestExtend, setState, subsetEquality } from '@vitest/expect'
import { startTests } from '@vitest/runner'
import { addSerializer, SnapshotClient, stripSnapshotIndentation } from '@vitest/snapshot'
import * as spies from '@vitest/spy'
import { withGlobal } from '@sinonjs/fake-timers'
import { asked, failed, passed, placed, which } from './answer.mjs'
export { afterAll, afterEach, aroundAll, aroundEach, beforeAll, beforeEach, describe, it, onTestFailed, onTestFinished, suite, test } from '@vitest/runner'
import * as runner from '@vitest/runner'
export { chai }
export const assert = chai.assert, should = chai.should

const client = new SnapshotClient({ isEqual: (a, b) => equals(a, b, [iterableEquality, subsetEquality]) })
let running = null, line = 0
/** Where a snapshot in the text stands. vitest looks it up to write there, and here nothing is written: every one has a place of its own. */
const place = () => ({ stacks: [{ method: '__INLINE_SNAPSHOT_OFFSET_1__', file: '', line: 1, column: 1 }, { method: '', file: running.file.filepath, line: ++line, column: 1 }] })
const about = () => ({ filepath: running.file.filepath, name: names(running).join(' > '), testId: running.id })
function snapshots ({ Assertion }, utils) {
  const received = (assertion, throws) => {
    const it = utils.flag(assertion, 'object')
    if (!throws) return it
    if (utils.flag(assertion, 'promise')) return it?.message ?? it
    try { it() } catch (e) { return e.message ?? e }
    throw new Error("snapshot function didn't throw")
  }
  const add = (name, throws, inline) => utils.addMethod(Assertion.prototype, name, function (...given) {
    if (utils.flag(this, 'negate')) throw new Error(`${name} cannot be used with "not"`)
    const properties = !throws && typeof given[0] === 'object' ? given.shift() : undefined
    const text = inline ? given.shift() : undefined
    client.assert({ received: received(this, throws), properties, isInline: inline, message: given[0], ...(inline && text ? { inlineSnapshot: stripSnapshotIndentation(text) } : {}), error: place(), errorMessage: utils.flag(this, 'message'), ...about() })
  })
  add('toMatchSnapshot', false, false)
  add('matchSnapshot', false, false)
  add('toMatchInlineSnapshot', false, true)
  add('toThrowErrorMatchingSnapshot', true, false)
  add('toThrowErrorMatchingInlineSnapshot', true, true)
  utils.addMethod(chai.expect, 'addSnapshotSerializer', addSerializer)
}
for (const plugin of [JestExtend, JestChaiExpect, snapshots, JestAsymmetricMatchers]) chai.use(plugin)

export const expect = (value, message) => {
  setState({ assertionCalls: getState(expect).assertionCalls + 1 }, expect)
  const assertion = chai.expect(value, message)
  return running ? assertion.withTest(running) : assertion
}
Object.assign(expect, chai.expect, globalThis[ASYMMETRIC_MATCHERS_OBJECT])
Object.assign(expect, {
  getState: () => getState(expect),
  setState: s => setState(s, expect),
  extend: m => chai.expect.extend(expect, m),
  addEqualityTesters: t => addCustomEqualityTesters(t),
  addSnapshotSerializer: addSerializer,
  soft: (...given) => expect(...given),
  unreachable: m => chai.assert.fail(`expected ${m ? `"${m}" ` : ''}not to be reached`),
  assertions: n => { expect.setState({ expectedAssertionsNumber: n, expectedAssertionsNumberErrorGen: () => new Error(`expected number of assertions to be ${n}, but got ${expect.getState().assertionCalls}`) }) },
  hasAssertions: () => { expect.setState({ isExpectingAssertions: true, isExpectingAssertionsError: new Error('expected any number of assertion, but got none') }) },
  poll: (f, { interval = 50, timeout = 1000 } = {}) => new Proxy({}, {
    get: (_, name) => async (...given) => { for (const end = Date.now() + timeout; ;) { try { return await expect(await f())[name](...given) } catch (e) { if (Date.now() > end) throw e } await new Promise(resolve => setTimeout(resolve, interval)) } }
  })
})
expect.extend(customMatchers)
globalThis[GLOBAL_EXPECT] = expect
setState({ assertionCalls: 0, isExpectingAssertions: false, isExpectingAssertionsError: null, expectedAssertionsNumber: null, expectedAssertionsNumberErrorGen: null }, expect)

const lacks = name => () => { throw new Error(`vi.${name} needs vitest's own loader of modules`) }
const stubbed = new Map(), kept = new Map()
let clock = null
export const vi = {
  fn: spies.fn, spyOn: spies.spyOn, isMockFunction: spies.isMockFunction, clearAllMocks: () => { spies.clearAllMocks(); return vi }, resetAllMocks: () => { spies.resetAllMocks(); return vi }, restoreAllMocks: () => { spies.restoreAllMocks(); return vi },
  hoisted: f => f(), mocked: x => x, setConfig () {}, resetConfig () {},
  useFakeTimers: (o = {}) => { clock?.uninstall(); clock = withGlobal(globalThis).install({ now: Date.now(), ...o, toFake: o.toFake ?? ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval', 'setImmediate', 'clearImmediate', 'Date'], ignoreMissingTimers: true }); return vi },
  useRealTimers: () => { clock?.uninstall(); clock = null; return vi },
  isFakeTimers: () => clock !== null,
  setSystemTime: t => { if (!clock) vi.useFakeTimers({ toFake: ['Date'] }); clock.setSystemTime(t); return vi }, getMockedSystemTime: () => clock && new Date(clock.now), getRealSystemTime: () => Date.now(),
  advanceTimersByTime: ms => { clock.tick(ms); return vi }, advanceTimersByTimeAsync: async ms => { await clock.tickAsync(ms); return vi },
  runAllTimers: () => { clock.runAll(); return vi }, runAllTimersAsync: async () => { await clock.runAllAsync(); return vi }, runOnlyPendingTimers: () => { clock.runToLast(); return vi }, runOnlyPendingTimersAsync: async () => { await clock.runToLastAsync(); return vi },
  advanceTimersToNextTimer: () => { clock.next(); return vi }, advanceTimersToNextTimerAsync: async () => { await clock.nextAsync(); return vi }, getTimerCount: () => clock.countTimers(), clearAllTimers: () => { clock.reset(); return vi }, runAllTicks: () => { clock.runMicrotasks(); return vi },
  stubGlobal: (name, value) => { if (!stubbed.has(name)) stubbed.set(name, Object.getOwnPropertyDescriptor(globalThis, name)); Object.defineProperty(globalThis, name, { value, writable: true, configurable: true, enumerable: true }); return vi },
  unstubAllGlobals: () => { for (const [name, was] of stubbed) { if (was) Object.defineProperty(globalThis, name, was); else delete globalThis[name] } stubbed.clear(); return vi },
  stubEnv: (name, value) => { if (!kept.has(name)) kept.set(name, process.env[name]); if (value === undefined) delete process.env[name]; else process.env[name] = String(value); return vi },
  unstubAllEnvs: () => { for (const [name, was] of kept) { if (was === undefined) delete process.env[name]; else process.env[name] = was } kept.clear(); return vi },
  waitFor: async (f, o = {}) => { const { interval = 50, timeout = 1000 } = typeof o === 'number' ? { timeout: o } : o; for (const end = Date.now() + timeout; ;) { try { return await f() } catch (e) { if (Date.now() > end) throw e } await new Promise(resolve => setTimeout(resolve, interval)) } },
  waitUntil: async (f, o) => vi.waitFor(async () => { const r = await f(); if (!r) throw new Error('Timed out in waitUntil!'); return r }, o),
  dynamicImportSettled: async () => {},
  ...Object.fromEntries(['mock', 'unmock', 'doMock', 'doUnmock', 'importActual', 'importMock', 'resetModules'].map(n => [n, lacks(n)]))
}
export const vitest = vi
export const inject = () => { throw new Error('inject needs what the settings provide') }
export const expectTypeOf = () => new Proxy(() => {}, { get: () => expectTypeOf(), apply: () => expectTypeOf() })
export const assertType = () => {}

const names = t => { const found = []; for (; t && t !== t.file; t = t.suite) found.unshift(t.name); return found }   // without the file
const all = tasks => tasks.flatMap(t => t.type === 'suite' ? all(t.tasks) : [t])
Object.assign(globalThis, { expect, vi, vitest: vi, ...Object.fromEntries(['describe', 'suite', 'it', 'test', 'beforeAll', 'afterAll', 'beforeEach', 'afterEach', 'onTestFailed', 'onTestFinished'].map(n => [n, runner[n]])) })

/** Runs the asked test of the file; load brings the file, whose tests are taken down while it loads. */
export async function go (file, load, saved) {
  const [plain, number] = which(asked()), path = `${globalThis.__root}/${file}`
  let one = null
  await client.setup(path, { updateSnapshot: 'none', snapshotEnvironment: { getVersion: () => '1', getHeader: () => '// Vitest Snapshot v1', resolvePath: async p => p + '.snap', resolveRawPath: async (_, p) => p, saveSnapshotFile: async () => {}, readSnapshotFile: async () => saved, removeSnapshotFile: async () => {} } })
  const [done] = await startTests([path], {
    pool: 'forks',
    config: { root: globalThis.__root, name: '', setupFiles: [], passWithNoTests: false, allowOnly: true, testTimeout: 0, hookTimeout: 0, retry: 0, maxConcurrency: 5, includeTaskLocation: false, tags: [], strictTags: false, sequence: { shuffle: false, concurrent: false, seed: 0, hooks: 'stack', setupFiles: 'list' } },
    importFile: async (_, why) => { if (why === 'collect') await load() },
    onCollected: files => {
      const found = all(files[0].tasks).filter(t => [file, ...names(t)].join(' > ') === plain)
      one = found[Math.min(number, found.length) - 1] ?? placed(all(files[0].tasks)) ?? null
      const only = tasks => tasks.map(t => { const mine = t.type === 'suite' ? only(t.tasks) : t === one; t.mode = mine ? 'run' : 'skip'; return mine }).some(Boolean)
      only(files[0].tasks)
      files[0].mode = 'run'
    },
    onBeforeTryTask: t => { running = t; expect.setState({ assertionCalls: 0, isExpectingAssertions: false, isExpectingAssertionsError: null, expectedAssertionsNumber: null, expectedAssertionsNumberErrorGen: null, testPath: path, currentTestName: names(t).join(' > '), snapshotState: client.getSnapshotState(path), task: t }) },
    onAfterTryTask: () => {
      const s = expect.getState()
      if (s.expectedAssertionsNumber !== null && s.assertionCalls !== s.expectedAssertionsNumber) throw s.expectedAssertionsNumberErrorGen()
      if (s.isExpectingAssertions === true && s.assertionCalls === 0) throw s.isExpectingAssertionsError
    },
    extendTaskContext: context => { Object.defineProperty(context, 'expect', { value: expect, configurable: true }); return context },
    onAfterRunTask: () => { running = null }
  })
  const errors = [done, ...all(done.tasks)].flatMap(t => t.result?.errors ?? [])
  if (one?.result?.state === 'pass' && !errors.length) return passed()
  failed(errors[0] ?? (one ? `it ended as ${one.result?.state}` : `no test "${plain}" among ${all(done.tasks).length}: ${all(done.tasks).slice(0, 5).map(t => names(t).join(' > ')).join(' | ')}`))
}
