import test from 'node:test';
import assert from 'node:assert/strict';
import {fittedDimensions} from '../app/static/js/camera.js';

test('capture dimensions preserve webcam aspect ratio',()=>{
  assert.deepEqual(fittedDimensions(1280,960,640,720),{width:640,height:480});
  assert.deepEqual(fittedDimensions(1920,1080,640,720),{width:640,height:360});
  assert.deepEqual(fittedDimensions(640,480,960,720),{width:640,height:480});
});
