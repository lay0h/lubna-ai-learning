import { FINAL_CONFIG, AdultMotionEngine, supportSuggestion, AdultCameraSession } from "./engagement-policy.mjs";
function runChecks(){
  const assert=(value,label)=>{if(!value)throw Error(label);checks.push(label)};
  const checks=[];
  const base={present:true,jaw:.1,eyeL:.1,eyeR:.1,turn:0};
  const sequence=(s,end)=>{const e=new AdultMotionEngine();let out;for(let t=0;t<=end;t+=100)out=e.update(t,s);return out};
  assert(sequence({...base,jaw:.45},1400).mouth,"mouth exact threshold");
  assert(!sequence({...base,jaw:.45},1300).mouth,"short mouth");
  assert(sequence({...base,eyeL:.65,eyeR:.65},800).eyes,"bilateral closure");
  assert(!sequence({...base,eyeL:.9},1000).eyes,"unilateral closure");
  assert(sequence({...base,turn:-.22},1600).turn,"final turn duration");
  assert(!sequence({...base,turn:.22},1500).turn,"short turn");
  assert(sequence({present:false},3000).absent,"explicit absence");
  assert(!Object.values(sequence({present:null},4000)).some(Boolean),"unknown is not absence");
  assert(!sequence({...base,jaw:NaN},2000).mouth,"nonfinite feature");
  let e=new AdultMotionEngine();e.update(0,{...base,jaw:.8});assert(!e.update(2000,{...base,jaw:.8}).mouth,"frame gap resets");
  e=new AdultMotionEngine();e.update(100,{...base,jaw:.8});assert(!e.update(0,{...base,jaw:.8}).mouth,"reversed timestamp resets");
  e=new AdultMotionEngine();e.update(0,{...base,jaw:.8});e.update(100,base);assert(!e.update(200,{...base,jaw:.8}).mouth,"interruption resets");
  assert(supportSuggestion({mode:"practice",request:"hint"})?.kind==="hint","requested hint");
  assert(supportSuggestion({mode:"teaching",elapsedMs:600000})?.kind==="break","timer break");
  assert(supportSuggestion({mode:"independent_assessment",request:"hint"})===null,"assessment suppression");
  assert(supportSuggestion({mode:"active_investigation",elapsedMs:600000})===null,"investigation suppression");
  assert(supportSuggestion({mode:"practice",elapsedMs:600000,dismissed:true})===null,"dismissal");
  assert(JSON.stringify(supportSuggestion({mode:"practice",request:"break",cameraOn:true}))===JSON.stringify(supportSuggestion({mode:"practice",request:"break",cameraOn:false})),"camera-off parity");
  return checks;
}
async function runCameraChecks(){
  const checks=[],assert=(v,l)=>{if(!v)throw Error(l);checks.push(l)};
  function fakeStream(){let stopped=0,ended;const track={readyState:"live",stop(){stopped++},addEventListener(name,cb){if(name==="ended")ended=cb}};return {getTracks:()=>[track],getVideoTracks:()=>[track],getAudioTracks:()=>[],stopped:()=>stopped,end:()=>ended?.()}}
  let calls=0,s=fakeStream(),c=new AdultCameraSession(async opts=>{calls++;if(opts.audio!==false)throw Error("audio");return s});
  assert(!await c.enable()&&calls===0,"default off");
  c.setAdultResearchConsent(true);assert(await c.enable()&&calls===1,"explicit start after consent");
  c.setAdultResearchConsent(false);assert(c.stream===null&&s.stopped()===1,"revocation stops stream");
  s=fakeStream();c.setAdultResearchConsent(true);assert(await c.enable(),"new explicit opt-in");s.end();assert(c.stream===null&&s.stopped()===1,"track ended stops session");
  s=fakeStream();assert(await c.enable(),"explicit re-enable");c.setForeground(false);assert(c.stream===null&&s.stopped()===1,"background stops capture");
  assert(!await c.enable(),"background cannot start");
  let resolve;const delayed=new Promise(r=>{resolve=r});s=fakeStream();c=new AdultCameraSession(()=>delayed);c.setAdultResearchConsent(true);const pending=c.enable();c.setAdultResearchConsent(false);resolve(s);assert(!await pending&&s.stopped()===1&&c.stream===null,"late grant after revoke stops tracks");
  c=new AdultCameraSession(async()=>{throw Error("denied")});c.setAdultResearchConsent(true);assert(!await c.enable()&&c.stream===null&&!c.pending,"denied permission");
  return checks;
}
const checks=[...runChecks(),...await runCameraChecks()]; console.log(`PASS: ${checks.length} synthetic T14 checks`);
