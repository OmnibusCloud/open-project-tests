// Puts a test file of a TypeScript project, all it imports and a small runner into one program for the sandbox's QuickJS:
//
//   node tools/node_pack.mjs <root> <files.json> <out folder>
//
// files.json lists [{ file, runner, name?, options?, env?, tsconfig? }]: the file from the root, its runner, the file as the runner names it, options for
// esbuild, the settings it runs with, and the tsconfig.json by which ts-node compiles the project, when it is ts-node that does.
// Leaves <number>.js for each and packed.json, which says how long each is or why there is none. The packages of the carrier lie in TOOLS.
import fs from 'node:fs'
import path from 'node:path'
import { builtinModules, createRequire } from 'node:module'
import { pathToFileURL } from 'node:url'

const [root, list, out] = process.argv.slice(2).map(p => path.resolve(p))
const TOOLS = path.resolve(process.env.TOOLS || '/tmp/tools'), CARRIER = path.join(import.meta.dirname, '..', 'carrier', 'node')
const tools = createRequire(path.join(TOOLS, 'x.js'))
const esbuild = tools('esbuild')
const { defineEnv } = await import(pathToFileURL(path.join(TOOLS, 'node_modules', 'unenv', 'dist', 'index.mjs')))
const { alias } = defineEnv({ nodeCompat: true }).env
const BUILTIN = new Set(builtinModules.map(m => m.replace(/^node:/, '')).concat('sqlite', 'test'))
const RUNNERS = { vitest: 'vitest.mjs', 'vite-plus': 'vitest.mjs', mocha: 'mocha.mjs', uvu: 'uvu.mjs', 'node:test': 'node_test.mjs', ubq: 'ubqtest.mjs' }
const OWN = { async_hooks: 'async_hooks.mjs', events: 'events.mjs', stream: 'stream.mjs' }
const GUEST_ROOT = '/project'
const LOADERS = { '.ts': 'ts', '.mts': 'ts', '.cts': 'ts', '.tsx': 'tsx', '.jsx': 'jsx', '.js': 'jsx', '.mjs': 'js', '.cjs': 'js' }

/** Compiles a file as ts-node would: by the project's own TypeScript and its own settings, into CommonJS. */
function compiler (tsconfig) {
  const ts = createRequire(path.join(root, 'x.js'))('typescript'), at = path.join(root, tsconfig)
  const { options } = ts.parseJsonConfigFileContent(ts.readConfigFile(at, ts.sys.readFile).config, ts.sys, path.dirname(at))
  Object.assign(options, { module: ts.ModuleKind.CommonJS, sourceMap: false, inlineSourceMap: false, declaration: false, noEmit: false })
  return (text, file) => /\.[cm]?tsx?$/.test(file) || options.allowJs ? ts.transpileModule(text, { compilerOptions: options, fileName: file }).outputText : text
}

