// One test runs at a time: a store is held until what runs with it is done, also over an await.
export * from 'unenv/node/async_hooks'
export class AsyncLocalStorage {
  getStore () { return this.store }
  enterWith (store) { this.store = store }
  disable () { this.store = undefined }
  exit (fn, ...rest) { return this.run(undefined, fn, ...rest) }
  run (store, fn, ...rest) {
    const before = this.store
    this.store = store
    const back = () => { this.store = before }
    let result
    try { result = fn(...rest) } catch (e) { back(); throw e }
    if (typeof result?.then === 'function') return result.then(v => { back(); return v }, e => { back(); throw e })
    back()
    return result
  }
  static bind (fn) { return fn }
  static snapshot () { return (fn, ...rest) => fn(...rest) }
}
export default { AsyncLocalStorage }
