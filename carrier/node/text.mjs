// TextEncoder and TextDecoder: UTF-8, UTF-16LE and Latin-1, by the standard's rules for what is malformed.
class TextEncoder {
  get encoding () { return 'utf-8' }
  encode (text = '') {
    const out = []
    for (const char of String(text)) {
      let c = char.codePointAt(0)
      if (c >= 0xd800 && c < 0xe000) c = 0xfffd
      if (c < 0x80) out.push(c)
      else if (c < 0x800) out.push(c >> 6 | 0xc0, c & 63 | 128)
      else if (c < 0x10000) out.push(c >> 12 | 0xe0, c >> 6 & 63 | 128, c & 63 | 128)
      else out.push(c >> 18 | 0xf0, c >> 12 & 63 | 128, c >> 6 & 63 | 128, c & 63 | 128)
    }
    return Uint8Array.from(out)
  }
  encodeInto (text, into) {
    let read = 0, written = 0
    for (const char of text) {
      const bytes = this.encode(char)
      if (written + bytes.length > into.length) break
      into.set(bytes, written)
      written += bytes.length
      read += char.length
    }
    return { read, written }
  }
}

const NAMES = { 'utf-8': 'utf-8', utf8: 'utf-8', 'unicode-1-1-utf-8': 'utf-8', 'utf-16le': 'utf-16le', 'utf-16': 'utf-16le', 'ucs-2': 'utf-16le', 'utf-16be': 'utf-16be', latin1: 'windows-1252', 'iso-8859-1': 'windows-1252', ascii: 'windows-1252', 'us-ascii': 'windows-1252', 'windows-1252': 'windows-1252' }
const UPPER = [0x20ac, 0x81, 0x201a, 0x192, 0x201e, 0x2026, 0x2020, 0x2021, 0x2c6, 0x2030, 0x160, 0x2039, 0x152, 0x8d, 0x17d, 0x8f, 0x90, 0x2018, 0x2019, 0x201c, 0x201d, 0x2022, 0x2013, 0x2014, 0x2dc, 0x2122, 0x161, 0x203a, 0x153, 0x9d, 0x17e, 0x178]
class TextDecoder {
  constructor (label = 'utf-8', { fatal = false, ignoreBOM = false } = {}) {
    this.encoding = NAMES[String(label).trim().toLowerCase()]
    if (!this.encoding) throw new RangeError(`The "${label}" encoding is not supported`)
    this.fatal = fatal
    this.ignoreBOM = ignoreBOM
    this.kept = []
    this.begun = false
  }
  decode (input, { stream = false } = {}) {
    const given = input === undefined ? new Uint8Array() : ArrayBuffer.isView(input) ? new Uint8Array(input.buffer, input.byteOffset, input.byteLength) : new Uint8Array(input)
    const bytes = this.kept.length ? Uint8Array.from([...this.kept, ...given]) : given
    const codes = []
    this.kept = []
    const bad = () => { if (this.fatal) { this.kept = []; this.begun = false; throw Object.assign(new TypeError(`The encoded data was not valid for encoding ${this.encoding}`), { code: 'ERR_ENCODING_INVALID_ENCODED_DATA' }) } codes.push(0xfffd) }
    if (this.encoding === 'windows-1252') for (const b of bytes) codes.push(b >= 0x80 && b < 0xa0 ? UPPER[b - 0x80] : b)
    else if (this.encoding !== 'utf-8') {
      const unit = this.encoding === 'utf-16le' ? i => bytes[i] | bytes[i + 1] << 8 : i => bytes[i] << 8 | bytes[i + 1]
      let i = 0
      for (; i + 1 < bytes.length; i += 2) {
        const u = unit(i)
        if (u < 0xd800 || u >= 0xe000) { codes.push(u); continue }
        if (u < 0xdc00 && i + 3 >= bytes.length && stream) break
        const next = u < 0xdc00 && i + 3 < bytes.length ? unit(i + 2) : 0
        if (next >= 0xdc00 && next < 0xe000) { codes.push(0x10000 + (u - 0xd800 << 10) + next - 0xdc00); i += 2 } else bad()
      }
      if (i < bytes.length) { if (stream) this.kept = [...bytes.subarray(i)]; else bad() }
    } else {
      for (let i = 0; i < bytes.length;) {
        const b = bytes[i]
        if (b < 0x80) { codes.push(b); i++; continue }
        const length = b >= 0xc2 && b < 0xe0 ? 2 : b >= 0xe0 && b < 0xf0 ? 3 : b >= 0xf0 && b < 0xf5 ? 4 : 0
        if (!length) { bad(); i++; continue }
        let c = b & 0xff >> length + 1, n = 1
        for (; n < length && i + n < bytes.length; n++) {
          const x = bytes[i + n], low = n === 1 ? { 0xe0: 0xa0, 0xf0: 0x90 }[b] ?? 0x80 : 0x80, high = n === 1 ? { 0xed: 0x9f, 0xf4: 0x8f }[b] ?? 0xbf : 0xbf
          if (x < low || x > high) break
          c = c << 6 | x & 63
        }
        if (n === length) codes.push(c)
        else if (i + n === bytes.length && stream) { this.kept = [...bytes.subarray(i)]; break } else bad()
        i += n
      }
    }
    if (!this.begun && !this.ignoreBOM && this.encoding !== 'windows-1252' && codes[0] === 0xfeff) codes.shift()
    this.begun = stream && (this.begun || codes.length > 0)
    let text = ''
    for (let i = 0; i < codes.length; i += 4096) text += String.fromCodePoint(...codes.slice(i, i + 4096))
    return text
  }
}
if (!('TextEncoder' in globalThis)) Object.defineProperty(globalThis, 'TextEncoder', { value: TextEncoder, writable: true, configurable: true })
if (!('TextDecoder' in globalThis)) Object.defineProperty(globalThis, 'TextDecoder', { value: TextDecoder, writable: true, configurable: true })
