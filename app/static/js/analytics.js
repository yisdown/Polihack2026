const $=selector=>document.querySelector(selector);
const percentage=value=>value==null?'Unavailable':`${(value*100).toFixed(1)}%`;
const milliseconds=value=>value==null?'Unavailable':`${Math.round(value)} ms`;

export class AnalyticsView {
  constructor(fetcher=(...args)=>globalThis.fetch(...args)){this.fetcher=fetcher;this.sessions=[];}
  async refresh(){
    try{
      const response=await this.fetcher('/api/sessions');
      if(!response.ok)throw new Error(`Session API returned HTTP ${response.status}`);
      const payload=await response.json();
      this.sessions=payload.sessions;
      const select=$('#analytics-session-select');
      const previous=select.value;
      select.replaceChildren();
      for(const session of this.sessions){
        const option=document.createElement('option');
        option.value=session.id;
        option.textContent=`${new Date(session.started_at_ms).toLocaleString()} · ${session.modes.join(', ')||'No frames'} · ${session.status}`;
        select.append(option);
      }
      select.value=this.sessions.some(item=>item.id===previous)?previous:this.sessions[0]?.id||'';
      this.render();
    }catch(error){
      const origin=globalThis.location?.origin||'this server';
      $('#analytics-status').textContent=`Could not load local sessions from ${origin}: ${error.message}. Check that this is the updated server.`;
    }
  }
  render(){
    const session=this.sessions.find(item=>item.id===$('#analytics-session-select').value);
    const values=session?{
      duration:`${(session.duration_ms/1000).toFixed(1)} s`,
      frames:String(session.processed_frames),
      availability:percentage(session.tracking_availability),
      'aim-ball':percentage(session.aim_ball_availability),
      acquisition:milliseconds(session.average_acquisition_ms),
      alignment:milliseconds(session.average_alignment_ms),
      confidence:percentage(session.average_confidence),
      losses:String(session.target_losses),
      median:milliseconds(session.median_processing_ms),
      p95:milliseconds(session.p95_processing_ms),
      modes:String(session.mode_changes),
      attempts:String(session.attempts),
      accuracy:percentage(session.shot_accuracy)
    }:{};
    for(const key of ['duration','frames','availability','aim-ball','acquisition','alignment',
      'confidence','losses','median','p95','modes','attempts','accuracy']){
      $(`#analytics-${key}`).textContent=values[key]??'—';
    }
    $('#analytics-status').textContent=session?
      `${session.status==='active'?'Active':'Finished'} live session from ${new Date(session.started_at_ms).toLocaleString()}.`:
      'No live sessions have been recorded yet.';
  }
}
