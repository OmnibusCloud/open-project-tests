'use strict'
// Puts marks into a clone before its tests are run with probes/node_probe.cjs, so that they work under every runner and survive a build:
//
//   node tools/node_mark.cjs functions <root> <table.json>            a call at the head of every function of the project that has a branch
//   node tools/node_mark.cjs tests <root> <runner> <list of test files.json>   a line at the head and one at the end of every test file
//   node tools/node_mark.cjs uvu <root>                               uvu, which has no way to be told, is given one
//
// No line moves: everything is put into lines that are there. Needs the package typescript (TYPESCRIPT names its folder).
const fs = require('node:fs'), path = require('node:path'), { execFileSync } = require('node:child_process')
const { isTestFile } = require('../probes/node_probe.cjs')

function functions (root, table) {
  const ts = require(process.env.TYPESCRIPT || 'typescript'), S = ts.SyntaxKind, found = []
  const LOGICAL = new Set([S.AmpersandAmpersandToken, S.BarBarToken, S.QuestionQuestionToken, S.AmpersandAmpersandEqualsToken, S.BarBarEqualsToken, S.QuestionQuestionEqualsToken])
  const branches = n => ts.isIfStatement(n) || ts.isConditionalExpression(n) || ts.isIterationStatement(n, false) || ts.isCatchClause(n) || ts.isCaseClause(n) || (ts.isBinaryExpression(n) && LOGICAL.has(n.operatorToken.kind))
  const own = n => branches(n) || (ts.forEachChild(n, c => (ts.isFunctionLike(c) || ts.isClassLike(c) ? false : own(c)) || undefined) || false)

  const names = execFileSync('git', ['ls-files', '-z'], { cwd: root, maxBuffer: 1 << 28 }).toString().split('\0')
  for (const name of names) {
    if (!/\.[cm]?[jt]sx?$/.test(name) || /\.d\.[cm]?ts$/.test(name) || /(^|\/)(node_modules|dist|build|vendor|coverage)\//.test(name) || /\.min\.js$/.test(name) || isTestFile(name)) continue
    const file = path.join(root, name)
    if (!fs.lstatSync(file, { throwIfNoEntry: false })?.isFile()) continue
    const text = fs.readFileSync(file, 'utf8'), typed = /\.[cm]?tsx?$/.test(name)
    const tree = ts.createSourceFile(file, text, ts.ScriptTarget.Latest, true, /x$/.test(name) ? ts.ScriptKind.TSX : typed ? ts.ScriptKind.TS : ts.ScriptKind.JSX)
    if (tree.parseDiagnostics.length) continue
    const edits = [], call = n => `${typed ? '(globalThis as any)' : 'globalThis'}.__pf?.(${n})`
    const visit = node => {
      if (ts.isFunctionLike(node) && node.body && (ts.isBlock(node.body) ? node.body.statements.some(own) : own(node.body))) {
        const n = found.length
        found.push([name, tree.getLineAndCharacterOfPosition(node.getStart()).line + 1, nameOf(ts, node), true])
        if (ts.isBlock(node.body)) {
          let at = node.body.getStart() + 1
          for (const s of node.body.statements) { if (ts.isExpressionStatement(s) && ts.isStringLiteral(s.expression)) at = s.end; else break }
          edits.push([at, `;${call(n)};`])
        } else edits.push([node.body.getStart(), `(${call(n)}, (`], [node.body.end, '))'])
      }
      ts.forEachChild(node, visit)
    }
    visit(tree)
    if (!edits.length) continue
    let marked = text
    for (const [at, what] of edits.map((e, i) => [...e, i]).sort((a, b) => b[0] - a[0] || b[2] - a[2])) marked = marked.slice(0, at) + what + marked.slice(at)
    fs.writeFileSync(file, marked)
  }
  fs.writeFileSync(table, JSON.stringify(found))
  console.log(`${found.length} functions with a branch are marked`)
}

function nameOf (ts, node) {
  if (node.name) return node.name.getText()
  if (ts.isConstructorDeclaration(node)) return 'constructor'
  const above = node.parent
  return above && (ts.isVariableDeclaration(above) || ts.isPropertyAssignment(above) || ts.isPropertyDeclaration(above)) ? above.name.getText() : ''
}

function tests (root, runner, list) {
  for (const name of JSON.parse(fs.readFileSync(list, 'utf8'))) {
    const file = path.resolve(root, name)
    let text = fs.readFileSync(file, 'utf8')
    const g = /\.[cm]?tsx?$/.test(name) ? '(globalThis as any)' : 'globalThis', modules = /\.m[jt]s$/.test(name) || /^\s*(import|export)[\s{*]/m.test(text)
    const from = { vitest: 'vitest', 'vite-plus': 'vite-plus/test', 'node:test': 'node:test' }[runner]
    let head = `${g}.__probe?.loading(true);`
    if (from) {
      const hooks = modules ? `import { beforeEach as __pb, afterEach as __pa } from '${from}';` : `const { beforeEach: __pb, afterEach: __pa } = require('${from}');`
      const any = g === 'globalThis' ? 'c' : 'c: any'
      head = hooks + head + (runner === 'node:test'
        ? `__pb((${any}) => { ${g}.__probe?.begin(c.fullName ?? c.name, c.filePath) });__pa((${any}) => { ${g}.__probe?.end(c.fullName ?? c.name) });`
        : `__pb((${any}) => { const p = ${g}.__probe; p?.begin(...p.task(c)) });__pa((${any}) => { const p = ${g}.__probe; p?.end(p.task(c)[0]) });`)
    }
    const shebang = /^#!.*\n/.exec(text)?.[0] ?? ''
    text = shebang + (/^\s*(['"])use strict\1/.test(text) ? "'use strict';" : '') + head + text.slice(shebang.length) + `\n;${g}.__probe?.loading(false);\n`
    fs.writeFileSync(file, text)
  }
}

function uvu (root) {
  let changed = 0
  const look = folder => {
    for (const e of fs.readdirSync(folder, { withFileTypes: true })) {
      const at = path.join(folder, e.name)
      if (e.isDirectory()) { if (e.name !== '.git') look(at) } else if (/[\\/]uvu[\\/]dist[\\/]index\.m?js$/.test(at)) {
        const text = fs.readFileSync(at, 'utf8')
        const marked = text.replace('await test.handler(state);', 'await (globalThis.__probe ? globalThis.__probe.run(test.name, state.__suite__, () => test.handler(state)) : test.handler(state));')
          .replace('let name = group.shift();', 'let name = group.shift(); globalThis.__uvuFile = name;')
        if (marked !== text && !text.includes('__probe')) { fs.rmSync(at); fs.writeFileSync(at, marked); changed++ }   // pnpm links files into a store: a new file, not the store's
      }
    }
  }
  look(path.join(root, 'node_modules'))
  console.log(`${changed} files of uvu tell the probe`)
  if (!changed) process.exit(1)
}

const [what, root, ...rest] = process.argv.slice(2)
;({ functions, tests, uvu })[what](path.resolve(root), ...rest)
