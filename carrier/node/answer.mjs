// How a program says that its test passed: the one word, and nothing else, on its output.
import * as std from 'qjs:std'
/** The program's arguments: the name of the test, and its place among the tests of its file with how many those are ("3/20"). */
export const asked = () => scriptArgs[scriptArgs.length - 2]
/** The test at the asked place, when the file has as many here as it had there, or had them several times over. Runners of other versions put values into names otherwise. */
export function placed (tests) {
  const [place, count] = scriptArgs[scriptArgs.length - 1].split('/').map(Number)
  return count && tests.length && count % tests.length === 0 ? tests[place % tests.length] : undefined
}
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
