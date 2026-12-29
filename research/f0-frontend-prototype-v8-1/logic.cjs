const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict')
const html=fs.readFileSync(__dirname+'/ForgeLab-F0-V8.html','utf8')
const code=html.split('<script>')[1].split('</script>')[0]
const nodes={},tasks=new Map();let n=0
class Element {
 constructor(id){this.id=id;this.value='';this.dataset={};this.children=[];this.classList={add(){},toggle(){}}}
 append(...x){this.children.push(...x)} add(x){if(!this.children.length)this.value=x.value;this.append(x)}
 replaceChildren(...x){this.children=x} setAttribute(k,v){this[k]=v}
 querySelector(){return new Element()} querySelectorAll(){return []}
 addEventListener(){} focus(){document.activeElement=this} close(){this.open=false} showModal(){this.open=true}
}
for(const [,id] of html.split('<script>')[0].matchAll(/\bid="([^"]+)"/g)){assert(!nodes[id],id);nodes[id]=new Element(id)}
nodes.resultFilter.value='all'
const document=new Element()
Object.assign(document,{documentElement:new Element(),getElementById:id=>{assert(nodes[id],id);return nodes[id]},createElement:()=>new Element()})
const ctx={assert,document,Blob,Option:class{constructor(t,v){this.value=v}},window:{matchMedia:()=>({matches:false}),addEventListener(){},scrollTo(){}},location:{hash:''},history:{replaceState(){},pushState(){}},setTimeout:f=>{tasks.set(++n,f);return n},clearTimeout:id=>tasks.delete(id),drain:()=>{while(tasks.size){const [k,f]=tasks.entries().next().value;tasks.delete(k);f()}},console}
vm.runInNewContext(code+'\n'+`
assert.equal(labs.length,5);assert.equal($('labGrid').children.length,5)
assert.equal(records.length,0)
for(let name of routes.filter(x=>x!=='workspace'))changePage(name)
for(const l of labs){
 selectLab(l.id);assert.equal($('source').readOnly,l!==labs[0]);assert.equal(l.editable_files.length,l===labs[0]?1:0)
 for(const k of ['manifest_sha256','artifact_sha256','base_module_sha256'])assert.match(l[k],/^[a-f0-9]{64}$/)
 for(const [mode,end] of Object.entries({stop:'cancelled',failure:'failed',timeout:'timeout',success:'succeeded'})){
  $('scenario').value=mode;const count=records.length;begin();const token=generation;begin();assert.equal(token,generation)
  selectLab(labs.find(x=>x!==l).id);assert.equal(current,l)
  if(mode==='stop')$('stop').onclick();drain();finish('failed','late',token)
  assert.equal(records.length,count+1);assert.equal(records[0].state,end)
  review();assert.equal(page,'evidence');assert.equal(evidenceSelection,records[0].id);changePage('workspace')
 }
 console.log(l.id,l.rev,'4 scenarios OK')
}
$('byLab').value=labs[0].id;$('resultFilter').value='failed';assert.equal(evidenceList().length,1)
selectLab(labs[0].id);$('source').value='draft';$('source').oninput();$('saveDraft').onclick()
selectLab(labs[1].id);selectLab(labs[0].id);assert.equal($('source').value,'draft')
requestReset();confirmReset();assert.equal($('source').value,demoSource)
$("source").value="unsaved";$("source").oninput();$("failSave").checked=true;$("saveDraft").onclick();assert.equal(session().saved,demoSource);assert.equal(session().draft,"unsaved");$("failSave").checked=false;$("saveDraft").onclick();assert.equal(session().saved,"unsaved")
theme(true);assert.equal(document.documentElement.dataset.theme,'dark');theme(false);assert.equal(document.documentElement.dataset.theme,'light')
console.log('PASS · Node DOM doubles only · no layout or Guest')
`,ctx)
