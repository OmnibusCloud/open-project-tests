// ubq knows a place without a file system of its own, the runtime of Cloudflare's workers, and there takes its settings from this. It stands before ubq itself.
import { asked, failed } from './answer.mjs'
/** No limit of time: the sandbox's fuel is the limit here. */
export const LONG = 2 ** 31 - 1
export const place = globalThis[Symbol.for('ubqtest.workerd')] = { root: '/project', config: { timeout: LONG }, env: {}, migrations: {}, flush: async () => {} }
// ubq runs its tests from here and listens to no error of its own: without this the program would wait for ever.
const soon = globalThis.setImmediate
globalThis.setImmediate = (f, ...rest) => soon(async () => { try { await f(...rest) } catch (e) { failed(e) } })
// What ubq learns about coverage it asks an inspector, which is not here.
globalThis[Symbol.for('ubqtest.collector')] = { mode: 'partial', take: async () => [] }
globalThis.process.env.UBQ_CHILD = '1'   // or it starts a worker to watch itself
globalThis.process.env.UBQ_FILE = asked().split(' > ')[0]
