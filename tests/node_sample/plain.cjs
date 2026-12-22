// Puts a package from outside in its place, one that reads a file when it is asked.
const fs = require('node:fs')
fs.mkdirSync('node_modules/plain-package', { recursive: true })
fs.writeFileSync('node_modules/plain-package/index.js', "const fs = require('fs')\nmodule.exports = () => fs.readFileSync(__filename, 'utf8')\n")
