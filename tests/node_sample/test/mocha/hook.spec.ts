import assert from 'node:assert'
import { readFileSync } from 'node:fs'

describe('a hook', () => {
  let text = ''
  before(() => { text = readFileSync('package.json', 'utf8') })
  it('uses what a hook read', () => { assert.ok(text) })
})
