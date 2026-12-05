import test from 'node:test';
import assert from 'node:assert/strict';
import {TrainingFlow,STAGES} from '../app/static/js/training.js';

test('supervised stages require explicit human actions and one recorded outcome',()=>{
  const flow=new TrainingFlow();
  assert.throws(()=>flow.start(),/coach or guide/);
  flow.setCoachPresent(true);
  assert.equal(flow.start(),'FIND_BALL');
  assert.equal(flow.advance(),'BALL_ALIGNED');
  assert.equal(flow.advance(),'FIND_GOAL');
  assert.equal(flow.advance(),'GOAL_ALIGNED');
  assert.equal(flow.advance(),'AWAIT_COACH_CONFIRMATION');
  assert.throws(()=>flow.advance(),/coach confirmation/);
  assert.throws(()=>flow.record('success'),/Coach confirmation/);
  assert.equal(flow.confirm(),'RECORD_ATTEMPT');
  assert.equal(flow.record('success'),1);
  assert.deepEqual(flow.summary,{attempts:1,successes:1,misses:0});
  assert.throws(()=>flow.record('miss'),/Coach confirmation/);
  assert.equal(flow.stage,'RESET');
  flow.advance();
  assert.equal(flow.stage,'FIND_BALL');
});

test('manual stage changes cannot bypass coach confirmation',()=>{
  const flow=new TrainingFlow();flow.setCoachPresent(true);flow.start();
  for(const stage of STAGES.filter(stage=>stage!=='IDLE'&&stage!=='RECORD_ATTEMPT')){
    assert.equal(flow.setStage(stage),stage);
  }
  assert.throws(()=>flow.setStage('RECORD_ATTEMPT'),/Coach confirmation/);
  flow.setStage('AWAIT_COACH_CONFIRMATION');flow.confirm();
  flow.setStage('FIND_GOAL');
  assert.throws(()=>flow.setStage('RECORD_ATTEMPT'),/Coach confirmation/);
  flow.setStage('AWAIT_COACH_CONFIRMATION');flow.confirm();
  flow.record('miss');
  assert.deepEqual(flow.summary,{attempts:1,successes:0,misses:1});
});

test('losing supervision ends the session without inventing shot outcomes',()=>{
  const flow=new TrainingFlow();flow.setCoachPresent(true);flow.start();
  flow.setCoachPresent(false);
  assert.equal(flow.stage,'IDLE');
  assert.throws(()=>flow.advance(),/coach or guide/);
  assert.deepEqual(flow.summary,{attempts:0,successes:0,misses:0});
});
