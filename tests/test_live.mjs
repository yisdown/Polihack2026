import test from 'node:test';
import assert from 'node:assert/strict';
import {LiveAssistant,ballSizeCue} from '../app/static/js/live.js';
import {RateMeter} from '../app/static/js/metrics.js';

const context={clearRect(){},strokeRect(){},fillText(){},setLineDash(){}};
const elements=new Map();
globalThis.document={querySelector(selector){
  if(!elements.has(selector))elements.set(selector,{textContent:'',style:{},checked:false,
    getContext(){return context;}});
  return elements.get(selector);
}};

test('rate meter uses monotonic sample intervals',()=>{
  const meter=new RateMeter();
  meter.mark(1000);meter.mark(1125);meter.mark(1250);
  assert.equal(meter.rate(),8);
  meter.reset();assert.equal(meter.rate(),null);
});

test('apparent ball size uses image dimensions and rejects invalid boxes',()=>{
  assert.equal(ballSizeCue([0,0,20,20],400,400),Math.max(0,(.05-.035)/.185));
  assert.ok(ballSizeCue([0,0,100,100],400,400)>ballSizeCue([0,0,20,20],400,400));
  assert.equal(ballSizeCue([0,0,0,0],400,400),null);
});

test('portrait preview maps a raw frame box through letterbox offsets and DPR',()=>{
  const live=new LiveAssistant();live.running=true;live.staleMs=500;
  const previousDpr=globalThis.devicePixelRatio;
  const previousStyle=globalThis.getComputedStyle;
  const previousStroke=context.strokeRect;
  const strokes=[];
  globalThis.devicePixelRatio=2;
  globalThis.getComputedStyle=()=>({objectFit:'contain'});
  live.preview.getBoundingClientRect=()=>({width:360,height:640});
  context.strokeRect=(...args)=>strokes.push(args);
  try{
    const target={bbox:[10,10,40,40],raw_bbox:[100,100,200,200],confidence:.8,direction:'left',pan:-.7,fresh:true};
    live.render({frame_width:640,frame_height:360,status:'tracking',target,track:null,
      target_lost_event:false,detection_age_ms:0},{width:640,height:360});
    assert.deepEqual(strokes.at(-1),[56.25,275,56.25,56.25]);
    assert.equal(live.overlay.width,720);
    assert.equal(live.overlay.height,1280);
  }finally{
    live.stop();context.strokeRect=previousStroke;
    globalThis.devicePixelRatio=previousDpr;globalThis.getComputedStyle=previousStyle;
  }
});

test('normal throttling schedules a retry without error or target loss',async()=>{
  const live=new LiveAssistant();live.running=true;live.runId=1;
  live.camera={capture(){return {image:'jpeg',width:640,height:360};}};
  live.socket={closed:false,send:async()=>({status:'throttled',next_frame_after_ms:60})};
  let scheduled=0;live.schedule=()=>scheduled++;
  await live.loop(1);
  assert.equal(live.throttled,1);
  assert.equal(live.losses,0);
  assert.equal(scheduled,1);
  assert.notEqual(document.querySelector('#live-status-pill').textContent,'ERROR');
});

test('mismatched backend frame dimensions stop guidance before drawing',async()=>{
  const live=new LiveAssistant();live.running=true;live.runId=1;
  let drawn=false;live.render=()=>{drawn=true;};
  live.camera={capture:()=>({image:'jpeg',width:640,height:360}),stop(){}};
  live.socket={closed:false,send:async()=>({frame_id:1,frame_width:360,frame_height:640,status:'tracking'}),close(){}};
  await live.loop(1);
  assert.equal(drawn,false);
  assert.equal(live.running,false);
  assert.equal(document.querySelector('#live-status-pill').textContent,'ERROR');
});

