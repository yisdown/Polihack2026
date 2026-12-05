import {AudioEngine} from './audio.js';
import {Simulator} from './simulator.js';
import {LiveAssistant} from './live.js';
import {TrainingFlow,STAGE_LABELS} from './training.js';
import {AnalyticsView} from './analytics.js';

const $=selector=>document.querySelector(selector);
const audio=new AudioEngine();
const simulator=new Simulator(audio,render);
const live=new LiveAssistant(audio);
const training=new TrainingFlow();
const analytics=new AnalyticsView();
let lastAnnounced='';

const trainingMessages={
  FIND_BALL:'Use Find ball in the live view. A coach advances the stage manually.',
  BALL_ALIGNED:'Ball image position reviewed by the coach. This does not confirm body alignment.',
  FIND_GOAL:'Use Find goal or Aim assist in the live view. A coach advances the stage manually.',
  GOAL_ALIGNED:'Goal image position reviewed by the coach. This does not confirm body alignment.',
  AWAIT_COACH_CONFIRMATION:'Waiting for the coach to confirm readiness in person.',
  RECORD_ATTEMPT:'Coach confirmation recorded. Enter the observed shot outcome manually.',
  RESET:'Outcome recorded or stage reset. Advance to Find ball for another attempt.',
  IDLE:'Check coach presence, then start a supervised session.'
};

function renderTraining(message=trainingMessages[training.stage]){
  document.querySelectorAll('[data-training-stage]').forEach(node=>node.textContent=STAGE_LABELS[training.stage]);
  $('#training-message').textContent=message;
  const {attempts,successes,misses}=training.summary;
  $('#training-attempts').textContent=String(attempts);
  $('#training-successes').textContent=String(successes);
  $('#training-misses').textContent=String(misses);
  const active=training.stage!=='IDLE',present=training.coachPresent;
  const canAdvance=['FIND_BALL','BALL_ALIGNED','FIND_GOAL','GOAL_ALIGNED','RESET'].includes(training.stage);
  document.querySelectorAll('[data-training-action]').forEach(button=>{
    const action=button.dataset.trainingAction;
    button.disabled=action==='start'?!present||active:
      action==='end'?!active:
      action==='advance'?!present||!canAdvance:
      action==='confirm'?!present||training.stage!=='AWAIT_COACH_CONFIRMATION':
      action==='set-stage'?!present||!active:
      !present||training.stage!=='RECORD_ATTEMPT'||!training.coachConfirmed;
  });
}

function render({status,target,mode,confidence}) {
  const names={paused:'PAUSED',searching:'SEARCHING',tracking:'TRACKING',aligned:'ALIGNED',target_lost:'TARGET LOST'};
  $('#status-pill').textContent=names[status]||status.toUpperCase();
  $('#target-readout').textContent=target?(mode==='ball'?'Ball':'Goal'):'None';
  $('#direction-readout').textContent=target?target.direction.toUpperCase():'—';
  $('#confidence-readout').textContent=target?`${Math.round(confidence*100)}%`:'—';
  $('#audio-readout').textContent=audio.muted?'Muted':audio.speechOnly?'Speech only':audio.context?.state==='running'?'On':'Off';
  const message={paused:'Assistance stopped.',searching:'Simulated target unavailable. No directional cue.',tracking:`Simulated ${mode} ${target?.direction}.`,aligned:`Simulated ${mode} centered in view. This does not confirm body alignment.`,target_lost:'Simulated target lost. Directional guidance stopped.'};
  $('#status-message').textContent=message[status];
  if (status!==lastAnnounced && (status==='target_lost'||status==='paused')) {
    if (status==='paused') audio.announce('Assistance stopped');
    lastAnnounced=status;
  }
}

document.querySelectorAll('.tab').forEach(button=>button.addEventListener('click',()=>{
  if (button.dataset.view!=='simulator' && simulator.active) simulator.stop();
  if (button.dataset.view!=='live' && live.running) live.stop('Assistance stopped after leaving the live view.');
  document.querySelectorAll('.tab').forEach(b=>{b.classList.toggle('active',b===button);b.removeAttribute('aria-current');});
  button.setAttribute('aria-current','page');
  document.body.classList.toggle('live-view',button.dataset.view==='live');
  document.querySelectorAll('.view').forEach(view=>view.classList.toggle('hidden',view.id!==button.dataset.view));
  if (button.dataset.view==='live') live.checkModel();
  if (button.dataset.view==='analytics') analytics.refresh();
}));

$('#analytics-refresh').addEventListener('click',()=>analytics.refresh());
$('#analytics-session-select').addEventListener('change',()=>analytics.render());

