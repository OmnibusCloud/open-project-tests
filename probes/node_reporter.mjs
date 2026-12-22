// A reporter of node:test that writes one line for every test: its full name, its file and how it ended.
export default async function * report (source) {
  const names = new Map()   // file -> the names above, by nesting
  for await (const { type, data } of source) {
    if (type === 'test:start') {
      const above = names.get(data.file) ?? []
      above.length = data.nesting
      above[data.nesting] = data.name
      names.set(data.file, above)
    } else if (type === 'test:pass' || type === 'test:fail') {
      const above = (names.get(data.file) ?? []).slice(0, data.nesting)
      if (data.details?.type === 'suite') continue
      const outcome = data.skip !== undefined || data.todo !== undefined ? 'skipped' : type === 'test:pass' ? 'passed' : 'failed'
      yield JSON.stringify({ test: [...above, data.name].join(' > '), file: data.file, outcome }) + '\n'
    }
  }
}
