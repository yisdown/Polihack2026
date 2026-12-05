export function fittedDimensions(sourceWidth,sourceHeight,maxWidth,maxHeight) {
  if(!(sourceWidth>0&&sourceHeight>0))throw new Error('Invalid camera dimensions.');
  const scale=Math.min(1,maxWidth/sourceWidth,maxHeight/sourceHeight);
  return {width:Math.round(sourceWidth*scale),height:Math.round(sourceHeight*scale)};
}

export class CameraCapture {
  constructor(video,onEnded) {
    this.video=video; this.onEnded=onEnded; this.stream=null;
    this.cancelled=false;
    this.canvas=document.createElement('canvas'); this.ctx=this.canvas.getContext('2d');
  }
  async start({width=640,facing='environment'}={}) {
    if(globalThis.isSecureContext===false)throw new Error('Camera requires HTTPS on a phone. Open the trusted HTTPS address.');
    if (!navigator.mediaDevices?.getUserMedia) throw new Error('Camera access is not supported in this browser.');
    if(!['environment','user'].includes(facing))throw new Error('Choose the rear or front camera.');
    try {
      this.stream=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:facing},width:{ideal:width},height:{ideal:Math.min(720,Math.round(width*9/16))}},audio:false});
    } catch (error) {
      if (error.name==='NotAllowedError') throw new Error('Camera permission was denied. Allow camera access and retry.');
      throw new Error(`Camera unavailable: ${error.message}`);
    }
    if(this.cancelled){for(const track of this.stream.getTracks())track.stop();this.stream=null;throw new Error('Camera start was cancelled.');}
    this.video.srcObject=this.stream;
    for (const track of this.stream.getVideoTracks()) track.addEventListener('ended',this.onEnded,{once:true});
    await this.video.play();
    if(this.cancelled)throw new Error('Camera start was cancelled.');
    this.video.parentElement.style.aspectRatio=`${this.video.videoWidth} / ${this.video.videoHeight}`;
    return this.stream.getVideoTracks()[0]?.getSettings?.().facingMode||null;
  }
  capture({width=640,height=720,quality=.82}={}) {
    if (!this.stream?.active || !this.video.videoWidth) throw new Error('Camera stream is unavailable.');
    const size=fittedDimensions(this.video.videoWidth,this.video.videoHeight,width,height);
    this.canvas.width=size.width;
    this.canvas.height=size.height;
    this.ctx.drawImage(this.video,0,0,this.canvas.width,this.canvas.height);
    return {image:this.canvas.toDataURL('image/jpeg',quality).split(',')[1],width:this.canvas.width,height:this.canvas.height};
  }
  stop() {
    this.cancelled=true;
    const stream=this.stream;
    for (const track of stream?.getTracks()||[]) track.stop();
    this.stream=null;
    if(this.video.srcObject===stream){
      this.video.pause();this.video.srcObject=null;
      this.video.parentElement.style.aspectRatio='16 / 9';
    }
  }
}
