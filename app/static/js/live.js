import {CameraCapture} from './camera.js';
import {VisionSocket} from './websocket.js';
import {RateMeter} from './metrics.js';
import {previewGeometry,mapBox,canvasBackingSize} from './preview_geometry.js';

const $=selector=>document.querySelector(selector);
const rateText=meter=>meter.rate()==null?'—':`${meter.rate().toFixed(1)} fps`;

export class LiveAssistant {
  constructor(audio=null) {
    this.audio=audio;this.lastAudioStatus=null;
    this.video=$('#live-video');this.overlay=$('#live-overlay');this.context=this.overlay.getContext('2d');
    this.preview=$('.live-preview');this.processedImage=$('#live-processed-frame');this.geometry=null;this.debugState='';
    this.layoutHandler=()=>{
      if(!this.running||!this.camera?.stream||!this.video.videoWidth||!this.video.videoHeight)return;
      this.prepareOverlay(this.video.videoWidth,this.video.videoHeight);
      this.clearTarget();this.status('SEARCHING','Preview layout changed. Waiting for a new frame.');
    };
    this.camera=null;this.socket=null;this.running=false;this.runId=0;this.timer=null;this.staleTimer=null;this.inFlightRun=null;
    this.frameId=0;this.losses=0;this.dropped=0;this.throttled=0;
    this.captureRate=new RateMeter();this.sendRate=new RateMeter();this.processRate=new RateMeter();
    this.intervalMs=125;this.staleMs=500;this.quality=.82;this.captureWidth=640;this.debugLines=[];
    this.mode='ball';this.leftMarkerId=0;this.rightMarkerId=1;
    this.sessionId=null;
  }
  async checkModel() {
    try {
      const response=await fetch('/api/health');const data=await response.json();
      const name=data.detector==='roboflow'?'Roboflow soccerball':`YOLO ${data.model_name||'sports-ball'}`;
      const mode=$('#live-mode').value;
      if(mode==='goal'){
        $('#model-status').textContent='ArUco goal-marker detection is available locally. Both printed markers are required.';
        $('#live-start').disabled=!data.goal_vision;
      }else if(mode==='aim'){
        $('#model-status').textContent=data.live_vision&&data.goal_vision?`${name} and ArUco goal markers ready for Aim assist.`:`Aim assist needs both the ball model and goal markers. ${data.model_error||'Check server logs.'}`;
        $('#live-start').disabled=!(data.live_vision&&data.goal_vision);
      }else{
        $('#model-status').textContent=data.live_vision?`${name} model ready for local detection.`:`${name} model unavailable. ${data.model_error||'Check server logs.'}`;
        $('#live-start').disabled=!data.live_vision;
      }
    } catch {$('#model-status').textContent='Cannot reach the local vision server.';$('#live-start').disabled=true;}
  }
  async start() {
    if(this.running)return;
    const run=++this.runId;
    this.running=true;this.frameId=0;this.losses=0;this.dropped=0;this.throttled=0;
    $('#live-quick-stop').hidden=false;
    this.sessionId=null;
    this.mode=$('#live-mode').value||'ball';
    $('#live-candidate-label').textContent=this.mode==='ball'?'Best ball candidate':'Goal markers';
    $('#live-aim-ball').textContent='—';
    $('#live-session-status').textContent='Starting local session recording…';
    this.lastAudioStatus=null;
    this.captureRate.reset();this.sendRate.reset();this.processRate.reset();this.debugLines=[];
    $('#live-losses').textContent='0';this.updateMetrics();this.status('SEARCHING','Connecting to local vision…');
    const camera=new CameraCapture(this.video,()=>{if(this.runId===run)this.stop('Camera stream ended.','PAUSED');},
      (width,height)=>{if(this.runId===run){this.prepareOverlay(width,height);this.clearTarget();this.setCameraInfo(width,height);}});
    const socket=new VisionSocket();this.camera=camera;this.socket=socket;
    socket.onClose=()=>{if(this.runId===run&&this.running)this.stop('Vision connection lost.','CONNECTION LOST');};
    socket.onError=message=>{if(this.runId===run&&this.running)this.stop(message,'ERROR');};
    try {
      if(this.audio){
        if(!await this.audio.start())throw new Error('Audio could not start. Check browser audio permissions.');
        if(this.runId!==run)return;
        this.audio.setActive(true);
        this.audio.setTarget(null);
      }
      const response=await fetch('/api/config');
      if(!response.ok)throw new Error('Could not read server configuration.');
      const config=await response.json();
      this.intervalMs=1000/config.maximum_frame_fps;this.staleMs=config.stale_timeout_ms;
      this.quality=config.jpeg_quality;this.captureWidth=config.capture_width;
      this.leftMarkerId=config.goal_left_marker_id;this.rightMarkerId=config.goal_right_marker_id;
      await socket.connect();
      const actualFacing=await camera.start({width:this.captureWidth,facing:$('#live-camera-facing').value||'environment'});
      if(this.runId!==run){camera.stop();socket.close();return;}
      this.actualFacing=actualFacing;this.setCameraInfo(this.video.videoWidth,this.video.videoHeight);
      globalThis.addEventListener?.('resize',this.layoutHandler);
      globalThis.addEventListener?.('orientationchange',this.layoutHandler);
      try{
        const sessionResponse=await fetch('/api/sessions',{method:'POST'});
        if(!sessionResponse.ok)throw new Error('Session API unavailable');
        const session=await sessionResponse.json();
        if(this.runId!==run){fetch(`/api/sessions/${session.id}/finish`,{method:'POST',keepalive:true}).catch(()=>{});return;}
        this.sessionId=session.id;
        $('#live-session-status').textContent='Saving detection metadata locally. Camera images are not stored.';
      }catch{
        $('#live-session-status').textContent='Session recording unavailable; live guidance can continue.';
      }
      this.status('SEARCHING',this.mode==='ball'?'Camera active. Searching for a sports ball.':this.mode==='aim'?'Camera active. Searching for a ball and both goalpost markers.':'Camera active. Searching for both goalpost markers.');
      this.schedule(run,0);
    } catch(error) {if(this.runId===run)this.stop(error.message,'ERROR');else{camera.stop();socket.close();}}
  }
  schedule(run,delayMs) {
    if(!this.running||this.runId!==run)return;
    clearTimeout(this.timer);
    this.timer=setTimeout(()=>this.loop(run),Math.max(0,delayMs));
  }
  async loop(run) {
    if(!this.running||this.runId!==run)return;
    this.timer=null;
    if(this.inFlightRun===run){this.dropped++;this.updateMetrics();this.schedule(run,this.intervalMs);return;}
    this.inFlightRun=run;
    let nextDelay=this.intervalMs;
    const started=performance.now();
    try {
      const frame=this.camera.capture({width:this.captureWidth,quality:this.quality});
      const capturedAt=performance.now();this.captureRate.mark(capturedAt);
      const id=++this.frameId;
      const sentAt=performance.now();
      const response=this.socket.send(id,frame.image,this.mode,this.sessionId,capturedAt);
      this.sendRate.mark(sentAt);
      const result=await response;
      if(!this.running||this.runId!==run)return;
      if(result.status!=='throttled'&&result.status!=='dropped'&&result.frame_width!=null&&
        (result.frame_width!==frame.width||result.frame_height!==frame.height))
        throw new Error('Vision frame dimensions did not match the captured image.');
      if(frame.sourceWidth&&
        (frame.sourceWidth!==this.video.videoWidth||frame.sourceHeight!==this.video.videoHeight)){
        this.clearTarget();this.status('SEARCHING','Camera orientation changed. Waiting for a new frame.');
        this.schedule(run,0);
        return;
      }
      if(result.session_recording_error)$('#live-session-status').textContent=result.session_recording_error;
      const now=performance.now(),elapsed=now-sentAt;
      nextDelay=Math.max(0,(result.next_frame_after_ms??this.intervalMs)+8);
      if(result.status==='throttled'||result.status==='dropped') {
        if(result.status==='throttled')this.throttled++;else this.dropped++;
        this.addDebug(`frame ${id}: ${result.status}, retry ${Math.round(result.next_frame_after_ms||0)} ms`);
        this.updateMetrics();
      } else {
        this.processRate.mark(now);
        $('#live-processing').textContent=`${Math.round(result.processing_ms)} ms`;
        $('#live-latency').textContent=`${Math.round(elapsed)} ms`;
        $('#live-candidate').textContent=this.mode==='ball'?(result.candidate_count?`${(result.max_candidate_confidence*100).toFixed(1)}%`:'None'):`${result.marker_count??0} / 2`;
        if(elapsed>this.staleMs){
          this.dropped++;
          this.clearTarget();$('#live-aim-ball').textContent='—';this.status('SEARCHING','Vision response became stale; current direction withheld.');
          this.addDebug(`frame ${id}: stale response ${Math.round(elapsed)} ms`);
        } else {
          if($('#live-show-processed')?.checked){
            this.processedImage.src=`data:image/jpeg;base64,${frame.image}`;
            try{await this.processedImage.decode?.();}catch{throw new Error('Could not display the processed frame.');}
            if(!this.running||this.runId!==run)return;
            this.preview.classList.add('show-processed');
          }else{
            this.preview.classList.remove('show-processed');
            this.processedImage.removeAttribute('src');
          }
          const displayElapsed=performance.now()-sentAt;
          if(displayElapsed>this.staleMs){
            this.clearTarget();this.status('SEARCHING','Vision response became stale before display; current direction withheld.');
          }else this.render(result,frame,displayElapsed);
          this.updateDebugState(result,frame,displayElapsed,id);
          this.addDebug(`frame ${id}: ${result.status}, candidates ${result.candidate_count}, max confidence ${result.max_candidate_confidence??'—'}, tracked confidence ${result.target?.confidence??'—'}, age ${result.detection_age_ms??'—'} ms`);
        }
        this.updateMetrics();
      }
    } catch(error) {
      if(this.running&&this.runId===run){this.addDebug(`frame ${this.frameId}: error ${error.message}`);this.stop(error.message,this.socket?.closed?'CONNECTION LOST':'ERROR');}
      return;
    } finally {if(this.inFlightRun===run)this.inFlightRun=null;}
    if(this.running&&this.runId===run)this.schedule(run,Math.max(nextDelay,this.intervalMs-(performance.now()-started)));
  }
  render(result,frame,elapsed=0) {
    this.prepareOverlay(result.frame_width||frame.width,result.frame_height||frame.height);
    this.context.clearRect(0,0,this.geometry.containerWidth,this.geometry.containerHeight);
    const age=(result.detection_age_ms??0)+elapsed;
    const target=result.target?.fresh===true && age<this.staleMs ? result.target : null;
    const retained=result.track;
    if(result.target_lost_event){this.losses++;$('#live-losses').textContent=String(this.losses);}
    if(target){
      if(this.mode==='ball')this.box(target.raw_bbox||target.bbox,false,`BALL ${Math.round(target.confidence*100)}%`);
      else this.box([target.center[0]-7,target.center[1]-7,target.center[0]+7,target.center[1]+7],false,'GOAL CENTER');
      $('#live-direction').textContent=target.direction.toUpperCase();
      $('#live-confidence').textContent=this.mode==='ball'?`${Math.round(target.confidence*100)}%`:'Both markers';
      const centered=result.status==='aligned';
      const noun=this.mode==='ball'?'Ball':'Goal midpoint';
      this.status(centered?`${this.mode==='ball'?'BALL':'GOAL'} CENTERED`:'TRACKING',centered?`${noun} centered in the camera image. Body alignment is not confirmed.`:`${noun} detected ${target.direction} in the camera image.`);
      this.audio?.setTarget({pan:target.pan,direction:target.direction},this.mode==='ball'?'ball':'goal');
      if(centered&&this.lastAudioStatus!=='aligned'&&(this.mode==='ball'||this.mode==='aim'))this.audio?.confirm(`${noun} centered in the camera image`);
      this.lastAudioStatus=result.status;
      this.watchStale(age);
    } else if(this.mode==='ball'&&retained){
      this.box(retained.bbox,true,`LAST SEEN ${Math.round(retained.age_ms)} ms AGO`);
      $('#live-direction').textContent=`LAST ${retained.last_direction.toUpperCase()}`;
      $('#live-confidence').textContent=`${Math.round(retained.last_confidence*100)}% last`;
      this.status('TRACKING','Waiting for a fresh ball detection. Last position is shown with a dashed box.');
      this.audio?.setTarget(null);this.lastAudioStatus=null;
      this.watchStale(age);
    } else {
      clearTimeout(this.staleTimer);
      this.clearTarget();
      this.lastAudioStatus=null;
      const detail=this.mode==='ball'?'Searching for a fresh sports ball detection.':'Both goalpost markers are required for direction. Check visibility and placement.';
      this.status(result.status==='target_lost'?'TARGET LOST':'SEARCHING',result.status==='target_lost'?'Target lost. Current direction withheld.':detail);
    }
    if(this.mode!=='ball')for(const marker of result.markers||[]){
      const side=marker.id===this.leftMarkerId?'LEFT':marker.id===this.rightMarkerId?'RIGHT':'OTHER';
      this.box(marker.bbox,false,`${side} ID ${marker.id}`);
    }
    if(this.mode==='aim'){
      const ballAge=(result.ball_detection_age_ms??0)+elapsed;
      const ball=result.ball_target?.fresh===true&&ballAge<this.staleMs?result.ball_target:null;
      const lastBall=!ball&&ballAge<this.staleMs?result.ball_track:null;
      if(ball){
        this.box(ball.raw_bbox||ball.bbox,false,`BALL ${Math.round(ball.confidence*100)}%`);
        $('#live-aim-ball').textContent=`Tracked ${Math.round(ball.confidence*100)}%`;
      }else if(lastBall){
        this.box(lastBall.bbox,true,'BALL LAST SEEN');
        $('#live-aim-ball').textContent='Last seen';
      }else{
        $('#live-aim-ball').textContent=result.candidate_count?`Candidate ${Math.round(result.max_candidate_confidence*100)}%`:'None';
      }
    }
    if(result.target_lost_event&&!target)this.audio?.lost();
    $('#live-age').textContent=result.detection_age_ms==null?'—':`${Math.round(result.detection_age_ms+elapsed)} ms`;
  }
  watchStale(ageMs) {
    clearTimeout(this.staleTimer);
    if(!this.running)return;
    const run=this.runId;
    this.staleTimer=setTimeout(()=>{
      if(this.running&&this.runId===run){
        this.clearTarget();$('#live-candidate').textContent='—';$('#live-aim-ball').textContent='—';$('#live-age').textContent=`≥${this.staleMs} ms`;
        this.status('SEARCHING','Latest detection is stale; current direction withheld.');
      }
    },Math.max(0,this.staleMs-ageMs));
  }
  box(bbox,retained,label) {
    const [x1,y1,x2,y2]=this.geometry?mapBox(bbox,this.geometry):bbox;
    this.context.strokeStyle=retained?'#f0c77b':'#c9fa66';this.context.lineWidth=3;
    this.context.setLineDash(retained?[9,7]:[]);
    this.context.strokeRect(x1,y1,x2-x1,y2-y1);
    this.context.setLineDash([]);
    this.context.fillStyle=retained?'#f0c77b':'#c9fa66';this.context.font='bold 16px system-ui';
    this.context.fillText(label,x1,Math.max(20,y1-8));
  }
  clearTarget() {
    this.context.clearRect(0,0,this.geometry?.containerWidth||this.overlay.width,this.geometry?.containerHeight||this.overlay.height);
    $('#live-direction').textContent='—';$('#live-confidence').textContent='—';
    this.audio?.setTarget(null);this.lastAudioStatus=null;
  }
  updateMetrics() {
    $('#live-capture-fps').textContent=rateText(this.captureRate);
    $('#live-sent-fps').textContent=rateText(this.sendRate);
    $('#live-fps').textContent=rateText(this.processRate);
    $('#live-dropped').textContent=`${this.dropped} / ${this.throttled}`;
  }
  addDebug(line) {
    this.debugLines.push(`${Math.round(performance.now())} ms · ${line}`);
    this.debugLines=this.debugLines.slice(-14);
    if($('#debug-enabled')?.checked)$('#live-debug-output').textContent=`${this.debugState}\n${this.debugLines.join('\n')}`;
  }
  setCameraInfo(width,height) {
    const facing=this.actualFacing==='environment'?'Rear camera':this.actualFacing==='user'?'Front camera':'Camera';
    $('#live-camera-info').textContent=`${facing} · ${width} × ${height} · ${height>width?'portrait':'landscape'} source`;
  }
  prepareOverlay(frameWidth,frameHeight) {
    const rect=this.preview?.getBoundingClientRect?.();
    const width=rect?.width||frameWidth,height=rect?.height||frameHeight;
    const fit=globalThis.getComputedStyle?.(this.video)?.objectFit||'contain';
    this.geometry=previewGeometry(frameWidth,frameHeight,width,height,{fit:fit==='cover'?'cover':'contain'});
    const backing=canvasBackingSize(width,height,globalThis.devicePixelRatio||1);
    if(this.overlay.width!==backing.width)this.overlay.width=backing.width;
    if(this.overlay.height!==backing.height)this.overlay.height=backing.height;
    this.context.setTransform?.(backing.ratio,0,0,backing.ratio,0,0);
  }
  updateDebugState(result,frame,elapsed,id) {
    const g=this.geometry;
    const raw=result.target?.raw_bbox||result.target?.bbox||result.ball_target?.raw_bbox||result.ball_target?.bbox||result.markers?.[0]?.bbox;
    const mapped=raw?mapBox(raw,g):null;
    const orientation=globalThis.screen?.orientation?.type||((globalThis.innerHeight||0)>(globalThis.innerWidth||0)?'portrait':'landscape');
    this.debugState=[`Video ${this.video.videoWidth} × ${this.video.videoHeight} (${orientation})`,
      `Capture canvas ${this.camera?.canvas?.width??frame.width} × ${this.camera?.canvas?.height??frame.height}; JPEG ${frame.width} × ${frame.height}; backend ${result.frame_width??'—'} × ${result.frame_height??'—'}`,
      `YOLO input requested ${result.model_input_size_requested??'—'} px; actual tensor size unavailable`,
      `Preview ${g.containerWidth.toFixed(1)} × ${g.containerHeight.toFixed(1)} CSS px; overlay ${this.overlay.width} × ${this.overlay.height} backing px`,
      `DPR ${globalThis.devicePixelRatio||1}; fit ${g.fit}; scale ${g.scale.toFixed(4)}; offsets ${g.offsetX.toFixed(1)}, ${g.offsetY.toFixed(1)}`,
      `Raw box ${raw?.join(', ')||'—'}; screen box ${mapped?.map(value=>value.toFixed(1)).join(', ')||'—'}`,
      `Frame ${id}; detection age ${Math.round((result.detection_age_ms??0)+elapsed)} ms; capture ${rateText(this.captureRate)}; processed ${rateText(this.processRate)}`].join('\n');
    if($('#debug-enabled')?.checked)$('#live-debug-output').textContent=`${this.debugState}\n${this.debugLines.join('\n')}`;
  }
  status(name,message) {
    if($('#live-status-pill').textContent!==name)$('#live-status-pill').textContent=name;
    if($('#live-message').textContent!==message)$('#live-message').textContent=message;
  }
  stop(message='Assistance stopped.',state='PAUSED') {
    this.running=false;this.runId++;clearTimeout(this.timer);this.timer=null;
    globalThis.removeEventListener?.('resize',this.layoutHandler);
    globalThis.removeEventListener?.('orientationchange',this.layoutHandler);
    $('#live-quick-stop').hidden=true;
    clearTimeout(this.staleTimer);this.staleTimer=null;
    const finishedSessionId=this.sessionId;this.sessionId=null;
    this.audio?.stop();this.lastAudioStatus=null;
    this.socket?.close();this.socket=null;this.camera?.stop();this.camera=null;
    this.preview?.classList?.remove('show-processed');this.processedImage?.removeAttribute?.('src');
    this.inFlightRun=null;this.clearTarget();this.status(state,message);
    $('#live-candidate').textContent='—';$('#live-aim-ball').textContent='—';$('#live-age').textContent='—';
    if(finishedSessionId){
      fetch(`/api/sessions/${finishedSessionId}/finish`,{method:'POST',keepalive:true}).then(response=>{
        if(!response.ok)throw new Error('Session finish failed');
        $('#live-session-status').textContent='Session metadata saved locally. Open Analytics to review it.';
      }).catch(()=>{
        $('#live-session-status').textContent='Session finish could not be confirmed; refresh Analytics to check it.';
      });
    }
  }
}
