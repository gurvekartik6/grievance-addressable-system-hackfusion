// Verify static translation calls against all four regional catalogs.
const fs=require('node:fs'),path=require('node:path'),ts=require('typescript');
const root=path.resolve(__dirname,'..');
const {hasTranslation}=require('../lib/i18n.ts');
const keys=new Set(),missing=[],dynamic=new Set();
function collect(node,file){
 if(ts.isCallExpression(node)&&ts.isIdentifier(node.expression)){
  const name=node.expression.text;
  if(['tr','t','translate'].includes(name)){
   const arg=node.arguments[name==='tr'?1:0];
   if(arg){
    const visitKey=value=>{if(ts.isStringLiteral(value)||ts.isNoSubstitutionTemplateLiteral(value))keys.add(value.text);else if(ts.isConditionalExpression(value)){visitKey(value.whenTrue);visitKey(value.whenFalse)}else dynamic.add(file)};
    visitKey(arg);
   }
  }
 }
 ts.forEachChild(node,child=>collect(child,file));
}
function walk(dir){for(const entry of fs.readdirSync(dir,{withFileTypes:true})){const file=path.join(dir,entry.name);if(entry.isDirectory())walk(file);else if(/\.tsx$/.test(file))collect(ts.createSourceFile(file,fs.readFileSync(file,'utf8'),ts.ScriptTarget.Latest,true,ts.ScriptKind.TSX),path.relative(root,file))}}
walk(path.join(root,'app'));
for(const key of keys)for(const lang of ['hi','mr','gu','te'])if(!hasTranslation(lang,key))missing.push({lang,key});
console.log(JSON.stringify({staticKeys:keys.size,missingCount:missing.length,filesWithDynamicKeys:dynamic.size,missing},null,2));
// Dynamic database text, user content and conditional status codes require separate review.
// Report gaps without blocking unrelated fixes until the remaining dynamic catalog is verified.
if(process.argv.includes('--strict')&&missing.length)process.exitCode=1;
