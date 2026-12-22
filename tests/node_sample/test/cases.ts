// The same cases for every runner. tests/check_node_probe.py knows what each must be said to touch.
import fs, { readFileSync } from 'node:fs'
import http from 'node:http'
import { spawnSync } from 'node:child_process'
import { createHash, randomUUID } from 'node:crypto'
import { join } from 'node:path'
import { Worker } from 'node:worker_threads'
import { Holder, load, nested, pick, plain, short } from '../lib/work.ts'

const here = join(process.cwd(), 'package.json')
export const cases: Record<string, () => unknown> = {
  'nothing': () => pick(2) + join('a', 'b'),
  'an arrow': () => short(),
  'an arrow in a function': () => nested([1, 2]),
  'no branch': () => plain(1),
  'a class': () => new Holder(2).twice,
  'reads': () => readFileSync(here, 'utf8'),
  'reads through the project': () => load(here),
  'looks': () => fs.existsSync(here),
  'reads later': async () => { await null; return await fs.promises.readFile(here) },
  'writes': () => { fs.writeFileSync(join(process.cwd(), 'written.txt'), 'x'); return 1 },
  'a server': () => { http.createServer().close(); return 1 },
  'asks the network': async () => { try { await fetch('http://127.0.0.1:9/') } catch { return 1 } },
  'a process': () => spawnSync('true').status === 0,
  'a thread': async () => { const w = new Worker('', { eval: true }); await new Promise(resolve => w.on('exit', resolve)); return 1 },
  'a hash': () => createHash('sha256').update('x').digest('hex'),
  'chance': () => randomUUID() + Math.random(),
  'the clock': () => Date.now(),
  'WebAssembly': () => WebAssembly.validate(new Uint8Array(8)) === false,
  'a package': () => require_('plain-package')()
}
import { createRequire } from 'node:module'
const require_ = createRequire(join(process.cwd(), 'x.js'))
