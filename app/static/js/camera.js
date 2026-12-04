export class CameraCapture {
  constructor(video,onEnded) {
    this.video=video; this.onEnded=onEnded; this.stream=null;
    this.canvas=document.createElement('canvas'); this.ctx=this.canvas.getContext('2d');
  }
  async start() {
    if (!navigator.mediaDevices?.getUserMedia) throw new Error('Camera access is not supported in this browser.');
    try {
      this.stream=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:'environment'},width:{ideal:640},height:{ideal:360}},audio:false});
    } catch (error) {
      if (error.name==='NotAllowedError') throw new Error('Camera permission was denied. Allow camera access and retry.');
      throw new Error(`Camera unavailable: ${error.message}`);
    }
    this.video.srcObject=this.stream;
    for (const track of this.stream.getVideoTracks()) track.addEventListener('ended',this.onEnded,{once:true});
    await this.video.play();
  }
  capture() {
    if (!this.stream?.active || !this.video.videoWidth) throw new Error('Camera stream is unavailable.');
    const scale=Math.min(1,640/this.video.videoWidth,360/this.video.videoHeight);
    this.canvas.width=Math.round(this.video.videoWidth*scale);
    this.canvas.height=Math.round(this.video.videoHeight*scale);
    this.ctx.drawImage(this.video,0,0,this.canvas.width,this.canvas.height);
    return {image:this.canvas.toDataURL('image/jpeg',.65).split(',')[1],width:this.canvas.width,height:this.canvas.height};
  }
  stop() {
    for (const track of this.stream?.getTracks()||[]) track.stop();
    this.stream=null;this.video.pause();this.video.srcObject=null;
  }
}
