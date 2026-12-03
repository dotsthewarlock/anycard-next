// No provider requests or clipboard reads. Exact destination, explicit invocation.
export const PROVIDER='https://www.anycard.ca/swap/loadcard';
export function fillManually(doc,loc,ask,notify){
  if(loc.origin!=='https://www.anycard.ca'||loc.pathname!=='/swap/loadcard'||loc.search||loc.hash){notify('Not the approved AnyCard load page. No action taken.');return false}
  const code=[...doc.querySelectorAll('input[placeholder*="Card Number"]')],pin=[...doc.querySelectorAll('input[placeholder*="Card PIN"]')];
  const usable=e=>e&&e.isConnected&&!e.disabled&&!e.readOnly&&['text','password','tel','number'].includes(e.type)&&e.getClientRects().length>0;
  if(code.length!==1||pin.length!==1||code[0]===pin[0]||!usable(code[0])||!usable(pin[0])){notify('Expected fields not uniquely available. Paste manually.');return false}
  const raw=ask('Paste one card code and PIN separated by whitespace. Review and submit manually.');
  if(raw===null)return false;
  const p=raw.trim().split(/\s+/);
  if(p.length!==2||!/^[A-Za-z0-9-]{1,128}$/.test(p[0])||!/^[A-Za-z0-9-]{1,64}$/.test(p[1])){notify('Invalid pair. No fields changed.');return false}
  if(!usable(code[0])||!usable(pin[0])){notify('Fields changed. Paste manually.');return false}
  code[0].value=p[0];pin[0].value=p[1];
  // Do not dispatch provider events or simulate Enter/click/submit.
  notify('Fields prepared. Review them and manually complete the provider form. If the page did not accept the values, paste manually.');
  return true;
}
export const bookmarklet='javascript:'+encodeURIComponent('('+fillManually.toString()+')(document,location,s=>window.prompt(s),s=>window.alert(s))');
