import test from 'node:test';
import assert from 'node:assert/strict';
import {LiveAssistant} from '../app/static/js/live.js';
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
  live.render({status:'tracking',target:{bbox:[10,10,40,40],confidence:.8,direction:'left'},
    track:null,target_lost_event:false,detection_age_ms:0},{width:640,height:360});
  assert.equal(document.querySelector('#live-direction').textContent,'LEFT');
  await new Promise(resolve=>setTimeout(resolve,25));
  assert.equal(document.querySelector('#live-direction').textContent,'—');
  assert.equal(live.losses,0);
  live.stop();
  assert.equal(document.querySelector('#live-candidate').textContent,'—');
});
