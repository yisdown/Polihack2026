export class AudioEngine {
  constructor() {
    this.context=null; this.muted=false; this.volume=.2; this.speechEnabled=false;
    this.speechOnly=false; this.intervalMs=400; this.active=false; this.timer=null;
    this.target=null; this.lastSpoken=''; this.lastSpeechAt=0;
    this.lastLostAt=-Infinity;
    this.lastPulseAt=-Infinity;this.ballSizeCue=null;
    this.aimTargets=null;this.nextAimMode='ball';this.pauseUntil=0;this.cueEndsAt=0;
    this.pendingTones=new Set();this.activeTones=new Set();
  }
  async start() {
    if (!this.context) this.context=new (window.AudioContext||window.webkitAudioContext)();
    await this.context.resume();
    return this.context.state==='running';
  }
  setTarget(target, mode='ball') {
    this.aimTargets=null;
    const previous=this.target;
    this.target=target ? {...target,mode} : null;
    if(!target){this.ballSizeCue=null;this.silence();}
    else if(mode==='ball'&&Number.isFinite(target.sizeCue)){
      const cue=Math.max(0,Math.min(1,target.sizeCue));
      this.ballSizeCue=this.ballSizeCue==null?cue:.65*this.ballSizeCue+.35*cue;
    }else this.ballSizeCue=null;
    if (this.speechOnly && target) this.speakDirection(target.direction);
    if(this.active&&target&&(!previous||previous.mode!==mode)){
      clearTimeout(this.timer);this.timer=null;
      if(performance.now()-this.lastPulseAt>=220)this.pulse();
      this.scheduleNextPulse();
    }
  }
  setAimTargets(ball,goal) {
    const previous=this.aimTargets;
    const hadBall=!!previous?.ball,hadGoal=!!previous?.goal;
    const nextBall=ball?{...ball,mode:'ball'}:null;
    const nextGoal=goal?{...goal,mode:'goal'}:null;
    this.aimTargets={ball:nextBall,goal:nextGoal};
    if(nextBall&&Number.isFinite(nextBall.sizeCue)){
      const cue=Math.max(0,Math.min(1,nextBall.sizeCue));
      this.ballSizeCue=this.ballSizeCue==null?cue:.65*this.ballSizeCue+.35*cue;
    }else this.ballSizeCue=null;
    if(!nextBall&&!nextGoal){this.target=null;this.silence();return;}
    const targetDisappeared=(hadBall&&!nextBall)||(hadGoal&&!nextGoal);
    if(targetDisappeared){this.silence();this.pauseUntil=0;}
    this.target=nextBall||nextGoal;
    if(this.speechOnly)this.speakDirection((nextGoal||nextBall).direction);
    if(this.active&&((!hadBall&&!hadGoal)||targetDisappeared)){
      clearTimeout(this.timer);this.timer=null;
      if((targetDisappeared||performance.now()-this.lastPulseAt>=220)&&performance.now()>=this.pauseUntil)this.pulse();
      this.scheduleNextPulse();
    }
  }
  setActive(value) {
    this.active=value;
    clearTimeout(this.timer); this.timer=null;
    if (value) this.scheduleNextPulse();
    if (!value) this.target=null;
  }
  setIntervalMs(ms) {
    this.intervalMs=Math.max(300,Math.min(800,ms));
    if (this.active){clearTimeout(this.timer);this.timer=null;this.scheduleNextPulse();}
  }
  effectiveIntervalMs() {
    if(this.aimTargets?.ball&&this.aimTargets.goal)
      return Math.max(300,Math.min(900,Math.round(this.intervalMs*(1.55-.9*(this.ballSizeCue??0)))));
    if(this.target?.mode!=='ball'||this.ballSizeCue==null)return this.intervalMs;
    return Math.max(240,Math.min(900,Math.round(this.intervalMs*(1.55-.9*this.ballSizeCue))));
  }
  scheduleNextPulse() {
    if(!this.active)return;
    clearTimeout(this.timer);
    const delay=Math.max(this.effectiveIntervalMs(),this.pauseUntil-performance.now(),
      this.cueEndsAt-performance.now());
    this.timer=setTimeout(()=>{
      this.timer=null;this.pulse();this.scheduleNextPulse();
    },delay);
  }
  pulse() {
    if (!this.active || !this.target || this.muted || this.speechOnly || performance.now()<this.pauseUntil ||
        (this.aimTargets&&performance.now()<this.cueEndsAt)) return;
    if (!this.context || this.context.state!=='running') return;
    let selected=this.target;
    if(this.aimTargets){
      const {ball,goal}=this.aimTargets;
      selected=ball&&goal?(this.nextAimMode==='ball'?ball:goal):ball||goal;
      if(!selected)return;
      this.nextAimMode=selected.mode==='ball'?'goal':'ball';
      this.target=selected;
    }
    const {pan,mode}=selected;
    this.lastPulseAt=performance.now();
    this.cueEndsAt=this.lastPulseAt+(mode==='goal'?245:205);
    if(mode==='goal'){
      const fresh=()=>this.active&&!this.muted&&!this.speechOnly&&
        (this.aimTargets?!!this.aimTargets.goal:this.target?.mode==='goal');
      for(const [index,pitch] of [1050,900,760].entries()){
        if(index===0)this.tone(pitch,pan,.065,.5);
        else this.scheduleTone(()=>{if(fresh())this.tone(pitch,selected.pan,.065,.5);},index*90);
      }
    }else{
      const pitch=Math.round(440+110*(this.ballSizeCue??0));
      this.tone(pitch,pan,.11,.6);
      this.scheduleTone(()=>{
        if(this.active&&!this.muted&&!this.speechOnly&&
           (this.aimTargets?!!this.aimTargets.ball:this.target?.mode==='ball'))
          this.tone(Math.round(pitch*1.25),this.aimTargets?.ball?.pan??this.target?.pan??selected.pan,.13,.42);
      },75);
    }
  }
  tone(frequency,pan=0,duration=.1,level=1) {
    if (!this.context || this.context.state!=='running' || this.muted) return;
    const ctx=this.context, start=ctx.currentTime;
    const oscillator=ctx.createOscillator(), gain=ctx.createGain(), panner=ctx.createStereoPanner();
    const voice={oscillator,gain,panner};this.activeTones.add(voice);
    oscillator.type='sine'; oscillator.frequency.value=frequency;
    panner.pan.value=Math.max(-1,Math.min(1,pan));
    gain.gain.setValueAtTime(0,start);
    gain.gain.linearRampToValueAtTime(this.volume*level,start+.012);
    gain.gain.exponentialRampToValueAtTime(.001,start+duration);
    oscillator.connect(gain).connect(panner).connect(ctx.destination);
    oscillator.start(start); oscillator.stop(start+duration+.01);
    oscillator.onended=()=>{this.activeTones.delete(voice);oscillator.disconnect();gain.disconnect();panner.disconnect();};
  }
  async test(pan) { await this.start(); this.tone(500,pan,.22); }
  async testCue(mode) {
    if(!['ball','goal'].includes(mode))throw new Error('Unknown sound');
    await this.start();
    this.silence();
    if(mode==='ball'){
      this.tone(440,0,.11,.6);
      this.scheduleTone(()=>this.tone(550,0,.13,.42),75);
    }else for(const [index,pitch] of [1050,900,760].entries()){
      if(index===0)this.tone(pitch,0,.065,.5);
      else this.scheduleTone(()=>this.tone(pitch,0,.065,.5),index*90);
    }
  }
  scheduleTone(callback,delay) {
    const timer=setTimeout(()=>{this.pendingTones.delete(timer);callback();},delay);
    this.pendingTones.add(timer);
  }
  confirm(message='Centered in view') {
    if (this.speechOnly) { this.announce(message); return; }
    this.tone(880,0,.12); this.scheduleTone(()=>this.tone(1100,0,.2),160);
  }
  confirmGoal() {
    if(this.speechOnly){this.announce('Goal centered in the camera image');return;}
    this.silence();
    clearTimeout(this.timer);this.timer=null;
    this.pauseUntil=performance.now()+400;
    this.tone(1180,0,.13,.55);
    this.scheduleTone(()=>this.tone(1480,0,.18,.5),155);
    this.scheduleNextPulse();
  }
  lost() {
    this.setTarget(null);
    const now=performance.now();
    if(now-this.lastLostAt<1500)return;
    this.lastLostAt=now;
    if (this.speechOnly) { this.announce('Target lost'); return; }
    this.tone(300,0,.16);
    if (this.speechEnabled) this.announce('Target lost');
  }
  announce(text) {
    if (!this.speechEnabled && !this.speechOnly || this.muted || !('speechSynthesis' in window)) return;
    window.speechSynthesis.cancel();
    const utterance=new SpeechSynthesisUtterance(text); utterance.rate=.95; utterance.volume=Math.min(1,this.volume*2);
    window.speechSynthesis.speak(utterance);
  }
  speakDirection(direction) {
    const now=performance.now();
    if (direction!==this.lastSpoken || now-this.lastSpeechAt>2500) {
      this.announce(direction); this.lastSpoken=direction; this.lastSpeechAt=now;
    }
  }
  silence() {
    this.cueEndsAt=0;
    for(const timer of this.pendingTones)clearTimeout(timer);
    this.pendingTones.clear();
    for(const {oscillator,gain} of this.activeTones){
      gain.gain.setValueAtTime(0,this.context.currentTime);
      try{oscillator.stop();}catch{}
    }
    if ('speechSynthesis' in window) window.speechSynthesis.cancel();
  }
  stop() {
    this.setActive(false);
    this.silence();
    if ('speechSynthesis' in window) window.speechSynthesis.cancel();
    this.lastSpoken='';
    this.lastLostAt=-Infinity;
    this.lastPulseAt=-Infinity;this.ballSizeCue=null;
    this.aimTargets=null;this.nextAimMode='ball';this.pauseUntil=0;this.cueEndsAt=0;
  }
}
