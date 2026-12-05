export class AudioEngine {
  constructor() {
    this.context=null; this.muted=false; this.volume=.2; this.speechEnabled=false;
    this.speechOnly=false; this.intervalMs=400; this.active=false; this.timer=null;
    this.target=null; this.lastSpoken=''; this.lastSpeechAt=0;
    this.lastLostAt=-Infinity;
    this.pendingTones=new Set();this.activeTones=new Set();
  }
  async start() {
    if (!this.context) this.context=new (window.AudioContext||window.webkitAudioContext)();
    await this.context.resume();
    return this.context.state==='running';
  }
  setTarget(target, mode='ball') {
    this.target=target ? {...target,mode} : null;
    if(!target)this.silence();
    if (this.speechOnly && target) this.speakDirection(target.direction);
  }
  setActive(value) {
    this.active=value;
    clearInterval(this.timer); this.timer=null;
    if (value) this.timer=setInterval(()=>this.pulse(),this.intervalMs);
    if (!value) this.target=null;
  }
  setIntervalMs(ms) {
    this.intervalMs=Math.max(300,Math.min(800,ms));
    if (this.active) this.setActive(true);
  }
  pulse() {
    if (!this.active || !this.target || this.muted || this.speechOnly) return;
    if (!this.context || this.context.state!=='running') return;
    const {pan,mode}=this.target;
    const frequency=mode==='goal'?650:410;
    this.tone(frequency,pan,mode==='goal'?.09:.075);
    if (mode==='goal') this.scheduleTone(()=>{
      if (this.active && this.target && !this.muted && !this.speechOnly) this.tone(780,pan,.07);
    },125);
  }
  tone(frequency,pan=0,duration=.1) {
    if (!this.context || this.context.state!=='running' || this.muted) return;
    const ctx=this.context, start=ctx.currentTime;
    const oscillator=ctx.createOscillator(), gain=ctx.createGain(), panner=ctx.createStereoPanner();
    const voice={oscillator,gain,panner};this.activeTones.add(voice);
    oscillator.type='sine'; oscillator.frequency.value=frequency;
    panner.pan.value=Math.max(-1,Math.min(1,pan));
    gain.gain.setValueAtTime(0,start);
    gain.gain.linearRampToValueAtTime(this.volume,start+.012);
    gain.gain.exponentialRampToValueAtTime(.001,start+duration);
    oscillator.connect(gain).connect(panner).connect(ctx.destination);
    oscillator.start(start); oscillator.stop(start+duration+.01);
    oscillator.onended=()=>{this.activeTones.delete(voice);oscillator.disconnect();gain.disconnect();panner.disconnect();};
  }
  async test(pan) { await this.start(); this.tone(500,pan,.22); }
  scheduleTone(callback,delay) {
    const timer=setTimeout(()=>{this.pendingTones.delete(timer);callback();},delay);
    this.pendingTones.add(timer);
  }
  confirm(message='Centered in view') {
    if (this.speechOnly) { this.announce(message); return; }
    this.tone(880,0,.12); this.scheduleTone(()=>this.tone(1100,0,.2),160);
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
  }
}
