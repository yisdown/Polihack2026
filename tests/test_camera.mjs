import test from 'node:test';
import assert from 'node:assert/strict';
import {CameraCapture,fittedDimensions} from '../app/static/js/camera.js';

test('capture dimensions preserve webcam aspect ratio',()=>{
  assert.deepEqual(fittedDimensions(1280,960,640,720),{width:640,height:480});
  assert.deepEqual(fittedDimensions(1920,1080,640,720),{width:640,height:360});
  assert.deepEqual(fittedDimensions(640,480,960,720),{width:640,height:480});
});

test('mobile camera prefers rear camera and reports actual facing mode',async()=>{
  const previousDocument=globalThis.document;
  const previousNavigator=Object.getOwnPropertyDescriptor(globalThis,'navigator');
  const previousSecure=globalThis.isSecureContext;
  let constraints;
  const track={addEventListener(){},getSettings:()=>({facingMode:'environment'}),stop(){}};
  const stream={active:true,getVideoTracks:()=>[track],getTracks:()=>[track]};
  globalThis.document={createElement:()=>({getContext:()=>({})})};
  Object.defineProperty(globalThis,'navigator',{configurable:true,value:{mediaDevices:{
    getUserMedia:async value=>{constraints=value;return stream;}
  }}});
  globalThis.isSecureContext=true;
  try{
    const video={videoWidth:1280,videoHeight:720,parentElement:{style:{}},play:async()=>{},pause(){}};
    const camera=new CameraCapture(video,()=>{});
    assert.equal(await camera.start({width:960,facing:'environment'}),'environment');
    assert.equal(constraints.video.facingMode.ideal,'environment');
    assert.equal(constraints.audio,false);
    camera.stop();
    assert.equal(video.srcObject,null);
    globalThis.isSecureContext=false;
    const insecure=new CameraCapture(video,()=>{});
    await assert.rejects(insecure.start(),/requires HTTPS/);
  }finally{
    globalThis.document=previousDocument;
    if(previousNavigator)Object.defineProperty(globalThis,'navigator',previousNavigator);
    else delete globalThis.navigator;
    globalThis.isSecureContext=previousSecure;
  }
});