test('processed-frame decode delay cannot revive a stale target',async()=>{
  const live=new LiveAssistant();live.running=true;live.runId=1;live.staleMs=50;
  const checkbox=document.querySelector('#live-show-processed');checkbox.checked=true;
  live.camera={capture:()=>({image:'jpeg',width:640,height:360}),stop(){}};
  live.socket={closed:false,send:async()=>({frame_id:1,frame_width:640,frame_height:360,status:'tracking',
    target:{bbox:[10,10,40,40],confidence:.8,direction:'left',fresh:true},detection_age_ms:0}),close(){}};
  let decoded=false;
  live.processedImage.decode=()=>new Promise(resolve=>setTimeout(()=>{decoded=true;resolve();},70));
  live.processedImage.removeAttribute=()=>{};
  live.preview.classList={add(){},remove(){}};
  live.updateDebugState=()=>{};live.schedule=()=>{};
  await live.loop(1);
  assert.equal(decoded,true);
  assert.equal(document.querySelector('#live-direction').textContent,'—');
  assert.equal(document.querySelector('#live-status-pill').textContent,'TEMPORARILY UNAVAILABLE');
  checkbox.checked=false;live.stop();
});

test('slow response suppresses live audio and records a distinct timing reason',async()=>{
  const calls=[];
  const audio={setTarget:value=>calls.push(value),stop(){}};
  const live=new LiveAssistant(audio);live.running=true;live.runId=1;live.staleMs=20;
  live.camera={capture:()=>({image:'jpeg',width:640,height:360}),stop(){}};
  live.socket={closed:false,send:()=>new Promise(resolve=>setTimeout(()=>resolve({frame_id:1,
    frame_width:640,frame_height:360,status:'tracking',target:{bbox:[10,10,40,40],
    confidence:.8,direction:'left',fresh:true},detection_age_ms:0}),30)),close(){}};
  live.schedule=()=>{};
  await live.loop(1);
  assert.equal(document.querySelector('#live-status-pill').textContent,'TEMPORARILY UNAVAILABLE');
  assert.equal(live.watchdogReason,'late_response');
  assert.equal(live.diagnosticEntries.at(-1).outcome,'late_response');
  assert.equal(JSON.stringify(live.diagnosticEntries).includes('"image"'),false);
  assert.deepEqual(calls.at(-1),null);
  live.stop();
});

test('one temporary miss is not a loss event; genuine loss counts once',()=>{
  const live=new LiveAssistant();
  const frame={width:640,height:360};
  live.render({status:'tracking',target:null,track:{bbox:[10,10,40,40],age_ms:125,
    last_direction:'left',last_confidence:.5},target_lost_event:false,detection_age_ms:125},frame);
  assert.equal(live.losses,0);
  assert.equal(document.querySelector('#live-direction').textContent,'LAST LEFT');
  const lost={status:'target_lost',target:null,track:null,target_lost_event:true,detection_age_ms:501};
  live.render(lost,frame);
  live.render({...lost,target_lost_event:false},frame);
  assert.equal(live.losses,1);
  assert.equal(document.querySelector('#live-direction').textContent,'—');
});

test('duplicate loop and late response cannot restart a stopped run',async()=>{
  const live=new LiveAssistant();live.running=true;live.runId=7;
  let captures=0,resolveFrame;
  live.camera={capture(){captures++;return {image:'jpeg',width:640,height:360};},stop(){}};
  live.socket={closed:false,send:()=>new Promise(resolve=>{resolveFrame=resolve;}),close(){}};
  let schedules=0;live.schedule=()=>schedules++;
  const first=live.loop(7);
  await live.loop(7);
  assert.equal(captures,1);
  assert.equal(live.dropped,1);
  live.stop();
  resolveFrame({frame_id:1,status:'searching',target:null,next_frame_after_ms:100});
  await first;
  assert.equal(schedules,1);
});

test('frontend clears direction when messages become stale',async()=>{
  const live=new LiveAssistant();live.running=true;live.runId=9;live.staleMs=10;
  live.render({status:'tracking',target:{bbox:[10,10,40,40],confidence:.8,direction:'left',fresh:true},
    track:null,target_lost_event:false,detection_age_ms:0},{width:640,height:360});
  assert.equal(document.querySelector('#live-direction').textContent,'LEFT');
  await new Promise(resolve=>setTimeout(resolve,25));
  assert.equal(document.querySelector('#live-direction').textContent,'—');
  assert.equal(live.losses,0);
  live.stop();
  assert.equal(document.querySelector('#live-candidate').textContent,'—');
});

