// ubq knows a place without a file system of its own, the runtime of Cloudflare's workers, and there takes its settings from this. It stands before ubq itself.
import { asked } from './answer.mjs'
export const place = globalThis[Symbol.for('ubqtest.workerd')] = { root: '/project', config: {}, env: {}, migrations: {}, flush: async () => {} }
globalThis.process.env.UBQ_FILE = asked().split(' > ')[0]
