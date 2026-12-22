import { test } from 'uvu'
import { ok } from 'uvu/assert'
import { cases } from '../cases'

for (const [name, run] of Object.entries(cases)) test(name, async () => { ok(await run()) })
test('fails', () => { ok(false) })
test.run()
