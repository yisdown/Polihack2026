import test from 'node:test';
import assert from 'node:assert/strict';
import {AudioEngine} from '../app/static/js/audio.js';

globalThis.window={};

test('ball and goal cues use target pan and distinct frequencies',()=>{
  const audio=new AudioEngine();
  const played=[];
  audio.context={state:'running'};
  audio.tone=(frequency,pan)=>played.push({frequency,pan});
  audio.active=true;
  audio.setTarget({pan:-1,direction:'left'},'ball'); audio.pulse();
  assert.deepEqual(played,[{frequency:410,pan:-1}]);
  played.length=0;
  audio.setTarget({pan:1,direction:'right'},'goal'); audio.pulse();
  assert.deepEqual(played[0],{frequency:650,pan:1});
  audio.stop();
});

test('missing target and stopped assistance produce no directional pulse',()=>{
  const audio=new AudioEngine();
  let count=0;
  audio.context={state:'running'}; audio.tone=()=>count++;
  audio.active=true; audio.setTarget(null); audio.pulse();
  audio.setTarget({pan:0,direction:'center'}); audio.stop(); audio.pulse();
  assert.equal(count,0);
});

test('a missed target cancels a queued alignment chime',async()=>{
  const audio=new AudioEngine();
  const played=[];
  audio.context={state:'running'};audio.tone=frequency=>played.push(frequency);
  audio.confirm();audio.setTarget(null);
  await new Promise(resolve=>setTimeout(resolve,190));
  assert.deepEqual(played,[880]);
  audio.stop();
});

test('rapid repeated target losses produce one warning cue',()=>{
  const audio=new AudioEngine(),played=[];
  audio.context={state:'running'};audio.tone=frequency=>played.push(frequency);
  audio.lost();audio.lost();
  assert.deepEqual(played,[300]);
  audio.stop();
});
