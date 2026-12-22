'use strict'
// Tells probes/node_probe.cjs where a test of mocha begins and ends.
exports.mochaHooks = {
  beforeEach () { globalThis.__probe.begin(this.currentTest.fullTitle(), this.currentTest.file) },
  afterEach () { globalThis.__probe.end(this.currentTest.fullTitle(), this.currentTest.state === 'failed' ? 'failed' : 'passed') }
}
