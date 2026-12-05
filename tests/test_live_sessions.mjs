import test from 'node:test';
import assert from 'node:assert/strict';
import {LiveAssistant} from '../app/static/js/live.js';
import {CameraCapture} from '../app/static/js/camera.js';
import {VisionSocket} from '../app/static/js/websocket.js';

const context={clearRect(){},strokeRect(){},fillText(){},setLineDash(){}};
const elements=new Map();
globalThis.document={querySelector(selector){
  if(!elements.has(selector))elements.set(selector,{textContent:'',value:selector==='#live-mode'?'goal':'',
    checked:false,getContext(){return context;}});
  return elements.get(selector);
},createElement(){return {getContext(){return context;}};}};

test('live camera session sends its ID with frames and finishes on stop',async()=>{
  const id='a'.repeat(32),calls=[],originalFetch=globalThis.fetch;
  const originalCamera={start:CameraCapture.prototype.start,capture:CameraCapture.prototype.capture,
    stop:CameraCapture.prototype.stop};
  const originalSocket={connect:VisionSocket.prototype.connect,send:VisionSocket.prototype.send,
    close:VisionSocket.prototype.close};
  CameraCapture.prototype.start=async()=>{};
  CameraCapture.prototype.capture=()=>({image:'jpeg',width:640,height:360});
  CameraCapture.prototype.stop=()=>{};
  VisionSocket.prototype.connect=async()=>{};
  VisionSocket.prototype.send=async(...args)=>{
    calls.push(['frame',...args]);
    return {status:'searching',target:null,markers:[],marker_count:0,
      candidate_count:0,processing_ms:3,detection_age_ms:null,next_frame_after_ms:125};
  };
  VisionSocket.prototype.close=()=>{};
  globalThis.fetch=async(url,options={})=>{
    calls.push(['http',url,options.method]);
    if(url==='/api/config')return {ok:true,json:async()=>({maximum_frame_fps:8,stale_timeout_ms:500,
      jpeg_quality:.82,capture_width:640,goal_left_marker_id:0,goal_right_marker_id:1})};
    if(url==='/api/sessions')return {ok:true,json:async()=>({id})};
    return {ok:true};
  };
  try{
    const audio={start:async()=>true,setActive(){},setTarget(){},stop(){}};
    const live=new LiveAssistant(audio);live.schedule=()=>{};
    await live.start();
    assert.equal(live.sessionId,id);
    await live.loop(live.runId);
    assert.ok(calls.some(call=>call[0]==='frame'&&call[4]===id));
    live.stop();
    await Promise.resolve();
    assert.ok(calls.some(call=>call[0]==='http'&&call[1]===`/api/sessions/${id}/finish`));
    assert.equal(live.sessionId,null);
  }finally{
    Object.assign(CameraCapture.prototype,originalCamera);
    Object.assign(VisionSocket.prototype,originalSocket);
    globalThis.fetch=originalFetch;
  }
});
