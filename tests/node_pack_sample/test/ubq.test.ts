import { assert, beforeEach, describe, spy, test } from 'ubqtest'
import { cases } from './cases.ts'

describe('cases', () => {
  let hook = 0
  beforeEach(() => { hook++ })
  for (const [name, run] of Object.entries(cases)) test(name, async () => { assert.equal(await run(), true) })
  test('hook', () => { assert.equal(hook, 1) })
  test('spies', () => { const f = spy(() => 3); assert.equal(f(), 3) })
  test('slow', { timeout: 1 }, async () => { await new Promise(resolve => setTimeout(resolve, 50)); assert.equal(1, 1) })
  test('nothing said', () => {})
})
