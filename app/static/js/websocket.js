export class VisionSocket {
  constructor() {this.socket=null;this.pending=null;this.closed=true;}
  async connect() {
    const scheme=location.protocol==='https:'?'wss:':'ws:';
    const socket=new WebSocket(`${scheme}//${location.host}/ws/vision`);
    this.socket=socket;this.closed=false;
    await new Promise((resolve,reject)=>{
      const timer=setTimeout(()=>reject(new Error('Vision connection timed out.')),3000);
      socket.onopen=()=>{clearTimeout(timer);resolve();};
      socket.onerror=()=>{clearTimeout(timer);reject(new Error('Vision connection failed.'));};
    });
    socket.onmessage=event=>{
      let result;
      try {result=JSON.parse(event.data);} catch {return;}
      const pending=this.pending;
      if (!pending) {if(result.error)this.onError?.(result.error);return;}
      if (result.frame_id!==pending.id && result.frame_id!==null) return;
      clearTimeout(pending.timer);this.pending=null;
      if (result.error) pending.reject(new Error(result.error)); else pending.resolve(result);
    };
    socket.onclose=()=>{this.closed=true;this.rejectPending(new Error('Vision connection lost.'));this.onClose?.();};
    socket.onerror=()=>{this.rejectPending(new Error('Vision connection failed.'));};
  }
  send(frameId,image,mode='ball',sessionId=null,capturedAtMs=null) {
    if (this.closed || this.socket?.readyState!==WebSocket.OPEN) return Promise.reject(new Error('Vision connection is closed.'));
    if (this.pending) return Promise.reject(new Error('A frame is already in flight.'));
    return new Promise((resolve,reject)=>{
      const timer=setTimeout(()=>{this.pending=null;reject(new Error('Vision response timed out.'));this.close();},2000);
      this.pending={id:frameId,resolve,reject,timer};
      this.socket.send(JSON.stringify({frame_id:frameId,mode,image,...(sessionId?{session_id:sessionId}:{}),
        ...(capturedAtMs==null?{}:{captured_at_ms:capturedAtMs})}));
    });
  }
  rejectPending(error) {
    if (!this.pending) return;
    clearTimeout(this.pending.timer);this.pending.reject(error);this.pending=null;
  }
  close() {
    this.closed=true;this.rejectPending(new Error('Vision connection closed.'));
    this.socket?.close();this.socket=null;
  }
}
