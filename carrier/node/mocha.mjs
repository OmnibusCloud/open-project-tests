import { add, describe as group, hook, now, run } from './runner.mjs'
import { asked } from './answer.mjs'
Object.assign(now().context, { timeout () { return this }, slow () { return this }, retries () { return this }, skip () { throw new Error('the test skips itself') } })
export const describe = (title, body) => group(title, body)
export const it = (title, body) => { if (body) add(title, body) }
describe.only = describe
it.only = it
describe.skip = it.skip = () => {}
export const [before, after, beforeEach, afterEach] = ['before', 'after', 'beforeEach', 'afterEach'].map(hook)
Object.assign(globalThis, { describe, context: describe, suite: describe, it, specify: it, test: it, xdescribe: describe.skip, xcontext: describe.skip, xit: it.skip, xspecify: it.skip, before, after, beforeEach, afterEach })
export default { describe, it, before, after, beforeEach, afterEach }
export const go = file => run(asked().slice(file.length + 3), { joined: n => n.join(' ') })
