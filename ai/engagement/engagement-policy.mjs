// T14 research-only reference; not wired into any learner route.
// Raw signals are never support or grading inputs.
export const FINAL_CONFIG = Object.freeze({"mouthThreshold":0.45,"eyeThreshold":0.65,"turnThreshold":0.22,"mouthMs":1400,"eyeMs":800,"turnMs":1600,"absenceMs":3000,"maxGapMs":450});
export class AdultMotionEngine {
  constructor(){this.reset()}
  reset(){this.since={};this.last=null}
  update(t,s={}){
    if(!Number.isFinite(t)||t<0){this.reset();return {mouth:false,eyes:false,turn:false,absent:false}}
    if(this.last!==null&&(t<this.last||t-this.last>FINAL_CONFIG.maxGapMs))this.since={};
    this.last=t;
    const visible=s.present===true,above=(k,v,absolute=false)=>Number.isFinite(s[k])&&(absolute?Math.abs(s[k]):s[k])>=v;
    const active={mouth:visible&&above("jaw",FINAL_CONFIG.mouthThreshold),eyes:visible&&above("eyeL",FINAL_CONFIG.eyeThreshold)&&above("eyeR",FINAL_CONFIG.eyeThreshold),turn:visible&&above("turn",FINAL_CONFIG.turnThreshold,true),absent:s.present===false};
    const duration={mouth:FINAL_CONFIG.mouthMs,eyes:FINAL_CONFIG.eyeMs,turn:FINAL_CONFIG.turnMs,absent:FINAL_CONFIG.absenceMs};
    const result={};
    for(const key of Object.keys(active)){
      if(!active[key])delete this.since[key];
      else if(this.since[key]===undefined)this.since[key]=t;
      result[key]=Boolean(active[key]&&t-this.since[key]>=duration[key]);
    }
    return result;
  }
}
export function supportSuggestion({mode,request,elapsedMs=0,dismissed=false}={}){
  if(!["teaching","practice","general_learning","post_activity_review"].includes(mode)||dismissed)return null;
  if(request==="hint")return {kind:"hint",text:"ودّك نراجع الفكرة مع بعض؟"};
  if(request==="break"||(Number.isFinite(elapsedMs)&&elapsedMs>=600000))return {kind:"break",text:"ودّك ترتاح شوي أو نكمل؟"};
  return null;
}
function stopTracks(stream){for(const track of stream?.getTracks?.()??[]){try{track.stop()}catch{}}}
export class AdultCameraSession {
  constructor(getUserMedia){this.getUserMedia=getUserMedia;this.authorized=false;this.foreground=true;this.epoch=0;this.pending=false;this.stream=null}
  setAdultResearchConsent(authorized){this.authorized=authorized===true;if(!this.authorized)this.disable()}
  setForeground(foreground){this.foreground=foreground===true;if(!this.foreground)this.disable()}
  disable(){this.epoch++;this.pending=false;const stream=this.stream;this.stream=null;stopTracks(stream)}
  async enable(){
    if(!this.authorized||!this.foreground||this.pending||this.stream||typeof this.getUserMedia!=="function")return false;
    const token=++this.epoch;this.pending=true;let stream;
    try{
      stream=await this.getUserMedia({video:true,audio:false});
      if(token!==this.epoch||!this.authorized||!this.foreground){stopTracks(stream);return false}
      const video=stream?.getVideoTracks?.()??[];
      if(video.length!==1||video[0].readyState!=="live"||(stream.getAudioTracks?.()??[]).length){stopTracks(stream);return false}
      this.stream=stream;
      video[0].addEventListener("ended",()=>{if(this.stream===stream)this.disable()},{once:true});
      return true;
    }catch{if(this.stream===stream)this.stream=null;stopTracks(stream);return false}
    finally{if(token===this.epoch)this.pending=false}
  }
}
