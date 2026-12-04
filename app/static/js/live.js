import {CameraCapture} from './camera.js';
import {VisionSocket} from './websocket.js';

const $=selector=>document.querySelector(selector);

export class LiveAssistant {
  constructor() {
    this.video=$('#live-video');this.overlay=$('#live-overlay');this.context=this.overlay.getContext('2d');
    this.camera=new CameraCapture(this.video,()=>this.stop('Camera stream ended.'));
    this.running=false;this.frameId=0;this.losses=0;this.hadTarget=false;this.lastFrameAt=0;
    this.socket=null;this.timer=null;
  }
  async checkModel() {
    try {
      const response=await fetch('/api/health');const data=await response.json();
      $('#model-status').textContent=data.live_vision?'YOLO model ready for local detection.':'YOLO model unavailable. Check server logs and model download.';
      $('#live-start').disabled=!data.live_vision;
    } catch {$('#model-status').textContent='Cannot reach the local vision server.';$('#live-start').disabled=true;}
  }
  async start() {
    if (this.running)return;
    this.running=true;this.losses=0;this.hadTarget=false;this.frameId=0;
    $('#live-losses').textContent='0';this.status('CONNECTING','Connecting to local vision…');
    try {
      this.socket=new VisionSocket();
      this.socket.onClose=()=>{if(this.running)this.stop('Vision connection lost.');};
      await this.socket.connect();
      await this.camera.start();
      if (!this.running){this.camera.stop();return;}
      this.status('SEARCHING','Camera active. Searching for a sports ball.');
      this.loop();
    } catch(error) {this.stop(error.message);}
  }
  async loop() {
    if (!this.running)return;
    const started=performance.now();
    try {
      const frame=this.camera.capture();
      const result=await this.socket.send(++this.frameId,frame.image);
      const elapsed=performance.now()-started;
      if (!this.running)return;
      if (elapsed>500) {
        this.markMissing();this.status('STALE','Vision response was stale; guidance withheld.');
      } else {
        this.render(result,frame,elapsed);
      }
    } catch(error) {
      this.markMissing();this.status('ERROR',error.message);
      if (this.socket?.closed){this.stop(error.message);return;}
    }
    if (this.running) this.timer=setTimeout(()=>this.loop(),Math.max(0,125-(performance.now()-started)));
  }
  render(result,frame,elapsed) {
    const target=result.target;
    this.overlay.width=frame.width;this.overlay.height=frame.height;
    this.context.clearRect(0,0,frame.width,frame.height);
    if (target) {
      const [x1,y1,x2,y2]=target.bbox;
      this.context.strokeStyle='#c9fa66';this.context.lineWidth=3;
      this.context.strokeRect(x1,y1,x2-x1,y2-y1);
      this.context.fillStyle='#c9fa66';this.context.font='bold 17px system-ui';
      this.context.fillText(`BALL ${Math.round(target.confidence*100)}%`,x1,Math.max(20,y1-8));
      $('#live-direction').textContent=target.direction.toUpperCase();
      $('#live-confidence').textContent=`${Math.round(target.confidence*100)}%`;
      this.status(result.status.toUpperCase(),`Ball detected ${target.direction} in the camera image.`);
      this.hadTarget=true;
    } else {
      this.markMissing();this.status('SEARCHING','No sports ball detected.');
    }
    $('#live-processing').textContent=`${Math.round(result.processing_ms)} ms`;
    $('#live-latency').textContent=`${Math.round(elapsed)} ms`;
    $('#live-fps').textContent=this.lastFrameAt?`${(1000/(performance.now()-this.lastFrameAt)).toFixed(1)} fps`:'—';
    this.lastFrameAt=performance.now();
  }
  clearTarget() {
    this.context.clearRect(0,0,this.overlay.width,this.overlay.height);
    $('#live-direction').textContent='—';$('#live-confidence').textContent='—';
  }
  markMissing() {
    if (this.hadTarget){this.losses++;$('#live-losses').textContent=String(this.losses);this.hadTarget=false;}
    this.clearTarget();
  }
  status(name,message) {$('#live-status-pill').textContent=name;$('#live-message').textContent=message;}
  stop(message='Assistance stopped.') {
    this.running=false;clearTimeout(this.timer);
    this.socket?.close();this.socket=null;this.camera.stop();this.clearTarget();
    this.status('STOPPED',message);
  }
}
