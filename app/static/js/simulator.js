import {DirectionTracker} from './guidance.js';

export class Simulator {
  constructor(audio,onUpdate) {
    this.audio=audio; this.onUpdate=onUpdate;
    this.tracker=new DirectionTracker(); this.active=false; this.mode='ball';
    this.ballX=.5; this.goalX=.5; this.confidence=.9; this.visible=true; this.loss=false;
    this.lastStatus='paused'; this.canvas=document.querySelector('#field');
    this.ctx=this.canvas.getContext('2d'); this.draw();
  }
  start() {
    this.active=true; this.tracker.reset(); this.audio.setActive(true); this.tick();
  }
  stop() {
    this.active=false; this.tracker.reset(); this.audio.stop(); this.lastStatus='paused';
    this.onUpdate({status:'paused',target:null,mode:this.mode,confidence:this.confidence}); this.draw();
  }
  update(changes) {
    const previousMode=this.mode; Object.assign(this,changes);
    if (previousMode!==this.mode) this.tracker.reset();
    this.draw(); if (this.active) this.tick();
  }
  tick() {
    if (!this.active) return;
    const x=this.mode==='ball'?this.ballX:this.goalX;
    const valid=this.visible && !this.loss && this.confidence>=this.tracker.config.confidenceThreshold;
    const target=this.tracker.update(valid?x:null,this.confidence,performance.now());
    const status=target?target.status:(this.lastStatus==='tracking'||this.lastStatus==='aligned'?'target_lost':'searching');
    if (status==='target_lost') this.audio.lost();
    if (target && target.status==='aligned' && this.lastStatus!=='aligned') this.audio.confirm();
    this.audio.setTarget(target,this.mode);
    this.lastStatus=status;
    this.onUpdate({status,target,mode:this.mode,confidence:this.confidence});
    this.draw();
  }
  draw() {
    const c=this.ctx,w=this.canvas.width,h=this.canvas.height;
    c.fillStyle='#153920'; c.fillRect(0,0,w,h);
    c.strokeStyle='#b4d7a977';c.lineWidth=3;c.strokeRect(38,35,w-76,h-70);
    c.beginPath();c.moveTo(w/2,35);c.lineTo(w/2,h-35);c.stroke();
    c.beginPath();c.arc(w/2,h/2,65,0,Math.PI*2);c.stroke();
    c.setLineDash([6,9]);c.strokeStyle='#d5ff78aa';c.beginPath();c.moveTo(w/2,h-40);c.lineTo(w/2,55);c.stroke();c.setLineDash([]);
    const gx=38+this.goalX*(w-76),bx=38+this.ballX*(w-76);
    c.strokeStyle='#b4e8d1';c.lineWidth=7;c.beginPath();c.moveTo(gx-70,75);c.lineTo(gx+70,75);c.stroke();
    c.fillStyle='#e7f7e1';c.beginPath();c.arc(bx,h*.7,17,0,Math.PI*2);c.fill();
    c.strokeStyle='#07100c';c.lineWidth=3;c.beginPath();c.arc(bx,h*.7,17,0,Math.PI*2);c.stroke();
    if (this.active && this.visible && !this.loss && this.confidence>=this.tracker.config.confidenceThreshold) {
      c.strokeStyle='#d5ff78';c.lineWidth=4;
      if(this.mode==='ball') c.strokeRect(bx-30,h*.7-30,60,60);
      else c.strokeRect(gx-83,43,166,63);
    }
    if (!this.visible || this.loss) {c.fillStyle='#07100cbb';c.fillRect(0,0,w,h);c.fillStyle='#f1f7f1';c.font='bold 24px system-ui';c.textAlign='center';c.fillText(this.loss?'SIMULATED TRACKING LOSS':'TARGET HIDDEN',w/2,h/2);}
  }
}
