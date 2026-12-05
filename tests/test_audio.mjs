import test from 'node:test';
import assert from 'node:assert/strict';
import {AudioEngine} from '../app/static/js/audio.js';

globalThis.window={};

test('ball cue is panned, warmer than goal, and speeds up as its image grows',()=>{
  const audio=new AudioEngine();
  const played=[];
  audio.context={state:'running'};
  audio.tone=(frequency,pan)=>played.push({frequency,pan});
  audio.setTarget({pan:-1,direction:'left',sizeCue:0},'ball');
  const far=audio.effectiveIntervalMs();
  audio.active=true;audio.pulse();
  assert.deepEqual(played,[{frequency:440,pan:-1}]);
  audio.setTarget({pan:1,direction:'right',sizeCue:1},'ball');
  const near=audio.effectiveIntervalMs();
  assert.ok(near<far);
  played.length=0;audio.pulse();
  assert.ok(played[0].frequency>440);
  assert.equal(played[0].pan,1);
  played.length=0;
  audio.setTarget({pan:1,direction:'right'},'goal'); audio.pulse();
  assert.deepEqual(played[0],{frequency:1050,pan:1});
  audio.stop();
});

test('ball second note uses the same pan and is cancelled after detection loss',async()=>{
  const audio=new AudioEngine(),played=[];
  audio.context={state:'running'};audio.tone=(frequency,pan)=>played.push([frequency,pan]);
  audio.active=true;audio.setTarget({pan:-.7,direction:'left',sizeCue:.5},'ball');
  await new Promise(resolve=>setTimeout(resolve,90));
  assert.equal(played.length,2);
  assert.equal(played[0][1],-.7);assert.equal(played[1][1],-.7);
  audio.pulse();audio.setTarget(null);
  await new Promise(resolve=>setTimeout(resolve,90));
  assert.equal(played.length,3);
  audio.stop();
});

test('missing target and stopped assistance produce no directional pulse',()=>{
  const audio=new AudioEngine();
  let count=0;
  audio.context={state:'running'}; audio.tone=()=>count++;
  audio.active=true; audio.setTarget(null); audio.pulse();
  assert.equal(count,0);
  audio.setTarget({pan:0,direction:'center'});
  assert.equal(count,1);
  audio.stop(); audio.pulse();
  assert.equal(count,1);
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

test('aim alternates distinct panned ball and goal cues without overlapping',async()=>{
  const audio=new AudioEngine(),played=[];
  audio.context={state:'running'};
  audio.tone=(pitch,pan)=>played.push([pitch,pan]);
  audio.active=true;
  audio.setAimTargets({pan:-.8,direction:'left',sizeCue:0},{pan:.7,direction:'right'});
  const farInterval=audio.effectiveIntervalMs();
  assert.deepEqual(played,[[440,-.8]]);
  audio.pulse(); // A second cue during the first one must be withheld.
  assert.equal(played.length,1);
  await new Promise(resolve=>setTimeout(resolve,85));
  assert.deepEqual(played,[[440,-.8],[550,-.8]]);
  audio.setAimTargets({pan:-.8,direction:'left',sizeCue:1},{pan:.7,direction:'right'});
  assert.ok(audio.effectiveIntervalMs()<farInterval);
  assert.ok(audio.effectiveIntervalMs()>=300);
  audio.cueEndsAt=0;audio.pulse();
  await new Promise(resolve=>setTimeout(resolve,195));
  assert.deepEqual(played.slice(2),[[1050,.7],[900,.7],[760,.7]]);
  audio.stop();
});

test('aim keeps the remaining target when the other disappears',()=>{
  const audio=new AudioEngine(),played=[];
  audio.context={state:'running'};audio.tone=(pitch,pan)=>played.push([pitch,pan]);
  audio.active=true;
  audio.setAimTargets({pan:-1,direction:'left',sizeCue:0},{pan:1,direction:'right'});
  audio.setAimTargets(null,{pan:1,direction:'right'});
  audio.pulse();
  assert.deepEqual(played.at(-1),[1050,1]);
  audio.setAimTargets({pan:-1,direction:'left',sizeCue:0},null);
  audio.pulse();
  assert.deepEqual(played.at(-1),[440,-1]);
  audio.setAimTargets(null,null);
  const count=played.length;audio.pulse();assert.equal(played.length,count);
  audio.stop();
});

test('sound test buttons use the ball and descending goal signatures',async()=>{
  const audio=new AudioEngine(),played=[];
  audio.start=async()=>true;audio.context={state:'running'};
  audio.tone=(pitch,pan)=>played.push([pitch,pan]);
  await audio.testCue('ball');
  await new Promise(resolve=>setTimeout(resolve,85));
  assert.deepEqual(played,[[440,0],[550,0]]);
  played.length=0;
  await audio.testCue('goal');
  await new Promise(resolve=>setTimeout(resolve,195));
  assert.deepEqual(played,[[1050,0],[900,0],[760,0]]);
  audio.stop();
});

test('goal centered chime interrupts the cadence and resumes later',async()=>{
  const audio=new AudioEngine(),played=[];
  audio.context={state:'running'};audio.tone=pitch=>played.push(pitch);
  audio.active=true;
  audio.setAimTargets(null,{pan:0,direction:'center'});
  played.length=0;
  audio.confirmGoal();
  await new Promise(resolve=>setTimeout(resolve,190));
  assert.deepEqual(played,[1180,1480]);
  assert.ok(audio.pauseUntil>performance.now());
  audio.stop();
});
