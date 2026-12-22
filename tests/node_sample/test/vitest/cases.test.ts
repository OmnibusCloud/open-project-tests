import { describe, expect, it } from 'vitest'
import { cases } from '../cases'

describe('cases', () => {
  it.each(Object.keys(cases))('%s', async name => { expect(await cases[name]()).toBeTruthy() })
  it('fails', () => { expect(1).toBe(2) })
  it.skip('left out', () => {})
})
