import assert from 'node:assert/strict'
import { beforeEach, describe, it, test } from 'node:test'
import { cases } from './cases.ts'

describe('cases', () => {
  let hook = 0
  beforeEach(() => { hook++ })
  for (const [name, run] of Object.entries(cases)) it(name, async () => { assert.equal(await run(), true) })
  it('hook', () => { assert.equal(hook, 1) })
  it('same', () => {})
  it('same', () => { assert.fail('no') })
})
test('around', async t => {
  await t.test('inside', () => {})
  await t.test('inside wrong', () => { assert.deepEqual({ a: 1 }, { a: '1' }) })
})
