'use strict'
// Loaded into every Node process of a project's tests (NODE_OPTIONS=--require=...). It writes down what every test touches and which marked
// functions of the project it enters (RULES.md, section 4 and its notes).
//
//   PROBE_MODE=outcomes|touch  PROBE_ROOT=<the project's clone>  PROBE_OUT=<a folder>
//
// Who tells where a test begins and ends: lines that tools/node_mark.cjs puts at the head of the test files (vitest, node:test), the hooks of
// probes/mocha_hooks.cjs, the event channel of ubq, and the one line of uvu that node_mark.cjs changes. "outcomes" only writes how each test ended.
const fs = require('node:fs'), path = require('node:path'), Module = require('node:module')
const threads = require('node:worker_threads')

if (process.env.PROBE_MODE && !globalThis.__probe) start(process.env.PROBE_MODE, fs.realpathSync(process.env.PROBE_ROOT), path.resolve(process.env.PROBE_OUT))

function start (mode, ROOT, OUT) {
  const TOOLS = new Set(['vitest', 'vite', 'vite-node', 'vite-plus', 'rolldown', 'rollup', 'esbuild', 'tinypool', 'tinyexec', 'mocha', 'ts-node', 'tsx', 'uvu', 'ubqtest', 'c8', 'nyc', 'typescript',
    'source-map-support', '@cspotcode/source-map-support', 'graceful-fs', 'v8-compile-cache', 'v8-compile-cache-lib', 'cross-env', 'pirates'])
  const NODE_RUNNER = 'node:internal/test_runner/'
  const append = fs.appendFileSync, mkdir = fs.mkdirSync, slash = p => p.replace(/\\/g, '/')
  const out = path.join(OUT, `${process.pid}-${threads.threadId}.jsonl`)
  let busy = false           // while the probe itself works
  function write (row) {
    const was = busy
    busy = true
    try { append(out, JSON.stringify(row) + '\n') } finally { busy = was }
  }
  const open = []          // the tests that run now; more than one only where a project runs them side by side
  const outside = new Set()  // what was written already of the work that belongs to no single test
  let loading = true       // until the last line of a test file ran: imports run before its first line
  mkdir(OUT, { recursive: true })

  const judged = new Map()
  function judge (file) {   // loader | node | probe | tool | outside | test | project | other
    let found = judged.get(file)
    if (!found) judged.set(file, found = judgeNew(file))
    return found
  }
  function judgeNew (file) {
    if (/^node:internal\/(modules|main|bootstrap|process\/(esm|execution|pre))/.test(file)) return 'loader'
    if (file.startsWith(NODE_RUNNER)) return 'tool'
    if (file.startsWith('node:')) return 'node'
    let name = slash(file.replace(/^file:\/\//, '').replace(/[?#].*$/, ''))
    if (name.startsWith(slash(__dirname) + '/')) return 'probe'
    const at = name.lastIndexOf('/node_modules/')
    if (at >= 0) {
      const parts = name.slice(at + 14).split('/')
      const packageName = parts[0].startsWith('@') ? parts[0] + '/' + parts[1] : parts[0]
      return TOOLS.has(packageName) || /^@(vitest|vite|rolldown|esbuild|voidzero-dev|swc)\//.test(packageName) ? 'tool' : 'outside'
    }
    if (!name.startsWith(slash(ROOT) + '/')) return 'other'
    return isTestFile(name.slice(ROOT.length + 1)) ? 'test' : 'project'
  }

  function frames () {   // the files on the stack, the nearest first
    const prepare = Error.prepareStackTrace, limit = Error.stackTraceLimit, holder = {}
    try {
      Error.stackTraceLimit = 80
      Error.prepareStackTrace = (_, sites) => sites
      Error.captureStackTrace(holder, frames)
      return Array.isArray(holder.stack) ? holder.stack.map(s => s.getFileName() || '').filter(Boolean) : []
    } finally { Error.stackTraceLimit = limit; Error.prepareStackTrace = prepare }
  }
  const relative = file => slash(file.replace(/^file:\/\//, '').replace(/[?#].*$/, '')).replace(slash(ROOT) + '/', '')

  // Runners wrap these to follow the coverage into other processes: then the one below the runner asked.
  const WRAPPED = new Set(['processes', 'threads', 'network'])
  function note (kind, what) {
    if (busy) return
    busy = true
    try {
      const stack = frames(), kinds = stack.map(judge).filter(k => k !== 'node' && k !== 'probe')
      const asked = WRAPPED.has(kind) ? kinds.find(k => k !== 'tool') : kinds[0]
      if (kinds.length ? !asked || asked === 'loader' || asked === 'tool' : !open.length) return
      what = typeof what === 'string' ? slash(what).replace(slash(ROOT) + '/', '').slice(0, 200) : String(what && what.href || what).slice(0, 200)
      if (open.length) {
        for (const test of open) {
          const known = test.touch[kind] || (test.touch[kind] = [])
          if (known.length < 5 && !known.includes(what)) known.push(what)
        }
      } else shared({ kind, what, by: relative(stack.find(f => !['node', 'probe'].includes(judge(f))) || '') }, stack)
    } finally { busy = false }
  }
  function shared (row, stack) {
    const file = ofTestFile(stack)
    row = { shared: file ? relative(file) : '*', while: loading && !stack.some(f => f.startsWith(NODE_RUNNER)) ? 'load' : 'hooks', ...row }
    const key = JSON.stringify(row)
    if (!outside.has(key) && outside.size < 20000) { outside.add(key); write(row) }
  }
  function ofTestFile (stack) {   // the nearest test file whose own doing it is, and not the loading of a module that it asked for
    for (const file of stack) {
      const kind = judge(file)
      if (kind === 'test') return file
      if (kind === 'loader' || kind === 'tool') return null
    }
    return null
  }

  globalThis.__pf = n => {
    if (open.length) for (const test of open) test.functions.add(n)
    else if (!loading && !outside.has(n)) {
      outside.add(n)
      busy = true
      try { shared({ function: n }, frames()) } finally { busy = false }
    }
  }
  globalThis.__probe = {
    loading (yes) { loading = yes },
    begin (id, file) { open.push({ id, file, begun: performanceNow(), touch: {}, functions: new Set(), beside: open.length }) },
    end (id, outcome) {
      const at = open.findIndex(t => t.id === id)
      if (at < 0) return
      const [t] = open.splice(at, 1)
      write({ test: t.id, file: t.file && relative(t.file), outcome, ms: Math.round((performanceNow() - t.begun) * 100) / 100, ...(t.beside ? { beside: t.beside } : {}),
        ...(mode === 'touch' ? { touch: t.touch, functions: [...t.functions] } : {}) })
    },
    // vitest gives its hooks a context with the task, node:test one with its full name
    task (c) {
      const t = c.task, names = [t.name]
      for (let s = t.suite; s && s !== t.file && s.name; s = s.suite) names.unshift(s.name)
      return [names.join(' > '), t.file && t.file.filepath]
    },
    async run (name, suite, handler) {   // uvu
      const id = [globalThis.__uvuFile, suite, name].filter(Boolean).join(' > ')
      this.begin(id, globalThis.__uvuFile)
      try { const r = await handler(); this.end(id, 'passed'); return r } catch (e) { this.end(id, 'failed'); throw e }
    }
  }
  const now = performance.now.bind(performance)
  function performanceNow () { return now() }

  require('node:diagnostics_channel').subscribe('ubq.event', e => {
    if (e.type === 'test-start') globalThis.__probe.begin(e.id, String(e.id).split(' > ')[0])
    else if (e.type === 'test-end') {
      const outcome = { pass: 'passed', fail: 'failed', skip: 'skipped' }[e.status]
      if (open.some(t => t.id === e.id)) globalThis.__probe.end(e.id, outcome)
      else write({ test: e.id, file: String(e.id).split(' > ')[0], outcome, touch: {}, functions: [] })
    }
  })
  if (mode === 'touch') watch(note)
}

function isTestFile (name) {
  const parts = name.split('/'), last = parts.pop()
  return parts.some(p => /^(tests?|__tests__|__mocks__|__fixtures__|spec|specs|testing|e2e)$/.test(p)) || /[.-](test|tests|spec|bench)\.[cm]?[jt]sx?$/.test(last) || /^tests?\.[cm]?[jt]sx?$/.test(last)
}

function watch (note) {
  function wrap (holder, name, tell) {
    const about = Object.getOwnPropertyDescriptor(holder, name)
    if (!about || typeof about.value !== 'function' || !(about.writable || about.configurable)) return
    const real = about.value
    const proxy = new Proxy(real, {
      apply (target, self, args) { tell(args); return Reflect.apply(target, self, args) },
      construct (target, args, newer) { tell(args); return Reflect.construct(target, args, newer === proxy ? target : newer) }
    })
    Object.defineProperty(holder, name, { ...about, value: proxy })
  }
  const all = (module, but = /^$/) => Object.keys(module).filter(n => typeof (Object.getOwnPropertyDescriptor(module, n) || {}).value === 'function' && !but.test(n))
  const by = (kind, name, module, names) => { for (const n of names) wrap(module, n, () => note(kind, `${name}.${n}`)) }

  const WRITES = /^(append|chmod|chown|copyFile|cp|f?truncate|futimes|lchmod|lchown|link|lutimes|mkd|rename|rm|symlink|unlink|utimes|write|createWriteStream|fchmod|fchown)/
  const HANDLES = /^(close|f?sync|fdatasync|fstat|read|readv|readSync|readvSync|closeSync|fsyncSync|fdatasyncSync|fstatSync|_|Stats|Dirent|Dir|Utf8Stream|FileReadStream|FileWriteStream|ReadStream|WriteStream|constants)$/   // of a file that is open already
  const files = (module) => {
    for (const n of all(module, HANDLES)) {
      wrap(module, n, args => {
        if (typeof args[0] === 'number') return
        const writes = WRITES.test(n) || (/^open(Sync)?$/.test(n) && typeof args[1] === 'string' && /[wax+]/.test(args[1]))
        note(writes ? 'written' : 'read', args[0])
      })
    }
  }
  const fs = require('node:fs')
  files(fs)
  files(fs.promises)

  for (const n of ['http', 'https']) by('network', n, require('node:' + n), ['request', 'get', 'createServer', 'Server', 'ClientRequest'])
  by('network', 'http2', require('node:http2'), ['connect', 'createServer', 'createSecureServer'])
  by('network', 'net', require('node:net'), ['connect', 'createConnection', 'createServer', 'Socket', 'Server', 'Stream'])
  by('network', 'tls', require('node:tls'), ['connect', 'createServer', 'TLSSocket', 'Server'])
  by('network', 'dgram', require('node:dgram'), ['createSocket', 'Socket'])
  by('network', 'dns', require('node:dns'), all(require('node:dns'), /^(set|get)/))
  by('network', 'dns/promises', require('node:dns/promises'), all(require('node:dns/promises'), /^(set|get)/))
  by('network', 'globalThis', globalThis, ['fetch', 'WebSocket', 'EventSource'])
  by('processes', 'child_process', require('node:child_process'), all(require('node:child_process'), /^_/))
  by('processes', 'cluster', require('node:cluster'), ['fork'])
  by('processes', 'process', process, ['kill'])
  by('threads', 'worker_threads', require('node:worker_threads'), ['Worker'])
  by('native', 'process', process, ['dlopen'])
  by('native', 'WebAssembly', WebAssembly, ['Module', 'Instance', 'instantiate', 'compile', 'validate'])

  const CHANCE = ['randomBytes', 'randomUUID', 'randomUUIDv7', 'randomInt', 'randomFill', 'randomFillSync', 'getRandomValues', 'pseudoRandomBytes']
  const crypto = require('node:crypto')
  by('chance', 'crypto', crypto, CHANCE)
  by('node', 'crypto', crypto, all(crypto, new RegExp(`^(${CHANCE.join('|')})$`)))
  if (globalThis.crypto) {
    by('chance', 'crypto', Object.getPrototypeOf(globalThis.crypto), ['getRandomValues', 'randomUUID'])
    by('node', 'crypto.subtle', Object.getPrototypeOf(globalThis.crypto.subtle), Object.getOwnPropertyNames(Object.getPrototypeOf(globalThis.crypto.subtle)).filter(n => n !== 'constructor'))
  }
  for (const n of ['zlib', 'vm', 'v8', 'async_hooks', 'readline', 'repl', 'inspector']) {
    try { const module = require('node:' + n); by('node', n, module, all(module, /^crc32$/)) } catch {}
  }
  by('node', 'module', require('node:module'), ['createRequire', 'register', 'registerHooks', 'findPackageJSON'])
  by('chance', 'Math', Math, ['random'])
  by('clock', 'Date', Date, ['now'])
  by('clock', 'performance', Object.getPrototypeOf(performance), ['now'])
  by('clock', 'process', process, ['hrtime'])
  require('node:module').syncBuiltinESMExports()
}

module.exports = { isTestFile }
