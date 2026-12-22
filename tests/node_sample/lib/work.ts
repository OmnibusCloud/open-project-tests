import { readFileSync } from 'node:fs'

export function pick (value: number): string {
  'use strict'
  if (value > 1) return 'many'
  return 'one'
}
export const short = (value?: number) => value ?? 7
export const nested = (values: number[]) => values.map(v => v > 1 ? v : 1)
export function plain (value: number): number { return value + 1 }
export class Holder {
  value: number
  constructor (value: number) { this.value = value || 1 }
  get twice (): number { return this.value ? this.value * 2 : 0 }
}
export function load (path: string): string {
  try { return readFileSync(path, 'utf8') } catch { return '' }
}
