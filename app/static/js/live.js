import {CameraCapture} from './camera.js';
import {VisionSocket} from './websocket.js';
import {RateMeter} from './metrics.js';
import {previewGeometry,mapBox,canvasBackingSize} from './preview_geometry.js';

const $=selector=>document.querySelector(selector);
const rateText=meter=>meter.rate()==null?'—':`${meter.rate().toFixed(1)} fps`;

export function ballSizeCue(bbox,frameWidth,frameHeight) {
  if(!Array.isArray(bbox)||bbox.length!==4||!(frameWidth>0&&frameHeight>0))return null;
  const width=bbox[2]-bbox[0],height=bbox[3]-bbox[1];
  if(!(width>0&&height>0))return null;
  const diameter=Math.sqrt(width*height)/Math.min(frameWidth,frameHeight);
  return Math.max(0,Math.min(1,(diameter-.035)/.185));
}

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
    this.lastCaptureAt=null;this.lastSentAt=null;this.lastResponseAt=null;this.lastFreshAt=null;this.watchdogReason=null;
    this.scheduledAt=null;this.watchdogDeadline=null;this.watchdogCount=0;this.lastCandidate=null;
    this.diagnosticEntries=[];this.latestTiming=null;
    this.captureRate=new RateMeter();this.sendRate=new RateMeter();this.processRate=new RateMeter();
    this.intervalMs=125;this.staleMs=500;this.quality=.82;this.captureWidth=640;this.captureHeight=720;this.debugLines=[];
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
    this.lastCaptureAt=null;this.lastSentAt=null;this.lastResponseAt=null;this.lastFreshAt=null;this.watchdogReason=null;
    this.scheduledAt=null;this.watchdogDeadline=null;this.watchdogCount=0;this.lastCandidate=null;
    this.diagnosticEntries=[];this.latestTiming=null;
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
      this.quality=config.jpeg_quality;this.captureWidth=config.capture_width;this.captureHeight=config.capture_height||720;
      this.modelName=config.model_name;this.acquireConfidence=config.confidence_threshold;
      this.retainConfidence=config.retention_confidence_threshold;this.modelFloor=config.model_candidate_floor;
      this.modelSize=config.model_input_size;
      this.leftMarkerId=config.goal_left_marker_id;this.rightMarkerId=config.goal_right_marker_id;
      await socket.connect();
      const actualFacing=await camera.start({width:this.captureWidth,height:this.captureHeight,facing:$('#live-camera-facing').value||'environment'});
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
    const delay=Math.max(0,delayMs);
    this.scheduledAt=performance.now()+delay;
    this.timer=setTimeout(()=>this.loop(run),delay);
  }
  async loop(run) {
    if(!this.running||this.runId!==run)return;
    this.timer=null;
    if(this.inFlightRun===run){this.dropped++;this.updateMetrics();this.schedule(run,this.intervalMs);return;}
    this.inFlightRun=run;
    let nextDelay=this.intervalMs;
    const started=performance.now();
    const scheduleDrift=this.scheduledAt==null?null:Math.max(0,started-this.scheduledAt);
    try {
      const frame=await this.camera.capture({width:this.captureWidth,height:this.captureHeight,quality:this.quality});
      if(!this.running||this.runId!==run)return;
      const capturedAt=started,captureEnd=performance.now();this.captureRate.mark(captureEnd);
      const captureGap=this.lastCaptureAt==null?null:capturedAt-this.lastCaptureAt;
      this.lastCaptureAt=capturedAt;
      const id=++this.frameId;
      const sentAt=performance.now();
      this.lastSentAt=sentAt;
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
      const now=performance.now(),elapsed=now-sentAt,frameAge=now-capturedAt;
      const responseGap=this.lastResponseAt==null?null:now-this.lastResponseAt;
      this.lastResponseAt=now;
      this.latestTiming={capture_ms:captureEnd-capturedAt,draw_ms:frame.draw_ms,encode_ms:frame.encode_ms,
        capture_gap_ms:captureGap,encoding:frame.encoding,
        schedule_drift_ms:scheduleDrift,serialization_ms:sentAt-captureEnd,
        round_trip_ms:elapsed,frame_age_ms:frameAge,response_gap_ms:responseGap,
        server_elapsed_ms:result.server_elapsed_ms,decode_ms:result.decode_ms,storage_ms:result.storage_ms,
        storage_queue_depth:result.storage_queue_depth,storage_errors:result.storage_errors,
        inference_ms:result.inference_ms,jpeg_bytes:Math.floor(frame.image.length*3/4)};
      nextDelay=Math.max(0,(result.next_frame_after_ms??this.intervalMs)+8);
      if(result.status==='throttled'||result.status==='dropped') {
        if(result.status==='throttled')this.throttled++;else this.dropped++;
        this.recordDiagnostic(result,id,'rate_limited');
        this.addDebug(`frame ${id}: ${result.status}, retry ${Math.round(result.next_frame_after_ms||0)} ms`);
        this.updateMetrics();
      } else {
        this.processRate.mark(now);
        $('#live-processing').textContent=`${Math.round(result.processing_ms)} ms`;
        $('#live-latency').textContent=`${Math.round(elapsed)} ms`;
        $('#live-candidate').textContent=this.mode==='ball'?(result.candidate_count?`${(result.max_candidate_confidence*100).toFixed(1)}%`:'None'):`${result.marker_count??0} / 2`;
        this.lastCandidate={confidence:result.max_candidate_confidence??null,
          rejection_reason:result.candidate_rejection_reason??null,at:now,frame_id:id};
        if(frameAge>this.staleMs){
          this.dropped++;
          this.clearTarget();$('#live-aim-ball').textContent='—';this.watchdogReason='late_response';
          this.status('TEMPORARILY UNAVAILABLE','Processed frame arrived too late; directional audio stopped.');
          this.recordDiagnostic(result,id,'late_response');
          this.addDebug(`frame ${id}: frame age ${Math.round(frameAge)} ms exceeds freshness limit`);
          if(this.geometry)this.updateDebugState(result,frame,frameAge,id);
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
          const displayAge=performance.now()-capturedAt;
          if(displayAge>this.staleMs){
            this.clearTarget();this.watchdogReason='display_delay';
            this.status('TEMPORARILY UNAVAILABLE','Processed frame became old before display; directional audio stopped.');
            this.recordDiagnostic(result,id,'display_delay');
          }else{
            this.render(result,frame,displayAge);
            this.recordDiagnostic(result,id,result.target?.fresh?'fresh_target':result.candidate_rejection_reason||'no_target');
          }
          this.updateDebugState(result,frame,displayAge,id);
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
    if($('#live-show-processed')?.checked && (this.mode==='ball'||this.mode==='aim')){
      for(const candidate of result.raw_candidates||[])
        this.box(candidate.bbox,false,`RAW ${Math.round(candidate.confidence*100)}%`,'#60a5fa');
      const trackedBox=(this.mode==='ball'?result.target:result.ball_target)?.bbox;
      if(trackedBox)this.box(trackedBox,false,'SMOOTHED','#f59e0b');
    }
    const age=(result.detection_age_ms??0)+elapsed;
    const target=result.target?.fresh===true && age<this.staleMs ? result.target : null;
    const retained=result.track;
    if(result.target_lost_event){this.losses++;$('#live-losses').textContent=String(this.losses);}
    if(target){
      this.lastFreshAt=performance.now();this.watchdogReason=null;
      if(this.mode==='ball')this.box(target.raw_bbox||target.bbox,false,`BALL ${Math.round(target.confidence*100)}%`);
      else this.box([target.center[0]-7,target.center[1]-7,target.center[0]+7,target.center[1]+7],false,'GOAL CENTER');
      $('#live-direction').textContent=target.direction.toUpperCase();
      $('#live-confidence').textContent=this.mode==='ball'?`${Math.round(target.confidence*100)}%`:'Both markers';
      const centered=result.status==='aligned';
      const noun=this.mode==='ball'?'Ball':'Goal midpoint';
      this.status(centered?`${this.mode==='ball'?'BALL':'GOAL'} CENTERED`:'TRACKING',centered?`${noun} centered in the camera image. Body alignment is not confirmed.`:`${noun} detected ${target.direction} in the camera image.`);
      const audioTarget={pan:target.pan,direction:target.direction};
      if(this.mode==='ball')audioTarget.sizeCue=ballSizeCue(target.raw_bbox||target.bbox,
        result.frame_width||frame.width,result.frame_height||frame.height);
      if(this.mode!=='aim')this.audio?.setTarget(audioTarget,this.mode==='ball'?'ball':'goal');
      if(centered&&this.lastAudioStatus!=='aligned'){
        if(this.mode==='ball')this.audio?.confirm(`${noun} centered in the camera image`);
        else this.audio?.confirmGoal?.();
      }
      this.lastAudioStatus=result.status;
      this.watchStale(age);
    } else if(this.mode==='ball'&&retained){
      this.box(retained.bbox,true,`LAST SEEN ${Math.round(retained.age_ms)} ms AGO`);
      $('#live-direction').textContent=`LAST ${retained.last_direction.toUpperCase()}`;
      $('#live-confidence').textContent=`${Math.round(retained.last_confidence*100)}% last`;
      this.status('TEMPORARILY UNAVAILABLE','Waiting for a fresh ball detection. Last position is shown with a dashed box.');
      this.audio?.setTarget(null);this.lastAudioStatus=null;
      this.watchStale(age);
    } else {
      clearTimeout(this.staleTimer);
      this.clearTarget(this.mode!=='aim');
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
      const ballAudio=ball?{pan:ball.pan,direction:ball.direction,
        sizeCue:ballSizeCue(ball.raw_bbox||ball.bbox,result.frame_width||frame.width,
          result.frame_height||frame.height)}:null;
      const goalAudio=target?{pan:target.pan,direction:target.direction}:null;
      this.audio?.setAimTargets?.(ballAudio,goalAudio);
      if(ball&&!target){
        this.lastFreshAt=performance.now();this.watchdogReason=null;
        $('#live-direction').textContent=`BALL ${ball.direction.toUpperCase()}`;
        $('#live-confidence').textContent=`Ball ${Math.round(ball.confidence*100)}%`;
        this.status('TRACKING BALL',`Ball detected ${ball.direction} in the camera image. Goal markers unavailable.`);
        this.watchStale(ballAge);
      }
    }
    if(result.target_lost_event&&!target&&!(this.mode==='aim'&&result.ball_target?.fresh===true))this.audio?.lost();
    const displayedAge=this.mode==='aim'&&!target&&result.ball_target?.fresh===true
      ?(result.ball_detection_age_ms??0)+elapsed
      :result.detection_age_ms==null?null:result.detection_age_ms+elapsed;
    $('#live-age').textContent=displayedAge==null?'—':`${Math.round(displayedAge)} ms`;
  }
  watchStale(ageMs) {
    clearTimeout(this.staleTimer);
    if(!this.running)return;
    const run=this.runId;
    this.watchdogDeadline=performance.now()+Math.max(0,this.staleMs-ageMs);
    this.staleTimer=setTimeout(()=>{
      if(this.running&&this.runId===run){
        this.watchdogCount++;
        this.clearTarget();$('#live-aim-ball').textContent='—';$('#live-age').textContent=`≥${this.staleMs} ms`;
        const sinceResponse=this.lastResponseAt==null?Infinity:performance.now()-this.lastResponseAt;
        this.watchdogReason=sinceResponse>=this.staleMs?'no_recent_response':'no_fresh_detection';
        const candidate=this.lastCandidate;
        if(candidate&&this.mode==='ball')$('#live-candidate').textContent=candidate.confidence==null?'None (last frame)':
          `${(candidate.confidence*100).toFixed(1)}% last · ${Math.round(performance.now()-candidate.at)} ms old`;
        this.recordDiagnostic({status:'watchdog',max_candidate_confidence:candidate?.confidence,
          candidate_rejection_reason:candidate?.rejection_reason},this.frameId,this.watchdogReason);
        this.status('TEMPORARILY UNAVAILABLE',this.watchdogReason==='no_recent_response'
          ?'No recent processed frame; directional audio stopped.'
          :'No fresh target detection; directional audio stopped.');
      }
    },Math.max(0,this.staleMs-ageMs));
  }
  box(bbox,retained,label,color=null) {
    const [x1,y1,x2,y2]=this.geometry?mapBox(bbox,this.geometry):bbox;
    const ink=color||(retained?'#f0c77b':'#c9fa66');
    this.context.strokeStyle=ink;this.context.lineWidth=3;
    this.context.setLineDash(retained?[9,7]:[]);
    this.context.strokeRect(x1,y1,x2-x1,y2-y1);
    this.context.setLineDash([]);
    this.context.fillStyle=ink;this.context.font='bold 16px system-ui';
    this.context.fillText(label,x1,Math.max(20,y1-8));
  }
  clearTarget(silence=true) {
    this.context.clearRect(0,0,this.geometry?.containerWidth||this.overlay.width,this.geometry?.containerHeight||this.overlay.height);
    $('#live-direction').textContent='—';$('#live-confidence').textContent='—';
    if(silence)this.audio?.setTarget(null);
    this.lastAudioStatus=null;
  }
  updateMetrics() {
    $('#live-capture-fps').textContent=rateText(this.captureRate);
    $('#live-sent-fps').textContent=rateText(this.sendRate);
    $('#live-fps').textContent=rateText(this.processRate);
    $('#live-dropped').textContent=`${this.dropped} / ${this.throttled}`;
  }
  recordDiagnostic(result,id,outcome) {
    this.diagnosticEntries.push({at_ms:Math.round(performance.now()),frame_id:id,mode:this.mode,
      outcome,status:result.status,candidate_count:result.candidate_count??null,
      best_confidence:result.max_candidate_confidence??null,
      selected_confidence:result.target?.confidence??result.candidate_confidence??null,
      rejection_reason:result.candidate_rejection_reason??null,
      track_id:result.track_id??null,consecutive_misses:result.consecutive_misses??null,
      raw_candidates:result.raw_candidates??[],tracked_bbox:result.target?.bbox??null,
      target_lost_event:!!result.target_lost_event,watchdog_reason:this.watchdogReason,
      timing:this.latestTiming,last_capture_at_ms:this.lastCaptureAt,last_sent_at_ms:this.lastSentAt,
      last_response_at_ms:this.lastResponseAt,last_valid_at_ms:this.lastFreshAt,
      scheduled_next_at_ms:this.scheduledAt,watchdog_deadline_ms:this.watchdogDeadline,
      candidate_age_ms:this.lastCandidate==null?null:Math.round(performance.now()-this.lastCandidate.at),
      watchdog_count:this.watchdogCount,guidance_target_active:!!this.audio?.target&&!this.audio?.muted});
    this.diagnosticEntries=this.diagnosticEntries.slice(-500);
  }
  exportDiagnostics() {
    const blob=new Blob([JSON.stringify({model:this.modelName,created_at:new Date().toISOString(),
      entries:this.diagnosticEntries},null,2)],{type:'application/json'});
    const url=URL.createObjectURL(blob),link=document.createElement('a');
    link.href=url;link.download='blindkick-vision-diagnostics.json';link.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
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
    const timing=this.latestTiming||{};
    const fmt=value=>Number.isFinite(value)?Math.round(value):'—';
    const orientation=globalThis.screen?.orientation?.type||((globalThis.innerHeight||0)>(globalThis.innerWidth||0)?'portrait':'landscape');
    this.debugState=[`Model ${this.modelName||'—'}; mode ${this.mode}; state ${result.status||'—'}`,
      `Video ${this.video.videoWidth} × ${this.video.videoHeight} (${orientation})`,
      `Capture canvas ${this.camera?.canvas?.width??frame.width} × ${this.camera?.canvas?.height??frame.height}; JPEG ${frame.width} × ${frame.height}; backend ${result.frame_width??'—'} × ${result.frame_height??'—'}`,
      `JPEG ${fmt(timing.jpeg_bytes)} bytes at quality ${this.quality}; YOLO input requested ${result.model_input_size_requested??this.modelSize??'—'} px`,
      `Preview ${g.containerWidth.toFixed(1)} × ${g.containerHeight.toFixed(1)} CSS px; overlay ${this.overlay.width} × ${this.overlay.height} backing px`,
      `DPR ${globalThis.devicePixelRatio||1}; fit ${g.fit}; scale ${g.scale.toFixed(4)}; offsets ${g.offsetX.toFixed(1)}, ${g.offsetY.toFixed(1)}`,
      `Model candidates (floor ${this.modelFloor??'—'}) ${(result.raw_candidates||[]).map(item=>`${item.confidence}:${item.bbox.join(',')}`).join(' | ')||'—'}`,
      `Selected ${fmt((result.target?.confidence??result.candidate_confidence)*100)}%; rejected ${result.candidate_rejection_reason||'—'}; track ${result.track_id??'—'}; misses ${result.consecutive_misses??'—'}`,
      `Smoothed box ${result.target?.bbox?.join(', ')||'—'}; final screen box ${mapped?.map(value=>value.toFixed(1)).join(', ')||'—'}`,
      `Thresholds acquire ${this.acquireConfidence??'—'}, retain ${this.retainConfidence??'—'}; audio ${this.audio?.target?'directional':'silent'}`,
      `Capture ${fmt(timing.capture_ms)} ms (draw ${fmt(timing.draw_ms)}, encode ${fmt(timing.encode_ms)}, ${timing.encoding||'—'}); gap ${fmt(timing.capture_gap_ms)} ms; RTT ${fmt(timing.round_trip_ms)} ms; server ${fmt(timing.server_elapsed_ms)} ms (decode ${fmt(timing.decode_ms)}, inference ${fmt(timing.inference_ms)}, latest async storage ${fmt(timing.storage_ms)})`,
      `Encode/serialize ${fmt(timing.serialization_ms)} ms; schedule drift ${fmt(timing.schedule_drift_ms)} ms; queue ${timing.storage_queue_depth??'—'}; storage errors ${timing.storage_errors??'—'}`,
      `Last capture ${fmt(this.lastCaptureAt)} ms; sent ${fmt(this.lastSentAt)} ms; response ${fmt(this.lastResponseAt)} ms; valid ${fmt(this.lastFreshAt)} ms; next ${fmt(this.scheduledAt)} ms; watchdog deadline ${fmt(this.watchdogDeadline)} ms; watchdog count ${this.watchdogCount}`,
      `Frame ${id}; age ${fmt((result.detection_age_ms??0)+elapsed)} ms; response gap ${fmt(timing.response_gap_ms)} ms; since fresh ${fmt(this.lastFreshAt==null?null:performance.now()-this.lastFreshAt)} ms`,
      `Watchdog ${this.watchdogReason||'—'}; capture ${rateText(this.captureRate)}; sent ${rateText(this.sendRate)}; processed ${rateText(this.processRate)}; dropped ${this.dropped}; throttled ${this.throttled}`].join('\n');
    if($('#debug-enabled')?.checked)$('#live-debug-output').textContent=`${this.debugState}\n${this.debugLines.join('\n')}`;
  }
  status(name,message) {
    if($('#live-status-pill').textContent!==name)$('#live-status-pill').textContent=name;
    if($('#live-message').textContent!==message)$('#live-message').textContent=message;
  }
  stop(message='Assistance stopped.',state='PAUSED') {
    if(this.running)this.recordDiagnostic({status:state},this.frameId,'stopped');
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
