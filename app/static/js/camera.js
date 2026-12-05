export function fittedDimensions(sourceWidth,sourceHeight,maxWidth,maxHeight) {
  if(!(sourceWidth>0&&sourceHeight>0))throw new Error('Invalid camera dimensions.');
  const scale=Math.min(1,maxWidth/sourceWidth,maxHeight/sourceHeight);
  return {width:Math.round(sourceWidth*scale),height:Math.round(sourceHeight*scale)};
}

export async function waitForVideoDimensions(video) {
  if(video.videoWidth>0&&video.videoHeight>0)return;
  await new Promise((resolve,reject)=>{
    let timer;
    const cleanup=()=>{clearTimeout(timer);video.removeEventListener('loadedmetadata',ready);video.removeEventListener('resize',ready);};
    const ready=()=>{if(video.videoWidth>0&&video.videoHeight>0){cleanup();resolve();}};
    video.addEventListener('loadedmetadata',ready);
    video.addEventListener('resize',ready);
    timer=setTimeout(()=>{cleanup();reject(new Error('Camera did not provide video dimensions.'));},5000);
    ready();
  });
}

export class CameraCapture {
  constructor(video,onEnded,onResize=()=>{}) {
    this.video=video; this.onEnded=onEnded; this.onResize=onResize; this.stream=null;
    this.cancelled=false;
    this.canvas=document.createElement('canvas'); this.ctx=this.canvas.getContext('2d');
    this.resizeHandler=()=>this.syncPreview();
  }
  syncPreview() {
    if(this.video.videoWidth>0&&this.video.videoHeight>0){
      this.video.parentElement.style.aspectRatio=`${this.video.videoWidth} / ${this.video.videoHeight}`;
      this.onResize(this.video.videoWidth,this.video.videoHeight);
    }
  }
  async start({width=640,height=720,facing='environment'}={}) {
    if(globalThis.isSecureContext===false)throw new Error('Camera requires HTTPS on a phone. Open the trusted HTTPS address.');
    if (!navigator.mediaDevices?.getUserMedia) throw new Error('Camera access is not supported in this browser.');
    if(!['environment','user'].includes(facing))throw new Error('Choose the rear or front camera.');
    try {
      this.stream=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:facing},width:{ideal:width},height:{ideal:height}},audio:false});
    } catch (error) {
      if (error.name==='NotAllowedError') throw new Error('Camera permission was denied. Allow camera access and retry.');
      throw new Error(`Camera unavailable: ${error.message}`);
    }
    if(this.cancelled){for(const track of this.stream.getTracks())track.stop();this.stream=null;throw new Error('Camera start was cancelled.');}
    this.video.srcObject=this.stream;
    for (const track of this.stream.getVideoTracks()) track.addEventListener('ended',this.onEnded,{once:true});
    await this.video.play();
    await waitForVideoDimensions(this.video);
    if(this.cancelled)throw new Error('Camera start was cancelled.');
    this.video.addEventListener?.('resize',this.resizeHandler);
    this.syncPreview();
    return this.stream.getVideoTracks()[0]?.getSettings?.().facingMode||null;
  }
  capture({width=640,height=720,quality=.82}={}) {
    if (!this.stream?.active || !this.video.videoWidth) throw new Error('Camera stream is unavailable.');
    const started=performance.now();
    const sourceWidth=this.video.videoWidth,sourceHeight=this.video.videoHeight;
    const size=fittedDimensions(sourceWidth,sourceHeight,width,height);
    if(this.canvas.width!==size.width)this.canvas.width=size.width;
    if(this.canvas.height!==size.height)this.canvas.height=size.height;
    this.ctx.drawImage(this.video,0,0,this.canvas.width,this.canvas.height);
    const drawnAt=performance.now();
    const output=image=>({image,width:this.canvas.width,height:this.canvas.height,sourceWidth,sourceHeight,
      draw_ms:drawnAt-started,encode_ms:performance.now()-drawnAt});
    if(!this.canvas.toBlob||typeof FileReader==='undefined')
      return output(this.canvas.toDataURL('image/jpeg',quality).split(',')[1]);
    return new Promise((resolve,reject)=>{
      this.canvas.toBlob(blob=>{
        if(!blob){reject(new Error('Camera JPEG encoding failed.'));return;}
        const reader=new FileReader();
        reader.onerror=()=>reject(new Error('Camera JPEG reading failed.'));
        reader.onload=()=>resolve(output(String(reader.result).split(',')[1]));
        reader.readAsDataURL(blob);
      },'image/jpeg',quality);
    });
  }
  stop() {
    this.cancelled=true;
    this.video.removeEventListener?.('resize',this.resizeHandler);
    const stream=this.stream;
    for (const track of stream?.getTracks()||[]) track.stop();
    this.stream=null;
    if(this.video.srcObject===stream){
      this.video.pause();this.video.srcObject=null;
      this.video.parentElement.style.aspectRatio='16 / 9';
    }
  }
}
