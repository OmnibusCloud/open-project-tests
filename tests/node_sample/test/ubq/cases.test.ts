import { assert, describe, test } from 'ubqtest'
import { cases } from '../cases.ts'

describe('cases', () => {
  for (const [name, run] of Object.entries(cases)) test(name, async () => { assert(await run()) })
  test('fails', () => { assert(false) })
  test('left out', { skip: 'not now' }, () => { assert(true) })
})
