// As ts-node compiles it without esModuleInterop: what is imported whole is the function itself.
import * as assert from 'assert'
import * as three from '../lib/three'
const hidden = require("" + "../lib/three")

describe('interop', () => {
  it('calls it', () => { assert.strictEqual((three as unknown as () => number)(), 3) })
  it('finds it', () => { assert.strictEqual(hidden(), 3) })
  it('calls it wrong', () => { assert.strictEqual(hidden(), 4) })
})