$('#live-start').addEventListener('click',()=>live.start());
$('#live-stop').addEventListener('click',()=>live.stop());
$('#live-quick-stop').addEventListener('click',()=>live.stop());
$('#live-restart').addEventListener('click',()=>{if(live.running)live.stop('Restarting camera…');live.start();});
$('#live-export-debug').addEventListener('click',()=>live.exportDiagnostics());
$('#live-mode').addEventListener('change',()=>{
  if(live.running)live.stop('Mode changed. Start assistance again.');
  live.checkModel();
});
$('#live-camera-facing').addEventListener('change',()=>{
  if(live.running){live.stop('Switching camera…');live.start();}
});
$('#coach-present').addEventListener('change',event=>{
  training.setCoachPresent(event.target.checked);
  if(!training.coachPresent){
    if(live.running)live.stop('Assistance stopped because coach supervision ended.');
    if(simulator.active)simulator.stop();
  }
  renderTraining();
});
document.querySelectorAll('[data-training-action]').forEach(button=>button.addEventListener('click',()=>{
  const action=button.dataset.trainingAction;
  try{
    if(action==='start')training.start();
    else if(action==='advance')training.advance();
    else if(action==='confirm')training.confirm();
    else if(action==='success'||action==='miss'){
      training.record(action);
      if(live.running)live.stop('Shot outcome recorded. Start assistance for the next attempt.');
    }
    else if(action==='set-stage')training.setStage($('#coach-stage-select').value);
    else if(action==='end'){
      training.end();
      if(live.running)live.stop('Supervised session ended.');
      if(simulator.active)simulator.stop();
    }
    renderTraining();
  }catch(error){renderTraining(error.message);}
}));

for (const [id,property,scale] of [['ball-x','ballX',100],['goal-x','goalX',100],['confidence','confidence',100]]) {
  $(`#${id}`).addEventListener('input',event=>{
    const value=Number(event.target.value); $(`#${id.replace('-x','')}-value`).textContent=`${value}%`;
    simulator.update({[property]:value/scale});
  });
}
$('#mode').addEventListener('change',event=>simulator.update({mode:event.target.value}));
$('#visible').addEventListener('change',event=>simulator.update({visible:event.target.checked}));
$('#tracking-loss').addEventListener('change',event=>simulator.update({loss:event.target.checked}));
$('#start-assistance').addEventListener('click',async()=>{
  try {await audio.start();simulator.start();audio.announce('Simulated assistance started');}
  catch {$('#status-message').textContent='Audio could not start. Check browser audio permissions.';}
});
$('#stop-assistance').addEventListener('click',()=>simulator.stop());
$('#start-audio').addEventListener('click',async()=>{
  try {await audio.start();$('#calibration-message').textContent='Audio ready on the selected output device.';}
  catch {$('#calibration-message').textContent='Audio could not start on this device.';}
});
for(const mode of ['ball','goal']){
  $(`#test-${mode}-sound`).addEventListener('click',async()=>{
    try{
      await audio.testCue(mode);
      $('#calibration-message').textContent=`Played the ${mode} sound on the selected audio output.`;
    }catch{$('#calibration-message').textContent=`Could not play the ${mode} sound. Check audio output.`;}
  });
}
$('#mute-audio').addEventListener('click',event=>{
  audio.muted=!audio.muted;event.target.textContent=audio.muted?'Unmute':'Mute';
  if(audio.muted && 'speechSynthesis' in window) window.speechSynthesis.cancel();
  if(simulator.active)simulator.tick();
});
$('#volume').addEventListener('input',event=>{audio.volume=Number(event.target.value)/100;$('#volume-value').textContent=`${event.target.value}%`;});
$('#interval').addEventListener('input',event=>{audio.setIntervalMs(Number(event.target.value));$('#interval-value').textContent=`${event.target.value} ms`;});
$('#speech-enabled').addEventListener('change',event=>audio.speechEnabled=event.target.checked);
$('#speech-only').addEventListener('change',event=>{audio.speechOnly=event.target.checked;if(simulator.active)simulator.tick();});
$('#debug-enabled').addEventListener('change',event=>{
  $('#live-debug').classList.toggle('hidden',!event.target.checked);
  if(event.target.checked)$('#live-debug-output').textContent=`${live.debugState}\n${live.debugLines.join('\n')}`.trim()||'Waiting for live frames.';
});
document.querySelectorAll('[data-test-pan]').forEach(button=>button.addEventListener('click',async()=>{
  try {const pan=Number(button.dataset.testPan);await audio.test(pan);$('#calibration-message').textContent=`Played ${pan<0?'left':pan>0?'right':'center'} test tone.`;}
  catch {$('#calibration-message').textContent='Audio test failed. Check output settings.';}
}));
document.addEventListener('visibilitychange',()=>{
  if(document.hidden){if(simulator.active)simulator.stop();if(live.running)live.stop('Paused because the browser became hidden.');}
});
window.addEventListener('pagehide',()=>{simulator.stop();live.stop();});
render({status:'paused',target:null,mode:'ball',confidence:.9});
renderTraining();
live.checkModel();
