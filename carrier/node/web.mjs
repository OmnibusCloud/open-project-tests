// What Node and browsers have beside the language and QuickJS has not. It stands before everything else in a program.
import * as os from 'qjs:os'
import * as std from 'qjs:std'
import { Event, EventTarget } from 'event-target-shim'
import 'fastestsmallesttextencoderdecoder'
import 'core-js/actual/url'
import 'core-js/actual/url-search-params'
import 'core-js/actual/structured-clone'
import 'core-js/actual/atob'
import 'core-js/actual/btoa'
import 'core-js/actual/dom-exception'
import 'core-js/actual/queue-microtask'

const give = (name, value) => { if (!(name in globalThis)) Object.defineProperty(globalThis, name, { value, writable: true, configurable: true, enumerable: false }) }
give('global', globalThis)
give('Event', Event)
give('EventTarget', EventTarget)

class Timeout {
  constructor (start, stop) { this.start = start; this.stop = stop; this.handle = start(); this.gone = false }
  ref () { return this }
  unref () { return this }
  hasRef () { return !this.gone }
  refresh () { this.stop(this.handle); this.handle = this.start(); return this }
  close () { this.gone = true; this.stop(this.handle); return this }
  [Symbol.toPrimitive] () { return this.number ??= Timeout.numbers.push(this) }
  static numbers = []
}
const stop = t => { const known = typeof t === 'number' || typeof t === 'string' ? Timeout.numbers[t - 1] : t; if (known instanceof Timeout) known.close() }
const called = f => { if (typeof f !== 'function') throw Object.assign(new TypeError('The "callback" argument must be of type function'), { code: 'ERR_INVALID_ARG_TYPE' }); return f }
give('setTimeout', (f, ms = 1, ...rest) => { called(f); return new Timeout(() => os.setTimeout(() => f(...rest), Math.max(1, +ms || 1)), h => os.clearTimeout(h)) })
give('setInterval', (f, ms = 1, ...rest) => {
  called(f)
  const t = new Timeout(() => os.setTimeout(function again () { f(...rest); if (!t.gone) t.handle = os.setTimeout(again, Math.max(1, +ms || 1)) }, Math.max(1, +ms || 1)), h => os.clearTimeout(h))
  return t
})
give('setImmediate', (f, ...rest) => { called(f); return new Timeout(() => os.setTimeout(() => f(...rest), 0), h => os.clearTimeout(h)) })
for (const name of ['clearTimeout', 'clearInterval', 'clearImmediate']) give(name, stop)

class AbortSignal extends EventTarget {
  aborted = false
  reason = undefined
  onabort = null
  throwIfAborted () { if (this.aborted) throw this.reason }
  static abort (reason) { const c = new AbortController(); c.abort(reason); return c.signal }
  static timeout (ms) { const c = new AbortController(); globalThis.setTimeout(() => c.abort(new DOMException('The operation was aborted due to timeout', 'TimeoutError')), ms); return c.signal }
  static any (signals) {
    const c = new AbortController()
    for (const s of signals) { if (s.aborted) { c.abort(s.reason); break } s.addEventListener('abort', () => c.abort(s.reason), { once: true }) }
    return c.signal
  }
  get [Symbol.toStringTag] () { return 'AbortSignal' }
}
class AbortController {
  signal = new AbortSignal()
  abort (reason) {
    const s = this.signal
    if (s.aborted) return
    s.aborted = true
    s.reason = reason === undefined ? new DOMException('This operation was aborted', 'AbortError') : reason
    const e = new Event('abort')
    s.onabort?.(e)
    s.dispatchEvent(e)
  }
  get [Symbol.toStringTag] () { return 'AbortController' }
}
give('AbortSignal', AbortSignal)
give('AbortController', AbortController)

const text = v => { if (typeof v === 'string') return v; try { return v instanceof Error ? `${v}\n${v.stack}` : JSON.stringify(v) ?? String(v) } catch { return Object.prototype.toString.call(v) } }
const say = (...what) => { std.err.puts(what.map(text).join(' ').slice(0, 2000) + '\n') }
// What a test writes goes beside the one word this program answers with.
globalThis.console = Object.assign(Object.create({}), Object.fromEntries(['log', 'info', 'warn', 'error', 'debug', 'trace', 'dir', 'table', 'group', 'groupCollapsed', 'time', 'timeLog', 'timeEnd', 'count', 'dirxml'].map(k => [k, say])),
  { groupEnd () {}, clear () {}, countReset () {}, assert (good, ...what) { if (!good) say('Assertion failed:', ...what) } })

const random = a => { const b = new Uint8Array(a.buffer, a.byteOffset, a.byteLength); for (let i = 0; i < b.length; i++) b[i] = Math.random() * 256; return a }
give('crypto', {
  getRandomValues: random,
  randomUUID () { const b = random(new Uint8Array(16)); b[6] = b[6] & 15 | 64; b[8] = b[8] & 63 | 128; const h = [...b].map(x => x.toString(16).padStart(2, '0')).join(''); return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}` }
})
