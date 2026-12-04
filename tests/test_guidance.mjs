import test from 'node:test';
import assert from 'node:assert/strict';
import {clampPan,directionForPan,DirectionTracker} from '../app/static/js/guidance.js';

test('direction boundaries and clamp',()=>{
  assert.equal(directionForPan(-.151),'left');
  assert.equal(directionForPan(-.15),'center');
  assert.equal(directionForPan(.15),'center');
  assert.equal(directionForPan(.151),'right');
  assert.equal(clampPan(-1),-1); assert.equal(clampPan(2),1);
});

test('confidence, smoothing, loss and stale target',()=>{
  const tracker=new DirectionTracker({alpha:.5});
  assert.equal(tracker.update(.1,.44,0),null);
  assert.equal(tracker.update(.3,.9,1).direction,'left');
  assert.equal(tracker.update(.5,.9,2).direction,'left');
  assert.equal(tracker.update(.5,.9,3).direction,'center');
  assert.equal(tracker.update(null,.9,4),null);
  assert.equal(tracker.current(4),null);
  tracker.update(.9,.9,100);
  assert.equal(tracker.current(601),null);
});
