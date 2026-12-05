export const STAGES=Object.freeze([
  'IDLE','FIND_BALL','BALL_ALIGNED','FIND_GOAL','GOAL_ALIGNED',
  'AWAIT_COACH_CONFIRMATION','RECORD_ATTEMPT','RESET'
]);

export const STAGE_LABELS=Object.freeze({
  IDLE:'Idle',
  FIND_BALL:'Find ball',
  BALL_ALIGNED:'Ball image position reviewed',
  FIND_GOAL:'Find goal',
  GOAL_ALIGNED:'Goal image position reviewed',
  AWAIT_COACH_CONFIRMATION:'Await coach confirmation',
  RECORD_ATTEMPT:'Record shot outcome',
  RESET:'Reset for next attempt'
});

const NEXT=Object.freeze({
  FIND_BALL:'BALL_ALIGNED',BALL_ALIGNED:'FIND_GOAL',
  FIND_GOAL:'GOAL_ALIGNED',GOAL_ALIGNED:'AWAIT_COACH_CONFIRMATION',
  RESET:'FIND_BALL'
});

export class TrainingFlow {
  constructor(){this.stage='IDLE';this.coachPresent=false;this.coachConfirmed=false;this.attempts=[];}
  requireCoach(){
    if(!this.coachPresent)throw new Error('A coach or guide must be present and supervising.');
  }
  setCoachPresent(value){
    this.coachPresent=Boolean(value);
    if(!this.coachPresent)this.end();
  }
  start(){
    this.requireCoach();
    if(this.stage!=='IDLE')throw new Error('End the current session before starting another.');
    this.attempts=[];this.coachConfirmed=false;this.stage='FIND_BALL';
    return this.stage;
  }
  advance(){
    this.requireCoach();
    const next=NEXT[this.stage];
    if(!next)throw new Error('This stage needs a coach confirmation or a recorded outcome.');
    this.stage=next;
    return this.stage;
  }
  setStage(stage){
    this.requireCoach();
    if(this.stage==='IDLE')throw new Error('Start a supervised session first.');
    if(!STAGES.includes(stage)||stage==='IDLE')throw new Error('Choose an active training stage.');
    if(stage==='RECORD_ATTEMPT'&&!this.coachConfirmed){
      throw new Error('Coach confirmation is required before recording an attempt.');
    }
    if(stage!=='RECORD_ATTEMPT')this.coachConfirmed=false;
    this.stage=stage;
    return this.stage;
  }
  confirm(){
    this.requireCoach();
    if(this.stage!=='AWAIT_COACH_CONFIRMATION'){
      throw new Error('Move to Await coach confirmation before confirming readiness.');
    }
    this.coachConfirmed=true;this.stage='RECORD_ATTEMPT';
    return this.stage;
  }
  record(outcome){
    this.requireCoach();
    if(this.stage!=='RECORD_ATTEMPT'||!this.coachConfirmed){
      throw new Error('Coach confirmation is required before recording an attempt.');
    }
    if(!['success','miss'].includes(outcome))throw new Error('Choose success or miss.');
    this.attempts.push({outcome});
    this.coachConfirmed=false;this.stage='RESET';
    return this.attempts.length;
  }
  end(){this.stage='IDLE';this.coachConfirmed=false;}
  get summary(){
    return {attempts:this.attempts.length,
      successes:this.attempts.filter(item=>item.outcome==='success').length,
      misses:this.attempts.filter(item=>item.outcome==='miss').length};
  }
}