test('live audio follows fresh detections, confirms stable centering once, and stops on misses',()=>{
  const calls=[];
  const audio={setTarget:(...args)=>calls.push(['target',...args]),confirm:message=>calls.push(['confirm',message]),lost:()=>calls.push(['lost']),stop:()=>calls.push(['stop'])};
  const live=new LiveAssistant(audio);live.running=true;live.staleMs=500;
  const frame={width:640,height:360};
  const target={bbox:[10,10,40,40],confidence:.8,direction:'left',pan:-.9,fresh:true};
  live.render({status:'tracking',target,track:null,target_lost_event:false,detection_age_ms:0},frame);
  assert.equal(calls.at(-1)[0],'target');
  assert.equal(calls.at(-1)[1].pan,-.9);
  assert.equal(calls.at(-1)[1].direction,'left');
  assert.ok(calls.at(-1)[1].sizeCue>0);
  assert.equal(calls.at(-1)[2],'ball');
  const centered={...target,direction:'center',pan:0};
  live.render({status:'aligned',target:centered,track:null,target_lost_event:false,detection_age_ms:0},frame);
  live.render({status:'aligned',target:centered,track:null,target_lost_event:false,detection_age_ms:0},frame);
  assert.equal(calls.filter(call=>call[0]==='confirm').length,1);
  assert.match(calls.find(call=>call[0]==='confirm')[1],/camera image/);
  live.render({status:'tracking',target:null,track:{bbox:[10,10,40,40],age_ms:125,last_direction:'left',last_confidence:.8},target_lost_event:false,detection_age_ms:125},frame);
  assert.deepEqual(calls.at(-1),['target',null]);
  live.render({status:'target_lost',target:null,track:null,target_lost_event:true,detection_age_ms:501},frame);
  assert.equal(calls.filter(call=>call[0]==='lost').length,1);
  live.stop();
  assert.equal(calls.filter(call=>call[0]==='stop').length,1);
});

test('live audio rejects old or nonfresh targets and expires without new frames',async()=>{
  const calls=[];
  const audio={setTarget:target=>calls.push(target),stop(){}};
  const live=new LiveAssistant(audio);live.running=true;live.runId=13;live.staleMs=20;
  const frame={width:640,height:360};
  const target={bbox:[10,10,40,40],confidence:.8,direction:'left',pan:-.9,fresh:true};
  live.render({status:'tracking',target:{...target,fresh:false},track:null,target_lost_event:false,detection_age_ms:0},frame);
  assert.equal(calls.at(-1),null);
  live.render({status:'tracking',target,track:null,target_lost_event:false,detection_age_ms:15},frame,10);
  assert.equal(calls.at(-1),null);
  live.render({status:'tracking',target,track:null,target_lost_event:false,detection_age_ms:0},frame);
  assert.notEqual(calls.at(-1),null);
  await new Promise(resolve=>setTimeout(resolve,35));
  assert.equal(calls.at(-1),null);
  live.stop();
});

test('goal audio requires both fresh markers and aim confirmation needs aligned status',()=>{
  const calls=[];
  const audio={setTarget:(...args)=>calls.push(['target',...args]),
    setAimTargets:(ball,goal)=>calls.push(['aim',ball,goal]),
    confirmGoal:()=>calls.push(['goal-confirm']),lost:()=>calls.push(['lost']),stop(){}};
  const live=new LiveAssistant(audio);live.mode='aim';live.running=true;live.staleMs=500;
  const frame={width:640,height:360};
  const left={id:0,bbox:[80,130,159,209]};
  const right={id:1,bbox:[480,130,559,209]};
  const target={type:'goal',fresh:true,center:[320,170],direction:'center',pan:0};
  live.render({mode:'aim',status:'tracking',markers:[left,right],target,track:null,target_lost_event:false,detection_age_ms:0},frame);
  assert.deepEqual(calls.at(-1),['aim',null,{pan:0,direction:'center'}]);
  assert.equal(calls.filter(call=>call[0]==='goal-confirm').length,0);
  live.render({mode:'aim',status:'aligned',markers:[left,right],target,track:null,target_lost_event:false,detection_age_ms:0},frame);
  live.render({mode:'aim',status:'aligned',markers:[left,right],target,track:null,target_lost_event:false,detection_age_ms:0},frame);
  assert.equal(calls.filter(call=>call[0]==='goal-confirm').length,1);
  live.render({mode:'aim',status:'target_lost',markers:[left],marker_count:1,target:null,track:null,target_lost_event:true,detection_age_ms:125},frame);
  assert.equal(document.querySelector('#live-direction').textContent,'—');
  assert.deepEqual(calls.at(-1),['lost']);
  live.stop();
});

