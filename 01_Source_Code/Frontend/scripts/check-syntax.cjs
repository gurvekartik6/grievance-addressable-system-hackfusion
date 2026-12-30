// Fail early on malformed TypeScript/JSX before Next.js starts its production build.
const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');
let count = 0;
let errors = 0;
function walk(dir) {
  for (const entry of fs.readdirSync(dir, {withFileTypes:true})) {
    const file = path.join(dir, entry.name);
    if (entry.isDirectory()) walk(file);
    else if (entry.isFile() && /\.tsx?$/.test(file)) {
      count++;
      const source = ts.createSourceFile(file, fs.readFileSync(file, 'utf8'), ts.ScriptTarget.Latest, true,
        file.endsWith('.tsx') ? ts.ScriptKind.TSX : ts.ScriptKind.TS);
      for (const d of source.parseDiagnostics) {
        errors++;
        const pos = source.getLineAndCharacterOfPosition(d.start ?? 0);
        console.error(file + ':' + (pos.line+1) + ':' + (pos.character+1) + ' ' + ts.flattenDiagnosticMessageText(d.messageText, '\n'));
      }
    }
  }
}
for (const root of ['app','lib']) walk(path.join(__dirname,'..',root));
console.log('Syntax checked: '+count+' files; '+errors+' errors.');
if (errors) process.exitCode=1;
