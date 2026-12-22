// What Node and browsers have beside the language and QuickJS has not. It stands before everything else in a program.
import * as os from 'qjs:os'
import * as std from 'qjs:std'
import { Event, EventTarget } from 'event-target-shim'
import './text.mjs'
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

// QuickJS's own cannot be changed, and a test that brings its own clock changes it.
const watch = globalThis.performance
class Performance extends EventTarget {
  timeOrigin = watch.timeOrigin
  now () { return watch.now() }
  toJSON () { return { timeOrigin: this.timeOrigin } }
}
for (const name of ['mark', 'measure', 'clearMarks', 'clearMeasures']) Performance.prototype[name] = () => {}
for (const name of ['getEntries', 'getEntriesByName', 'getEntriesByType']) Performance.prototype[name] = () => []
Object.defineProperty(globalThis, 'performance', { value: new Performance(), writable: true, configurable: true })

globalThis.__env__ = { NODE_ENV: 'test', CI: 'true', TZ: 'UTC' }   // what unenv takes for the environment; without it, it takes all globals for one

// Enough of a process for what loads before node.mjs puts unenv's in its place.
give('process', { env: globalThis.__env__, argv: ['node', 'test'], execArgv: [], platform: 'linux', arch: 'x64', pid: 1, version: 'v26.0.0', versions: { node: '26.0.0' }, cwd: () => globalThis.__root, nextTick: (f, ...rest) => { queueMicrotask(() => f(...rest)) }, emitWarning () {}, on () { return this }, once () { return this }, off () { return this }, emit: () => false })

const bytesOf = part => part instanceof Blob ? part.held : ArrayBuffer.isView(part) ? new Uint8Array(part.buffer, part.byteOffset, part.byteLength) : part instanceof ArrayBuffer ? new Uint8Array(part) : new TextEncoder().encode(String(part))
class Blob {
  constructor (parts = [], { type = '' } = {}) {
    const all = [...parts].map(bytesOf)
    Object.defineProperty(this, 'held', { value: new Uint8Array(all.reduce((n, b) => n + b.length, 0)) })
    let at = 0
    for (const b of all) { this.held.set(b, at); at += b.length }
    this.type = String(type).toLowerCase()
  }
  get size () { return this.held.length }
  async bytes () { return this.held.slice() }
  async arrayBuffer () { return this.held.slice().buffer }
  async text () { return new TextDecoder().decode(this.held) }
  slice (from, to, type = '') { return new Blob([this.held.slice(from, to)], { type }) }
  get [Symbol.toStringTag] () { return 'Blob' }
}
give('Blob', Blob)
give('File', class File extends Blob { constructor (parts, name, o = {}) { super(parts, o); this.name = String(name); this.lastModified = o.lastModified ?? Date.now() } get [Symbol.toStringTag] () { return 'File' } })
give('CustomEvent', class CustomEvent extends Event { constructor (type, o = {}) { super(type, o); Object.defineProperty(this, 'detail', { value: o.detail ?? null }) } })
give('MessageEvent', class MessageEvent extends Event { constructor (type, o = {}) { super(type, o); Object.defineProperty(this, 'data', { value: o.data ?? null }) } })
class MessagePort extends EventTarget {
  onmessage = null
  postMessage (data) { const to = this.other; os.setTimeout(() => { const e = new MessageEvent('message', { data }); to.onmessage?.(e); to.dispatchEvent(e) }, 0) }
  start () {}
  close () {}
  ref () {}
  unref () {}
}
give('MessagePort', MessagePort)
give('MessageChannel', class MessageChannel { constructor () { this.port1 = new MessagePort(); this.port2 = new MessagePort(); this.port1.other = this.port2; this.port2.other = this.port1 } })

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