test('one visible goal marker remains drawn while direction is withheld',()=>{
  const live=new LiveAssistant();live.mode='goal';
  const labels=[];live.box=(bbox,retained,label)=>labels.push(label);
  live.render({mode:'goal',status:'searching',markers:[{id:0,bbox:[80,130,159,209]}],
    marker_count:1,target:null,track:null,target_lost_event:false,detection_age_ms:null},
    {width:640,height:360});
  assert.deepEqual(labels,['LEFT ID 0']);
  assert.equal(document.querySelector('#live-direction').textContent,'—');
});

test('aim assist draws ball and goal and sends both directions to audio',()=>{
  const calls=[];
  const audio={setTarget:(...args)=>calls.push(['target',...args]),
    setAimTargets:(ball,goal)=>calls.push(['aim',ball,goal]),confirmGoal(){},lost(){},stop(){}};
  const live=new LiveAssistant(audio);live.mode='aim';live.running=true;
  const boxes=[];live.box=(bbox,retained,label)=>boxes.push(label);
  const frame={width:640,height:360};
  const ball={type:'ball',fresh:true,bbox:[270,230,310,270],confidence:.87,direction:'left',pan:-.7};
  const goal={type:'goal',fresh:true,center:[320,170],direction:'center',pan:0};
  const result={mode:'aim',status:'tracking',target:goal,markers:[{id:0,bbox:[80,130,159,209]},{id:1,bbox:[480,130,559,209]}],
    ball_target:ball,ball_track:null,ball_detection_age_ms:0,candidate_count:1,max_candidate_confidence:.87,
    target_lost_event:false,detection_age_ms:0};
  live.render(result,frame);
  assert.ok(boxes.some(label=>label.startsWith('BALL 87%')));
  assert.ok(boxes.includes('GOAL CENTER'));
  assert.equal(document.querySelector('#live-aim-ball').textContent,'Tracked 87%');
  assert.equal(calls.at(-1)[0],'aim');
  assert.equal(calls.at(-1)[1].pan,-.7);
  assert.equal(calls.at(-1)[2].pan,0);
  boxes.length=0;
  live.render({...result,target:null,status:'target_lost',markers:[result.markers[0]]},frame);
  assert.ok(boxes.some(label=>label.startsWith('BALL 87%')));
  assert.equal(document.querySelector('#live-direction').textContent,'BALL LEFT');
  assert.equal(calls.at(-1)[0],'aim');
  assert.equal(calls.at(-1)[1].pan,-.7);
  assert.equal(calls.at(-1)[2],null);
  live.render({...result,ball_target:null,ball_detection_age_ms:125},frame);
  assert.equal(calls.at(-1)[0],'aim');
  assert.equal(calls.at(-1)[1],null);
  assert.equal(calls.at(-1)[2].pan,0);
  live.stop();
});

test('aim withholds only the stale target while keeping the other fresh',()=>{
  const calls=[];
  const audio={setTarget(){},setAimTargets:(ball,goal)=>calls.push([ball,goal]),stop(){}};
  const live=new LiveAssistant(audio);live.mode='aim';live.running=true;live.staleMs=500;
  const frame={width:640,height:360};
  const goal={type:'goal',fresh:true,center:[320,170],direction:'center',pan:0};
  const ball={type:'ball',fresh:true,bbox:[20,20,60,60],confidence:.8,direction:'left',pan:-.8};
  const base={status:'tracking',target:goal,ball_target:ball,markers:[],
    target_lost_event:false,detection_age_ms:0,ball_detection_age_ms:0};
  live.render({...base,ball_detection_age_ms:510},frame);
  assert.equal(calls.at(-1)[0],null);
  assert.equal(calls.at(-1)[1].pan,0);
  live.render({...base,detection_age_ms:510},frame);
  assert.equal(calls.at(-1)[0].pan,-.8);
  assert.equal(calls.at(-1)[1],null);
  live.stop();
});
