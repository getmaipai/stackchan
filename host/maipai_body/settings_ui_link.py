# ruff: noqa: E501
"""The settings page's encrypted-link card, added under the Security section's passcode card.

Shows the unit's own encrypted-link setting (on, off or not known), whether this connection is encrypted right now, and one
switch. The switch asks the unit first (self.link.set_encrypted) and the host policy follows (settings_page.py, ``_link_switch``).
Every word comes from ``T('ln.*')`` (``i18n_link.py``). The page never sees a key: the host answers with state only."""

JS_LINK = r"""
/* ---- security: the encrypted link (TLS with a pre-shared key; the page sees only state and the switch) ---- */
async function linkCard(id){
 const box=h('div',{class:'stack'});let v=null;
 const reload=async()=>{const r=await api(unitPath(id,'link'));v=r.ok?r.d:null;draw()};
 function draw(){
  if(!v){box.replaceChildren(h('p',{class:'hint'},T('ln.unknown')));return}
  const unit=({on:'ln.on',off:'ln.off'})[v.unit_encrypted]||'ln.unit_unknown';
  const now=!v.connected?T('ln.not_connected'):v.connected_encrypted?T('ln.state.encrypted'):T('ln.state.plain');
  const kids=[h('p',{class:'hint',role:'status'},T('ln.unit')+': '+T(unit)),h('p',{class:'hint',role:'status'},T('ln.state')+': '+now)];
  if(v.proof==='missing')kids.push(h('p',{class:'hint',role:'status'},T('ln.no_proof')));
  if(v.downgrade_line)kids.push(h('p',{class:'hint',role:'status'},v.downgrade_line));
  kids.push(toggle(T('ln.switch'),T('ln.switch_help'),v.unit_encrypted==='on',async on=>{const r=await api(unitPath(id,'link'),{encrypted:on});if(r.ok&&r.d.ok!==false){toast(r.d.message||S['settings.saved']);await reload();return true}toast((r.d&&r.d.error)||T('net_error'),'bad');return false}),
   h('p',{class:'hint'},T('ln.tailscale_note')));
  box.replaceChildren(...kids)}
 await reload();
 return card(T('ln.title'),T('ln.help'),box)}
{const prevSecurity=BUILDERS.security;BUILDERS.security=async(p,u)=>{await prevSecurity(p,u);p.append(h('div',{class:'stack'},await linkCard(u.device_id)))}}
"""
