export class RateMeter {
  constructor(windowMs=2000) {this.windowMs=windowMs;this.times=[];}
  mark(now) {this.times.push(now);this.times=this.times.filter(time=>now-time<=this.windowMs);}
  rate() {
    if(this.times.length<2)return null;
    const duration=this.times.at(-1)-this.times[0];
    return duration>0 ? 1000*(this.times.length-1)/duration : null;
  }
  reset() {this.times=[];}
}