const carry = (runner, compile) => ({
  name: 'carry',
  setup (build) {
    const at = (p, a) => build.resolve(p, { kind: a.kind, resolveDir: TOOLS, pluginData: 'asked' })
    build.onResolve({ filter: /^qjs:/ }, a => ({ path: a.path, external: true }))
    build.onResolve({ filter: /^events-itself$/ }, a => at('events/', a))
    build.onResolve({ filter: /^ubqtest-itself$/ }, a => build.resolve('ubqtest', { kind: a.kind, resolveDir: root, pluginData: 'asked' }))
    build.onResolve({ filter: /^(vitest|vite-plus\/test|@vitest\/(expect|spy|snapshot|runner))$/ }, a => a.pluginData === 'asked' ? undefined : a.path.startsWith('@') ? at(a.path, a) : { path: path.join(CARRIER, 'vitest.mjs') })
    build.onResolve({ filter: /^(mocha|uvu|ubqtest)$/ }, a => a.pluginData === 'asked' ? undefined : { path: path.join(CARRIER, a.path + '.mjs') })
    build.onResolve({ filter: /.*/ }, a => {
      if (a.pluginData === 'asked') return
      const name = a.path.replace(/^node:/, '')
      if (a.path === 'node:test') return { path: path.join(CARRIER, 'node_test.mjs') }
      // Of a name both have, Node's own is meant, as Node itself decides.
      if (BUILTIN.has(name) && !a.path.endsWith('/') && a.kind === 'require-call') return { path: a.path, namespace: 'required', pluginData: a.importer }
      if (BUILTIN.has(name) && !a.path.endsWith('/')) return OWN[name] ? { path: path.join(CARRIER, OWN[name]) } : alias[a.path] ? at(alias[a.path], a) : { path: a.path, namespace: 'absent' }
      if (/^unenv\//.test(a.path) || (a.importer.startsWith(CARRIER) && !/^[./]/.test(a.path))) return at(a.path, a)
    })
    // What is required gets what Node would give: the function or the object itself, not a module around it.
    build.onLoad({ filter: /.*/, namespace: 'required' }, a => ({ contents: `import * as all from ${JSON.stringify(a.path)}; module.exports = all.default ?? all`, resolveDir: root }))
    build.onLoad({ filter: /.*/, namespace: 'absent' }, a => ({ contents: `module.exports = new Proxy({}, { get: (_, name) => { if (typeof name === 'string' && name !== '__esModule') throw new Error('${a.path} is not in the sandbox: ' + name) } })` }))
    build.onLoad({ filter: /\.(css|scss|sass|less|svg|png|jpe?g|gif|webp|woff2?|ttf|eot|ico)$/ }, () => ({ contents: '' }))
    // A runner's limit of time says how fast its machine is. Here the sandbox's fuel is the limit.
    build.onLoad({ filter: /@vitest[\\/]runner[\\/]dist[\\/].*\.js$/ }, async a => {
      const text = await fs.promises.readFile(a.path, 'utf8')
      return { contents: text.replace(/(function withTimeout\(fn, timeout[^{]*\{)/, '$1 return fn;') }
    })
    // A file is told the place it would have in the project.
    build.onLoad({ filter: /\.[cm]?[jt]sx?$/ }, async a => {
      const inside = path.relative(root, a.path).split(path.sep).join('/')
      if (inside.startsWith('..')) return
      let text = await fs.promises.readFile(a.path, 'utf8')
      if (inside.includes('node_modules/') && !/import\.meta\.|__filename|__dirname/.test(text)) return
      const place = `${GUEST_ROOT}/${inside}`, loader = LOADERS[path.extname(a.path)]
      text = text.replace(/\bimport\.meta\.(url|filename|dirname)\b/g, '__its_$1')   // a name, for the words may stand in a string as well
      const folder = path.posix.dirname(place)
      const names = Object.entries({ __filename: place, __dirname: folder, __its_url: 'file://' + place, __its_filename: place, __its_dirname: folder }).filter(([n]) => new RegExp(`(?<![\\w$.])${n}\\b`).test(text) && !new RegExp(`(const|let|var|function|class) +${n}\\b`).test(text))
      if (compile && !inside.includes('node_modules/')) text = compile(text, a.path)
      // A name put together from pieces to hide it from a packer.
      text = text.replace(/\brequire\(((?:"[^"\n]*"\s*\+\s*)+"[^"\n]*")\)/g, (_, pieces) => `require(${JSON.stringify([...pieces.matchAll(/"([^"\n]*)"/g)].map(m => m[1]).join(''))})`)
      // A file that both imports and sets module.exports is one that the project turns into CommonJS before it runs.
      if (/\bmodule\.exports\b/.test(text) && /^\s*(import|export)\b/m.test(text)) text = (await esbuild.transform(text, { format: 'cjs', loader, sourcefile: a.path, jsx: 'automatic' })).code
      if (!names.length) return { contents: text, loader }
      const [, first = '', rest] = /^(#!.*\n)?([^]*)$/.exec(text), strict = /^\s*(['"])use strict\1/.test(rest) ? '"use strict";' : ''
      return { contents: `${first}${strict}var ${names.map(([n, v]) => `${n} = ${JSON.stringify(v)}`).join(', ')};${rest}`, loader }
    })
  }
})

async function pack ({ file, runner, name = file, options = {}, env = {}, tsconfig }) {
  const saved = path.join(root, path.dirname(file), '__snapshots__', path.basename(file) + '.snap')
  const from = p => JSON.stringify(p.split(path.sep).join('/'))
  const entry = `import ${from(path.join(CARRIER, 'web.mjs'))}
import ${from(path.join(CARRIER, 'node.mjs'))}
import { failed } from ${from(path.join(CARRIER, 'answer.mjs'))}
import * as runner from ${from(path.join(CARRIER, RUNNERS[runner]))}
globalThis.__root = ${JSON.stringify(GUEST_ROOT)}
Object.assign(process.env, ${JSON.stringify(env)})
const load = () => import(${from(path.join(root, file))})
// Nothing waits at the program's top: while something does, QuickJS looks at its timers after every step of a promise and fires them before the promises that are ready.
const all = async () => {
  runner.at?.(${JSON.stringify(name)})
  ${runner.startsWith('vit') ? `await runner.go(${JSON.stringify(name)}, load, ${JSON.stringify(fs.existsSync(saved) ? fs.readFileSync(saved, 'utf8') : null)})` : `await load(); await runner.go(${JSON.stringify(name)})`}
}
all().catch(failed)
`
  const { outputFiles: [made] } = await esbuild.build({
    stdin: { contents: entry, resolveDir: root, sourcefile: 'entry.mjs' }, absWorkingDir: root, bundle: true, write: false, platform: 'node', format: 'esm', target: 'es2023', logLevel: 'silent', treeShaking: true, legalComments: 'none',
    outfile: path.join(root, 'program.js'), jsx: 'automatic', supported: { 'top-level-await': true }, define: { 'process.env.NODE_ENV': '"test"', 'import.meta.vitest': 'undefined' }, minifySyntax: false, minifyWhitespace: true, plugins: [carry(runner, tsconfig && compiler(tsconfig))], ...options
  })
  return made.text
}

fs.mkdirSync(out, { recursive: true })
const said = []
for (const [i, asked] of JSON.parse(fs.readFileSync(list, 'utf8')).entries()) {
  try {
    const text = await pack(asked)
    fs.writeFileSync(path.join(out, `${i}.js`), text)
    said.push({ file: asked.file, characters: text.length })
  } catch (e) {
    said.push({ file: asked.file, error: (e.errors?.slice(0, 5).map(x => `${x.text} (${x.location?.file ?? ''}:${x.location?.line ?? ''})`).join('; ') || String(e.stack ?? e)).slice(0, 1500) })
  }
}
fs.writeFileSync(path.join(out, 'packed.json'), JSON.stringify(said, null, 1))
for (const s of said) console.log(`${s.file}: ${s.error ?? `${s.characters} characters`}`)
