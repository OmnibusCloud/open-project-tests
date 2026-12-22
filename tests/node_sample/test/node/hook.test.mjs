import assert from 'node:assert'
import { readFileSync } from 'node:fs'
import { before, it } from 'node:test'

let text = ''
before(() => { text = readFileSync('package.json', 'utf8') })
it('uses what a hook read', () => { assert.ok(text) })
