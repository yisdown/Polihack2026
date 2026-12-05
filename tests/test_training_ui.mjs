import test from 'node:test';
import assert from 'node:assert/strict';

const canvasContext=new Proxy({}, {get:(target,key)=>target[key]??(()=>{})});
class Element {
  constructor(){
    this.textContent='';this.checked=false;this.value='';this.disabled=false;this.dataset={};
    this.classList={toggle(){},add(){},remove(){}};
    this.listeners=new Map();this.width=800;this.height=450;
  }
  getContext(){return canvasContext;}
  addEventListener(name,callback){this.listeners.set(name,callback);}
  fire(name){this.listeners.get(name)?.({target:this});}
}
const elements=new Map();
const element=selector=>{
  if(!elements.has(selector))elements.set(selector,new Element());
  return elements.get(selector);
};
const actions=new Map();
for(const name of ['start','advance','confirm','end','set-stage','success','miss']){
  const button=new Element();button.dataset.trainingAction=name;actions.set(name,button);
}
const stages=[new Element(),new Element()];
globalThis.document={
  querySelector:element,
  querySelectorAll:selector=>selector==='[data-training-action]'?[...actions.values()]:
    selector==='[data-training-stage]'?stages:[],
  addEventListener(){}
};
globalThis.window={addEventListener(){}};
globalThis.fetch=async()=>({json:async()=>({live_vision:true,goal_vision:true,detector:'yolo',model_name:'test.pt'})});
await import('../app/static/js/app.js');

test('coach controls render stage and gate manual shot recording',()=>{
  assert.equal(actions.get('start').disabled,true);
  const presence=element('#coach-present');presence.checked=true;presence.fire('change');
  assert.equal(actions.get('start').disabled,false);
  actions.get('start').fire('click');
  assert.equal(stages[0].textContent,'Find ball');
  assert.equal(stages[1].textContent,'Find ball');
  assert.equal(actions.get('success').disabled,true);
  for(let i=0;i<4;i++)actions.get('advance').fire('click');
  assert.equal(stages[0].textContent,'Await coach confirmation');
  assert.equal(actions.get('confirm').disabled,false);
  actions.get('confirm').fire('click');
  assert.equal(actions.get('success').disabled,false);
  actions.get('success').fire('click');
  assert.equal(element('#training-attempts').textContent,'1');
  assert.equal(element('#training-successes').textContent,'1');
  assert.equal(actions.get('success').disabled,true);
  presence.checked=false;presence.fire('change');
  assert.equal(stages[0].textContent,'Idle');
});
