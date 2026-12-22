import { add, describe, now, run } from './runner.mjs'
import { asked } from './answer.mjs'
const begun = []
export function suite (title = '', state = {}) {
  let mine
  describe(title, () => { mine = now() }, null)
  Object.assign(mine.context, state)
  const within = f => (...given) => { begun.push([mine, f, given]) }
  const test = within((s, ...given) => add(...given, { suite: s }))
  test.only = test
  test.skip = () => {}
  for (const [name, at] of [['before', 'before'], ['after', 'after']]) {
    test[name] = f => { mine[at].push(f) }
    test[name].each = f => { mine[at + 'Each'].push(f) }
  }
  test.run = () => {}
  return test
}
export const test = suite()
export const exec = async () => ({ errors: false, done: 0, total: 0, skips: 0 })
export function go (file) {
  for (const [mine, f, given] of begun) f(mine, ...given)
  // Some of its versions name a suite without a title by its file.
  const name = asked(), twice = `${file} > ${file} > `
  return run(name.startsWith(twice) ? name.slice(file.length + 3) : name, { joined: n => [file, ...n].join(' > '), given: t => [t.suite.context] })
}
