// How a program says that its test passed: the one word, and nothing else, on its output.
import * as std from 'qjs:std'
export const asked = () => scriptArgs[scriptArgs.length - 1]
export function passed () { std.out.puts('passed\n'); std.out.flush(); std.exit(0) }
export function failed (why) {
  std.err.puts('NOT PASSED: ' + (why instanceof Error || why?.stack ? `${why.name}: ${why.message}\n${why.stack}` : typeof why === 'string' ? why : JSON.stringify(why)) + '\n')
  std.err.flush()
  std.exit(1)
}
/** The asked name and which of its bearers in the file is meant. */
export function which (name) {
  const [, plain, number] = /^(.*?)(?: #(\d+))?$/s.exec(name)
  return [plain, Number(number ?? 1)]
}
