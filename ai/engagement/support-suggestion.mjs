// Camera-independent learner support policy from T14.
/** @param {{mode?: string, request?: string, elapsedMs?: number, dismissed?: boolean}} [input] */
export function supportSuggestion({mode,request,elapsedMs=0,dismissed=false}={}){
  if(!["teaching","practice","general_learning","post_activity_review"].includes(mode)||dismissed)return null;
  if(request==="hint")return {kind:"hint",text:"ودّك نراجع الفكرة مع بعض؟"};
  if(request==="break"||(Number.isFinite(elapsedMs)&&elapsedMs>=600000))return {kind:"break",text:"ودّك ترتاح شوي أو نكمل؟"};
  return null;
}
