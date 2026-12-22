import { readFileSync } from 'node:fs'
import { expect, it } from 'vitest'

const text = readFileSync('package.json', 'utf8')
it('uses what was read at loading', () => { expect(text).toContain('node-sample') })
it.concurrent('side by side', async () => { await null; expect(1).toBe(1) })
