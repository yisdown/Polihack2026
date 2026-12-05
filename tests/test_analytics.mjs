import test from 'node:test';
import assert from 'node:assert/strict';
import {AnalyticsView} from '../app/static/js/analytics.js';

const elements=new Map();
const get=selector=>{
  if(!elements.has(selector))elements.set(selector,{
    textContent:'',value:'',children:[],replaceChildren(){this.children=[];this.value='';},
    append(child){this.children.push(child);if(this.children.length===1)this.value=child.value;}
  });
  return elements.get(selector);
};
globalThis.document={querySelector:get,createElement:()=>({value:'',textContent:''})};

test('analytics view renders measured values and labels unavailable data',async()=>{
  const session={id:'a'.repeat(32),status:'finished',started_at_ms:1000,duration_ms:2000,
    modes:['aim'],mode_changes:0,processed_frames:4,tracking_availability:.5,
    aim_ball_availability:.25,average_acquisition_ms:300,average_alignment_ms:null,
    average_confidence:.8,target_losses:1,median_processing_ms:20,p95_processing_ms:40,
    attempts:0,shot_accuracy:null};
  const view=new AnalyticsView(async()=>({ok:true,json:async()=>({sessions:[session]})}));
  await view.refresh();
  assert.equal(get('#analytics-frames').textContent,'4');
  assert.equal(get('#analytics-availability').textContent,'50.0%');
  assert.equal(get('#analytics-aim-ball').textContent,'25.0%');
  assert.equal(get('#analytics-acquisition').textContent,'300 ms');
  assert.equal(get('#analytics-alignment').textContent,'Unavailable');
  assert.equal(get('#analytics-accuracy').textContent,'Unavailable');
  assert.equal(get('#analytics-session-select').children.length,1);
  view.sessions=[];view.render();
  assert.equal(get('#analytics-frames').textContent,'—');
});

test('analytics error identifies an outdated server response',async()=>{
  globalThis.location={origin:'http://127.0.0.1:8001'};
  const view=new AnalyticsView(async()=>({ok:false,status:501}));
  await view.refresh();
  assert.match(get('#analytics-status').textContent,/127\.0\.0\.1:8001/);
  assert.match(get('#analytics-status').textContent,/HTTP 501/);
  delete globalThis.location;
});

test('default fetch keeps the browser global as its receiver',async()=>{
  const previous=globalThis.fetch;
  globalThis.fetch=function(url){
    assert.equal(this,globalThis);
    assert.equal(url,'/api/sessions');
    return Promise.resolve({ok:true,json:async()=>({sessions:[]})});
  };
  try{
    const view=new AnalyticsView();
    await view.refresh();
    assert.equal(get('#analytics-status').textContent,'No live sessions have been recorded yet.');
  }finally{globalThis.fetch=previous;}
});
