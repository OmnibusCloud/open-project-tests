import assert from 'node:assert'
import { describe, it } from 'node:test'
import { cases } from '../cases.ts'

describe('cases', () => {
  for (const [name, run] of Object.entries(cases)) it(name, async () => { assert.ok(await run()) })
  it('fails', () => { assert.ok(false) })
  it('left out', { skip: true }, () => {})
})
