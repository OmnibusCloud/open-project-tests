import assert from 'node:assert'
import { cases } from '../cases'

describe('cases', () => {
  for (const [name, run] of Object.entries(cases)) it(name, async () => { assert.ok(await run()) })
  it('fails', () => { assert.ok(false) })
  it.skip('left out', () => {})
})
