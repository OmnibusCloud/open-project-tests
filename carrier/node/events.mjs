// Node's EventEmitter may be called without "new", and much of what is written for Node does so; unenv's may not.
import EventEmitter from 'events-itself'
import * as more from 'unenv/node/events'
export const { once, defaultMaxListeners } = EventEmitter
export const { on, getEventListeners, getMaxListeners, setMaxListeners, addAbortListener, errorMonitor, captureRejectionSymbol, EventEmitterAsyncResource } = more
for (const [name, value] of Object.entries({ on, getEventListeners, getMaxListeners, setMaxListeners, addAbortListener, errorMonitor, captureRejectionSymbol, EventEmitterAsyncResource })) if (!(name in EventEmitter)) EventEmitter[name] = value
export { EventEmitter }
export default EventEmitter
