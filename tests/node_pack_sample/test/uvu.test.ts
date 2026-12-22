import { suite, test } from 'uvu'
import { equal, is } from 'uvu/assert'
import { cases } from './cases'

for (const [name, run] of Object.entries(cases)) test(name, async () => { is(await run(), true) })
test('same', () => {})
test('same', () => { equal([1], [2]) })
test.run()

const second = suite<{ hook: number }>('second', { hook: 0 })
second.before.each(context => { context.hook++ })
second('hook', context => { is(context.hook, 1) })
second.run()
