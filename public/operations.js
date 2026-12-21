function exportReport(filename,rows){
 const csv=rows.map(row=>row.map(v=>'"'+String(v??'').replace(/^([\s]*[=+@-])/,"'$1").replaceAll('"','""')+'"').join(',')).join('\r\n')
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob(['\ufeff'+csv],{type:'text/csv;charset=utf-8'}))
 a.download=filename+'.csv'
 a.click()
 setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
const citiesFor=r=>r.trials.split(', ')
function rosterCities(list){
 return [...new Set([...Object.keys(c.trials),...list.flatMap(citiesFor)])]
}
function filterField(id,title,values){
 return '<label>'+esc(title)+'<select id="'+id+'"><option value="">All</option>'+select([...new Set(values)])+'</select></label>'
}
let selectedCity=''
function cityList(list){
 const totals=new Map(rosterCities(list).map(k=>[k,0]))
 for(const r of list)for(const k of citiesFor(r))totals.set(k,totals.get(k)+1)
 return [...totals].sort(([a,n],[b,m])=>m-n||a.localeCompare(b))
}
function cityPicker(list){
 const entries=cityList(list)
 if(!entries.some(([k])=>k===selectedCity))selectedCity=''
 const choices=[['',list.length],...entries]
 return '<div class="cityPicker"><label>Trial city<select id="filterCity">'+choices.map(([k,n])=>
  '<option value="'+esc(k)+'" '+(k===selectedCity?'selected':'')+'>'+esc(k||'All cities')+' ('+n+')</option>').join('')+
  '</select></label><div class="cityChips" role="group" aria-label="Registrations by trial city">'+
  choices.map(([k,n])=>'<button data-city="'+esc(k)+'" aria-pressed="'+(k===selectedCity)+'">'+esc(k||'All cities')+' <b>'+n+'</b></button>').join('')+'</div></div>'
}
function wireCityPicker(refresh){
 const chooser=$('#filterCity')
 function highlight(){
  selectedCity=chooser.value
  const strip=$('.cityChips')
  for(const btn of strip.children){
   const active=btn.dataset.city===selectedCity
   btn.setAttribute('aria-pressed',active)
   if(active)strip.scrollLeft=btn.offsetLeft-(strip.clientWidth-btn.offsetWidth)/2
  }
 }
 $('.cityChips').onclick=e=>{
  const btn=e.target.closest('button[data-city]')
  if(btn){chooser.value=btn.dataset.city;chooser.onchange()}
 }
 chooser.onchange=()=>{highlight();refresh()}
 highlight()
}
function commonFilters(list){
 const results=tab===15
 return '<div class="rosterFilters">'+cityPicker(list)+'<div class="extraFilters">'+
 filterField('filterRole','Playing role',list.map(r=>r.role))+
 filterField('filterAttendance','Attendance',['Present','Absent','Unmarked'])+
 filterField('filterSource','Registered by',['Website','Admin'])+
 '</div><details class="advanced"><summary>More filters & saved views</summary><div class="extraFilters">'+
 filterField('filterTrial','Trial status',statuses)+
 '<label>Payment option<select id="planFilter"><option value="">All</option><option value="full">Full payment</option><option value="partial">Partial payment</option><option value="legacy">Earlier registrations</option></select></label>'+
 filterField('filterGround','Ground fee',['Due','Paid','No charge','Cancelled','N/A'])+
 filterField('filterShirt','Free T-shirt',['Pending','Eligible','Collected','Cancelled','N/A'])+
 '<label>Registered from (IST)<input type="date" id="dateStart"></label><label>Registered through (IST)<input type="date" id="dateEnd"></label>'+
 (results?filterField('filterGrade','Grade',list.map(r=>r.trial_result?.grade).filter(Boolean).sort())+
 '<label>Payment<select id="resultPayment"><option value="">All</option>'+['Verified','Under review','Unpaid','Rejected'].map(k=>'<option value="'+k+'">'+paymentLabel(k)+'</option>').join('')+'</select></label>':'')+
 '</div><div class="presetBar"><select id="savedView" aria-label="Apply saved view"></select><button id="saveView">Save filters</button><button class="secondary" id="deleteView">Remove view</button></div>'+
 '<small>Views save dropdowns and dates on this browser. Search text stays private.</small></details><p class="filterNote" role="alert"></p></div>'
}
function registrationDay(r){
 // Database timestamps use UTC. Compare the local calendar day in India.
 const utc=Date.parse(r.created.slice(0,19).replace(' ','T')+'Z')
 return Number.isFinite(utc)?new Date(utc+19800000).toISOString().slice(0,10):''
}
function rosterPredicate(){
 const city=$('#filterCity').value,role=$('#filterRole').value,attendance=$('#filterAttendance').value
 const source=$('#filterSource').value,status=$('#filterTrial').value,grade=$('#filterGrade')?.value,payment=$('#resultPayment')?.value
 const start=$('#dateStart').value,end=$('#dateEnd').value
 const plan=$('#planFilter').value,ground=$('#filterGround').value,shirt=$('#filterShirt').value
 const invalid=start&&end&&start>end
 $('.filterNote').textContent=invalid?'The end date must be on or after the start date.':''
 const extra=[...work.querySelectorAll('.advanced .extraFilters :is(input,select)')].filter(el=>el.value).length
 $('.advanced summary').textContent='More filters & saved views'+(extra?' · '+extra+' active':'')
 return r=>{
  if(invalid||plan&&r.payment_plan!==plan||ground&&r.ground!==ground||shirt&&r.shirt!==shirt||role&&r.role!==role||source&&r.source!==source||status&&r.status!==status||grade&&r.trial_result?.grade!==grade||payment&&r.payment!==payment)return false
  if(start||end){
   const day=registrationDay(r)
   if(!day||start&&day<start||end&&day>end)return false
  }
  return citiesFor(r).some(k=>(!city||k===city)&&(!attendance||(r.attendance[k]||'Unmarked')===attendance))
 }
}
function wireFilters(refresh){
 const key='tcth.views.'+tab
 const controls=[...work.querySelectorAll('#filterCity,.extraFilters select,.extraFilters input,#filterPay,#resultFilter')]
 const picker=$('#savedView')
 let views=[]
 try{views=JSON.parse(localStorage.getItem(key)||'[]').filter(v=>typeof v?.name==='string'&&v.filters)}catch{}
 function drawViews(index=''){
  picker.innerHTML='<option value="">Saved views</option>'+views.map((v,i)=>'<option value="'+i+'">'+esc(v.name)+'</option>').join('')
  picker.value=String(index)
  $('#deleteView').disabled=picker.value===''
 }
 function persist(next,index){
  try{localStorage.setItem(key,JSON.stringify(next))}catch{return toast('Browser storage unavailable.')}
  views=next;drawViews(index)
 }
 function changed(){
  if(picker.value)drawViews()
  refresh()
 }
 wireCityPicker(changed)
 for(const el of controls){
  if(el.id==='filterCity')continue
  el.onchange=changed
 }
 $('#filter').oninput=refresh
 $('#clearFilters').onclick=()=>{
  for(const el of controls)el.value=el.tagName==='SELECT'?el.options[0].value:''
  $('#filter').value=''
  $('#filterCity').onchange()
 }
 $('#saveView').onclick=()=>{
  const name=prompt('Name this filter view')?.trim()
  if(!name)return
  if(name.length>50)return toast('Choose a name up to 50 characters.')
  const next=views.filter(v=>v.name!==name)
  if(next.length!==views.length&&!confirm('Replace the saved view “'+name+'”?'))return
  next.push({name,filters:Object.fromEntries(controls.map(el=>[el.id,el.value]))})
  persist(next,next.length-1)
 }
 $('#deleteView').onclick=()=>{
  if(picker.value&&confirm('Remove this saved view?'))persist(views.filter((v,i)=>i!==+picker.value))
 }
 picker.onchange=()=>{
  const index=picker.value
  if(!index){drawViews();return}
  const values=views[+index].filters
  const missing=controls.some(el=>el.tagName==='SELECT'&&![...el.options].some(o=>o.value===values[el.id]))
  if(missing){drawViews(index);return toast('A saved option is unavailable. Current filters kept.')}
  for(const el of controls)el.value=values[el.id]
  $('#filter').value=''
  $('#filterCity').onchange()
  drawViews(index)
 }
 drawViews()
 refresh()
}
function filterSnapshot(){
 const values=[...work.querySelectorAll('.extraFilters select,.extraFilters input,#dayCity,#dayStatus,#daySearch')].map(el=>[el.id,el.value])
 const expanded=$('.advanced')?.open
 const savedIndex=$('#savedView')?.value
 return ()=>{
  for(const [id,val] of values){
   const el=$('#'+id)
   if(el&&(el.tagName!=='SELECT'||[...el.options].some(o=>o.value===val)))el.value=val
  }
  if($('.advanced'))$('.advanced').open=expanded
  if(savedIndex&&$('#savedView')?.options[+savedIndex+1]){
   $('#savedView').value=savedIndex
   $('#deleteView').disabled=false
  }
  if($('#dayCity'))$('#dayCity').onchange()
 }
}
function attendanceReport(){
 const list=current()
 const cities=rosterCities(list)
 const initial=cities.find(city=>list.some(r=>citiesFor(r).includes(city)))||cities[0]
 const changes=new Map()
 const marks=['Present','Absent','Unmarked']
 work.innerHTML=`<section class="dayHead">
 <div class="sectionTitle"><h2>Trial day register</h2><button id="dayExport">Export CSV</button></div>
 <div class="cols"><label>Trial city<select id="dayCity">${select(cities,initial)}</select></label>
 <label>Attendance<select id="dayStatus">${select(['All players',...marks])}</select></label>
 <label>Search players<input type="search" placeholder="Name, ID, mobile or role" id="daySearch"></label></div>
 <div class="dayStats"></div><div class="dayProgress"><progress></progress><span></span></div></section>
 <section id="checkin">
 <div class="sectionTitle"><h2 id="dayTotal"></h2><div class="dayBulk"><select aria-label="Mark displayed players" id="dayBulk">${select(marks)}</select><button id="dayApply">Apply to shown</button></div></div>
 <div id="dayRows"></div>
 <div class="saveBar"><strong id="dayPending"></strong><button class="secondary" id="dayUndo">Discard</button><button id="daySave">Save attendance</button></div></section>`
 let city,roster,visible
 const state=r=>changes.get(r.id)||r.attendance[city]||'Unmarked'
 function draw(){
  const totals=marks.map(k=>roster.filter(r=>state(r)===k).length)
  const marked=roster.length-totals[2]
  $('.dayStats').innerHTML=['Registered',...marks].map((k,i)=>'<div><small>'+k+'</small><b>'+[roster.length,...totals][i]+'</b></div>').join('')
  $('.dayProgress progress').max=roster.length||1
  $('.dayProgress progress').value=marked
  $('.dayProgress span').textContent=marked+' of '+roster.length+' marked'
  const term=$('#daySearch').value.trim().toLowerCase()
  visible=roster.filter(r=>(!$('#dayStatus').selectedIndex||state(r)===$('#dayStatus').value)&&[r.player,r.name,r.phone,r.role].join(' ').toLowerCase().includes(term))
  $('#dayTotal').textContent=visible.length+' shown'
  $('#dayRows').innerHTML=visible.map((r,i)=>'<div class="dayRow"><div><b>'+esc(r.name)+'</b> '+badge(r.payment)+'<small>'+esc(r.player)+' · '+esc(r.role)+' · '+esc(r.phone)+'</small></div>'+
   '<div class="markButtons" data-index="'+i+'" role="group" aria-label="'+esc(r.name)+' attendance">'+marks.map(k=>'<button data-mark="'+k+'" aria-pressed="'+(state(r)===k)+'">'+k+'</button>').join('')+'</div></div>').join('')||'<p>No players match these filters.</p>'
  dirty=changes.size>0
  $('#checkin .saveBar').hidden=!dirty
  $('#dayPending').textContent=changes.size+' unsaved'
  $('#daySave').disabled=$('#dayUndo').disabled=!dirty
  $('#dayApply').disabled=$('#dayExport').disabled=!visible.length
 }
 function mark(r,value){
  if((r.attendance[city]||'Unmarked')===value)changes.delete(r.id)
  else changes.set(r.id,value)
 }
 $('#dayCity').onchange=()=>{
  if(changes.size&&!confirm('Discard unsaved attendance for '+city+'?')){$('#dayCity').value=city;return}
  changes.clear()
  city=$('#dayCity').value
  roster=list.filter(r=>citiesFor(r).includes(city))
  draw()
 }
 $('#daySearch').oninput=$('#dayStatus').onchange=draw
 $('#dayRows').onclick=e=>{
  const b=e.target.closest('[data-mark]')
  if(!b)return
  mark(visible[+b.parentElement.dataset.index],b.dataset.mark)
  draw()
 }
 $('#dayApply').onclick=()=>{
  const value=$('#dayBulk').value
  if(confirm('Mark '+visible.length+' displayed players as '+value+' in '+city+'? Review and save to apply.')){
   visible.forEach(r=>mark(r,value))
   draw()
  }
 }
 $('#dayUndo').onclick=()=>{changes.clear();draw()}
 $('#daySave').onclick=async()=>{
  const rows=roster.filter(r=>changes.has(r.id)).map(r=>({player:r.player,revision:r.revision,state:state(r)}))
  if(!rows.length)return
  if(rows.length>5000)return toast('Save up to 5,000 attendance changes at once.')
  const controls=work.querySelectorAll('button,input,select')
  controls.forEach(x=>x.disabled=true)
  try{
   await request('attendance',{city,rows})
   changes.clear();dirty=false
   if(tab===16)await load()
   toast('Attendance saved for '+city)
  }finally{if(controls[0].isConnected){controls.forEach(x=>x.disabled=false);draw()}}
 }
 $('#dayExport').onclick=()=>{
  if(changes.size)return toast('Save or discard changes before exporting.')
  exportReport('Attendance-'+city,[['Player ID','Name','Mobile','City','Role','Payment option','Online amount','Online status','Ground fee','Ground status','Free T-shirt','Attendance','Result','Score','Grade'],...visible.map(r=>[r.player,r.name,r.phone,city,r.role,r.payment_plan,r.online,paymentLabel(r.payment),r.ground_fee,r.ground,r.shirt,state(r),resultState(r),r.trial_result?.score,r.trial_result?.grade])])
 }
 $('#dayCity').onchange()
}
const resultState=r=>r.trial_result?(r.trial_result.published?'Published':'Draft'):'No result'
function resultsSummary(players,city){
 const present=players.filter(r=>citiesFor(r).some(k=>(!city||city===k)&&r.attendance[k]==='Present')).length
 const drafts=players.filter(r=>resultState(r)==='Draft').length
 const published=players.filter(r=>resultState(r)==='Published').length
 return '<div class="trialLinks"><button data-route="16">'+icon(16)+'<span>Attendance<small>'+present+' players checked in</small></span>→</button><button data-route="15">'+icon(15)+'<span>Result Maker<small>'+drafts+(drafts===1?' draft · ':' drafts · ')+published+' published</small></span>→</button></div>'
}
