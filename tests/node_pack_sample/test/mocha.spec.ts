import assert from 'assert'
import { cases } from './cases'

describe('cases', function () {
  this.timeout(100)
  let hook = 0
  before(() => { hook++ })
  beforeEach(function () { hook++; this.kept = 'kept' })
  for (const [name, run] of Object.entries(cases)) it(name, async () => { assert.strictEqual(await run(), true) })
  it('hook', function () { assert.deepStrictEqual([hook, this.kept], [2, 'kept']) })
  it('calls back', done => { setTimeout(done, 5) })
  it('calls back wrong', done => { setTimeout(() => done(new Error('no')), 5) })
  it('same', () => {})
  it('same', () => { assert.ok(false) })
})
