import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cases } from './cases'

let hook = 0
beforeEach(() => { hook++ })
afterEach(() => { vi.useRealTimers() })
describe('cases', () => {
  it.each(Object.keys(cases))('%s', async name => { expect(await cases[name]()).toBe(true) })
  it.each([{ a: 1, b: 2 }, { a: 2, b: 5 }])('$a and $b', ({ a, b }) => { expect(a * 2).toEqual(b) })
  it('hook', () => { expect(hook).toBe(1) })
  it('spies', () => { const f = vi.fn(() => 3); expect(f(1)).toBe(3); expect(f).toHaveBeenCalledWith(1) })
  it('a clock', () => { vi.useFakeTimers(); let done = false; setTimeout(() => { done = true }, 1000); vi.advanceTimersByTime(1000); expect(done).toBe(true) })
  it('a snapshot in line', () => { expect({ a: [1] }).toMatchInlineSnapshot(`
    {
      "a": [
        1,
      ],
    }
  `) })
  it('a wrong snapshot in line', () => { expect({ a: 1 }).toMatchInlineSnapshot(`2`) })
  it('a snapshot', () => { expect('text').toMatchSnapshot() })
  it('a wrong snapshot', () => { expect('other').toMatchSnapshot() })
  it('counts', () => { expect.assertions(1); expect(1).toBe(1) })
  it('counts wrong', () => { expect.assertions(2); expect(1).toBe(1) })
  it('slow', { timeout: 1 }, async () => { await new Promise(resolve => setTimeout(resolve, 50)); expect(1).toBe(1) })
  it('same', () => { expect(1).toBe(1) })
  it('same', () => { expect(1).toBe(2) })
})
