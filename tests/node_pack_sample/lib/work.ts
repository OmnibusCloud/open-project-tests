import { readFileSync } from 'node:fs'
import { EventEmitter } from 'node:events'
const Emitter = require('events')

export const twice = (value: number): number => value * 2
export const load = (): string => readFileSync(__filename, 'utf8')
export const words = (): string => 'by import.meta.url'
export const place = (): string => import.meta.url
export const heard = (): Promise<string> => new Promise(resolve => { const e: EventEmitter = new Emitter(); e.once('x', resolve); setTimeout(() => e.emit('x', 'heard'), 5) })
export const same = (): boolean => new Emitter() instanceof EventEmitter
