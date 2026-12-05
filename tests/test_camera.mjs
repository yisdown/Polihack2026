import test from 'node:test';
import assert from 'node:assert/strict';
import {CameraCapture,fittedDimensions,waitForVideoDimensions} from '../app/static/js/camera.js';

test('capture dimensions preserve webcam aspect ratio',()=>{
  assert.deepEqual(fittedDimensions(1280,960,640,720),{width:640,height:480});
  assert.deepEqual(fittedDimensions(1920,1080,640,720),{width:640,height:360});
  assert.deepEqual(fittedDimensions(640,480,960,720),{width:640,height:480});
  assert.deepEqual(fittedDimensions(720,1280,640,720),{width:405,height:720});
});

test('camera dimensions wait for loaded metadata',async()=>{
  const listeners=new Map();
  const video={videoWidth:0,videoHeight:0,
    addEventListener:(name,fn)=>listeners.set(name,fn),removeEventListener:name=>listeners.delete(name)};
  const waiting=waitForVideoDimensions(video);
  assert.equal(listeners.has('loadedmetadata'),true);
  video.videoWidth=720;video.videoHeight=1280;listeners.get('loadedmetadata')();
  await waiting;
  assert.equal(listeners.has('loadedmetadata'),false);
});

test('mobile camera prefers rear camera and reports actual facing mode',async()=>{
  const previousDocument=globalThis.document;
  const previousNavigator=Object.getOwnPropertyDescriptor(globalThis,'navigator');
  const previousSecure=globalThis.isSecureContext;
  let constraints;
  let stopped=false;
  const track={addEventListener(){},getSettings:()=>({facingMode:'environment'}),stop(){stopped=true;}};
  const stream={active:true,getVideoTracks:()=>[track],getTracks:()=>[track]};
  globalThis.document={createElement:()=>({getContext:()=>({drawImage(){}}),toDataURL:()=> 'data:image/jpeg;base64,abc'})};
  Object.defineProperty(globalThis,'navigator',{configurable:true,value:{mediaDevices:{
    getUserMedia:async value=>{constraints=value;return stream;}
  }}});
  globalThis.isSecureContext=true;
  try{
    const listeners=new Map(),resolutions=[];
    const video={videoWidth:1280,videoHeight:720,parentElement:{style:{}},play:async()=>{},pause(){},
      addEventListener:(name,fn)=>listeners.set(name,fn),removeEventListener:name=>listeners.delete(name)};
    const camera=new CameraCapture(video,()=>{},(width,height)=>resolutions.push([width,height]));
    assert.equal(await camera.start({width:960,facing:'environment'}),'environment');
    assert.equal(constraints.video.facingMode.ideal,'environment');
    assert.equal(constraints.audio,false);
    assert.deepEqual(resolutions.at(-1),[1280,720]);
    assert.deepEqual([camera.capture({width:960}).width,camera.capture({width:960}).height],[960,540]);
    video.videoWidth=720;video.videoHeight=1280;listeners.get('resize')();
    assert.equal(video.parentElement.style.aspectRatio,'720 / 1280');
    assert.deepEqual([camera.capture({width:960}).width,camera.capture({width:960}).height],[405,720]);
    assert.deepEqual([camera.capture({width:960,height:960}).width,camera.capture({width:960,height:960}).height],[540,960]);
    camera.stop();
    assert.equal(stopped,true);
    assert.equal(video.srcObject,null);
    const front=new CameraCapture(video,()=>{});
    await front.start({facing:'user'});
    assert.equal(constraints.video.facingMode.ideal,'user');
    front.stop();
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

test('capture reuses canvas size and uses asynchronous JPEG when available',async()=>{
  const previousDocument=globalThis.document,previousReader=globalThis.FileReader;
  let resizes=0,draws=0,encodes=0;
  const canvas={_width:0,_height:0,get width(){return this._width;},set width(value){resizes++;this._width=value;},
    get height(){return this._height;},set height(value){resizes++;this._height=value;},
    getContext:()=>({drawImage(){draws++;}}),toBlob(callback){encodes++;setTimeout(()=>callback({}),0);}};
  globalThis.document={createElement:()=>canvas};
  globalThis.FileReader=class{readAsDataURL(){this.result='data:image/jpeg;base64,abc';this.onload();}};
  try{
    const camera=new CameraCapture({videoWidth:720,videoHeight:1280},()=>{});
    camera.stream={active:true};
    assert.equal((await camera.capture({width:960,height:960})).image,'abc');
    assert.equal((await camera.capture({width:960,height:960})).image,'abc');
    assert.equal(resizes,2);assert.equal(draws,2);assert.equal(encodes,2);
  }finally{globalThis.document=previousDocument;globalThis.FileReader=previousReader;}
});
