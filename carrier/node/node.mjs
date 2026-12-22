// Node's own names, by the package unenv: what only computes is there in the language, the rest fails when it is called.
import { Buffer } from 'node:buffer'
import process from 'node:process'
import assert from 'node:assert'
import * as util from 'node:util'
import * as timers from 'node:timers'
import * as timersPromises from 'node:timers/promises'
import * as fs from 'node:fs'
import * as crypto from 'node:crypto'
import * as module from 'node:module'
import * as childProcess from 'node:child_process'
import * as workerThreads from 'node:worker_threads'
import * as inspector from 'node:inspector'

const known = { assert, util: util.default ?? util, timers, 'timers/promises': timersPromises, fs, crypto, module, child_process: childProcess, worker_threads: workerThreads, inspector }
Object.defineProperty(globalThis, 'process', { value: process, writable: true, configurable: true })
globalThis.Buffer = Buffer
const set = (name, value) => { try { Object.defineProperty(process, name, { value, writable: true, configurable: true }) } catch {} }
set('platform', 'linux')
set('version', 'v26.0.0')
set('versions', { node: '26.0.0' })
set('argv', ['node', 'test'])
set('cwd', () => globalThis.__root)
set('getBuiltinModule', name => known[name.replace(/^node:/, '')])
