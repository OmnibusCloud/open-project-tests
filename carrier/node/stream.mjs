import stream from 'readable-stream'
export const { Readable, Writable, Duplex, Transform, PassThrough, Stream, pipeline, finished, addAbortSignal, compose, destroy, isDisturbed, isErrored, isReadable, promises } = stream
export default Object.assign(stream.Stream ?? stream, stream)
