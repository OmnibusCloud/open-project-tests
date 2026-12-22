// ubq itself, given the one test: its own code runs it and tells how it ended.
import { LONG, place } from './ubqtest_place.mjs'
import { subscribe } from 'node:diagnostics_channel'
import * as own from 'ubqtest-itself'
import { asked, failed, passed, which } from './answer.mjs'
export * from 'ubqtest-itself'
const [plain, number] = which(asked())
const path = []
let seen = 0, file = ''
export const describe = (title, ...rest) => { path.push(title); try { return own.describe(title, ...rest) } finally { path.pop() } }
export const test = (title, ...rest) => { if ([file, ...path, title].join(' > ') === plain && ++seen === number) own.test(title, { ...rest.find(x => typeof x === 'object'), timeout: LONG }, rest.find(x => typeof x === 'function')) }
subscribe('ubq.event', e => {
  if (e.type !== 'test-end') return
  if (e.status === 'pass') passed()
  else failed(e.failure?.message ? `${e.failure.message} ${JSON.stringify(e).slice(0, 1500)}` : JSON.stringify(e).slice(0, 2000))
})
export const at = name => { file = name }
export const go = async () => { if (!seen) failed(`no test "${plain}"`); await place.finish?.() }
