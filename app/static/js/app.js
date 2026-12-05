import {AudioEngine} from './audio.js';
import {Simulator} from './simulator.js';
import {LiveAssistant} from './live.js';

const $=selector=>document.querySelector(selector);
const audio=new AudioEngine();
const simulator=new Simulator(audio,render);
const live=new LiveAssistant(audio);
let lastAnnounced='';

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
  document.querySelectorAll('.view').forEach(view=>view.classList.toggle('hidden',view.id!==button.dataset.view));
  if (button.dataset.view==='live') live.checkModel();
}));

$('#live-start').addEventListener('click',()=>live.start());
$('#live-stop').addEventListener('click',()=>live.stop());
$('#live-mode').addEventListener('change',()=>{
  if(live.running)live.stop('Mode changed. Start assistance again.');
  live.checkModel();
});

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
  if(event.target.checked)$('#live-debug-output').textContent=live.debugLines.join('\n')||'Waiting for live frames.';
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
live.checkModel();
