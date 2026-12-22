// Which packages from outside each test file needs to be loaded, by its imports and theirs, and whether any of them is compiled:
//
//   node tools/node_needs.mjs <root> <list of test files.json> <out.json> [<options for esbuild as JSON>]
//
// The imports are followed by esbuild (ESBUILD names its folder), which bundles nothing here but reads. The runner is not followed.
import fs from 'node:fs'
import path from 'node:path'
import { createRequire } from 'node:module'

const [root, list, out, more = '{}'] = process.argv.slice(2)
const esbuild = createRequire(import.meta.url)(process.env.ESBUILD || 'esbuild')
const RUNNERS = /^(vitest|vite-plus|uvu|mocha|ubqtest|node:test|test|@vitest\/[^/]+)(\/|$)/
const slash = p => p.replace(/\\/g, '/')

function packageOf (file) {
  const at = file.lastIndexOf('node_modules/')
  if (at < 0) return null
  const parts = file.slice(at + 13).split('/')
  return parts[0].startsWith('@') ? parts[0] + '/' + parts[1] : parts[0]
}

async function needs (name) {
  const compiled = new Set(), unknown = new Set()
  const watch = {
    name: 'watch',
    setup (build) {
      build.onResolve({ filter: RUNNERS }, a => ({ path: a.path, external: true }))
      build.onResolve({ filter: /.*/ }, async a => {
        if (a.pluginData === 'asked' || a.kind === 'entry-point') return
        const found = await build.resolve(a.path, { kind: a.kind, importer: a.importer, resolveDir: a.resolveDir, pluginData: 'asked', with: a.with })
        if (!found.errors.length) return found
        unknown.add(a.path)
        return { path: a.path, external: true }
      })
      build.onLoad({ filter: /\.(node|wasm)$/ }, a => { compiled.add(packageOf(slash(a.path)) ?? slash(path.relative(root, a.path))); return { contents: '' } })
      build.onLoad({ filter: /\.(css|scss|sass|less|svg|png|jpe?g|gif|webp|woff2?|ttf|eot|ico|md|mdx|txt|html|graphql|ya?ml)$/ }, () => ({ contents: '' }))
    }
  }
  try {
    const { metafile } = await esbuild.build({
      entryPoints: [path.resolve(root, name)], absWorkingDir: root, bundle: true, write: false, metafile: true, platform: 'node', format: 'esm', logLevel: 'silent',
      outfile: path.join(root, 'needs.out.js'), jsx: 'automatic', supported: { 'top-level-await': true }, plugins: [watch], ...JSON.parse(more)
    })
    const packages = new Map(), builtins = new Set()
    for (const [file, about] of Object.entries(metafile.inputs)) {
      const p = packageOf(slash(file))
      if (p) packages.set(p, (packages.get(p) ?? 0) + 1)
      for (const i of about.imports) if (i.external && !unknown.has(i.path) && !RUNNERS.test(i.path)) builtins.add(i.path.replace(/^node:/, ''))
    }
    return { packages: Object.fromEntries([...packages].sort()), compiled: [...compiled].sort(), builtins: [...builtins].sort(), unknown: [...unknown].sort(), bytes: Object.values(metafile.outputs)[0].bytes }
  } catch (e) {
    return { packages: {}, compiled: [...compiled], builtins: [], unknown: [...unknown], error: String(e.message).slice(0, 500) }
  }
}

const found = {}
for (const name of JSON.parse(fs.readFileSync(list, 'utf8'))) found[name] = await needs(name)
fs.writeFileSync(out, JSON.stringify(found))
const lost = Object.entries(found).filter(([, f]) => f.error)
console.log(`${Object.keys(found).length} test files, ${lost.length} could not be followed`)
for (const [name, f] of lost.slice(0, 5)) console.log(`${name}: ${f.error}`)
