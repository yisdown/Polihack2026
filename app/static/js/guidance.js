export const DEFAULTS = Object.freeze({confidenceThreshold:.45, threshold:.15, hysteresis:.04, alpha:.35, staleMs:500});

export function clampPan(x) {
  if (!Number.isFinite(x)) throw new Error('Target position must be finite');
  return Math.max(-1, Math.min(1, 2*x-1));
}

export function directionForPan(pan, threshold=.15) {
  if (!Number.isFinite(pan) || threshold < 0 || threshold >= 1) throw new Error('Invalid pan or threshold');
  return pan < -threshold ? 'left' : pan > threshold ? 'right' : 'center';
}

export class DirectionTracker {
  constructor(options={}) { this.config={...DEFAULTS,...options}; this.reset(); }
  reset() { this.pan=null; this.direction='center'; this.lastValid=null; }
  update(x, confidence, now=performance.now()) {
    const c=this.config;
    if (x==null || confidence<c.confidenceThreshold) { this.reset(); return null; }
    if (!Number.isFinite(confidence) || confidence>1 || confidence<0) throw new Error('Invalid confidence');
    const raw=clampPan(x);
    this.pan=this.pan==null ? raw : c.alpha*raw+(1-c.alpha)*this.pan;
    if (this.direction==='left') this.direction=this.pan > -c.threshold+c.hysteresis ? 'center':'left';
    else if (this.direction==='right') this.direction=this.pan < c.threshold-c.hysteresis ? 'center':'right';
    else this.direction=directionForPan(this.pan,c.threshold+c.hysteresis);
    this.lastValid=now;
    return {normalizedX:(this.pan+1)/2,pan:this.pan,direction:this.direction,confidence,status:this.direction==='center'?'aligned':'tracking'};
  }
  current(now=performance.now()) {
    if (this.lastValid==null || now-this.lastValid>this.config.staleMs) { this.reset(); return null; }
    return {normalizedX:(this.pan+1)/2,pan:this.pan,direction:this.direction,status:this.direction==='center'?'aligned':'tracking'};
  }
}
