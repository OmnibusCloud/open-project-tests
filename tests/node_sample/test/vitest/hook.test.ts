import { readFileSync } from 'node:fs'
import { beforeAll, expect, it } from 'vitest'

let text = ''
beforeAll(() => { text = readFileSync('package.json', 'utf8') })
it('uses what a hook read', () => { expect(text).toContain('node-sample') })
