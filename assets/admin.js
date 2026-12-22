const gatewayName={youpi:'YouPI-PG',direct:'Direct UPI',phonepe:'PhonePe PG',bank:'Bank transfer'}
const $=s=>document.querySelector(s),work=$('#work'),login=$('#login'),panel=$('#panel')
const esc=x=>String(x??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const names=['Overview','Registrations','Payments','UPI settings','Role fees','Trial cities','Page editor','Images','Archive','Activity log','Password','Homepage','Custom pages','Site settings','FAQs','Result Maker','Attendance']
const paths=[
 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
 'M14 21v-2a5 5 0 00-5-5H7a5 5 0 00-5 5v2M12 7a4 4 0 11-8 0 4 4 0 018 0M16 4a4 4 0 010 7M17 14q5 1 5 7',
 'M2 5h20v14H2zM2 10h20M6 15h3',
 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h3v3h4v4M14 21v-1M21 14h-1',
 'M5 4h14M5 9h14M6 4h3a5 5 0 010 10H6l8 7',
 'M20 10q0 5-8 12-8-7-8-12a8 8 0 1116 0M15 10a3 3 0 11-6 0 3 3 0 016 0',
 'M3 16L17 2l5 5L8 21H3zM14 5l5 5M13 21h9',
 'M3 3h18v18H3zM3 17l5-5 4 4 4-6 5 7M8 7h1',
 'M2 3h20v5H2zM4 8v13h16V8M10 12h4',
 'M3 11a9 9 0 119 10 9 9 0 01-8-5M3 5v6h6M12 7v5l4 2',
 'M5 10h14v11H5zM8 10V7a4 4 0 018 0v3M12 14v3',
 'M2 11L12 2l10 9M5 9v12h14V9M10 21v-7h4v7',
 'M8 3h13v14H8zM3 8v13h13',
 'M4 6h5m4 0h7M4 17h10m4 0h2M9 3v6h4V3zM14 14v6h4v-6z',
 'M21 11a9 9 0 11-18 0 9 9 0 0118 0M9 8q0-3 3-3a3 3 0 010 6v2M12 16v.5',
 'M5 3h14v18H5zM8 8h8M8 12h3m-3 4 2 2 6-6',
 'M8 5H4v16h16V5h-4M8 3h8v4H8zM8 13l3 3 5-5'
]
const icon=i=>'<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="'+paths[i]+'"/></svg>'
let dashboardRequest=0
const linkedTab=()=>({'#registrations':1,'#settings':13,'#upi':3,'#payments':2})[location.hash]??0
window.addEventListener('hashchange',()=>{if(data)navigate(linkedTab())})
let data,c,tab=linkedTab(),page='/',timer,dirty=false,busy=false
const updates='BroadcastChannel' in window?new BroadcastChannel('tcth-live'):null
const refreshLogo=()=>document.querySelectorAll('.brand img,.accessLogo').forEach(i=>i.src='/logo.svg?v='+c.version)
function toggleMenu(open){
 panel.classList.toggle('expanded',open)
 $('#adminMenu').setAttribute('aria-expanded',open)
 $('#adminMenu').textContent=open?'× Close':'☰ Menu'
}
$('#adminMenu').onclick=()=>toggleMenu(!panel.classList.contains('expanded'))
$('#showPass').onclick=()=>{
 const box=$('#login input[name=password]')
 box.type=box.type==='password'?'text':'password'
 $('#showPass').textContent=box.type==='password'?'Show':'Hide'
}
work.addEventListener('input',e=>{if(tab!==16&&!e.target.closest('.rosterFilters,.cityPicker')&&!['filter','filterPay','find','pageSelect','resultFilter'].includes(e.target.id))dirty=true})
function toast(text){
 const t=$('[role=status]')
 t.hidden=false;t.textContent=text
 clearTimeout(timer);timer=setTimeout(()=>t.hidden=true,4000)
}
$('#record').addEventListener('close',()=>{if(!$('#record').open)$('#record').replaceChildren()})
function signout(){
 ++dashboardRequest
 busy=false
 $('#record').close();$('#record').replaceChildren();panel.hidden=true;login.hidden=false;work.replaceChildren();data=c=null
 $('#login form').reset()
 $('#login input[name=password]').type='password'
 $('#showPass').textContent='Show'
 toggleMenu(false);dirty=false;tab=0;selectedCity=''
}
function connectionIssue(message=''){
 $('#loginIssue').hidden=!message
 $('#connectionMessage').textContent=message
 $('#login button[type=submit]').disabled=!!message
}
$('#retryConnection').onclick=async e=>{
 const retry=e.currentTarget
 retry.disabled=true
 try{await load()}finally{retry.disabled=false}
}
async function request(path,body){
 const payload=body?JSON.stringify(body):null
 if(payload&&new Blob([payload]).size>4400000)throw Error('Upload too large. Save fewer images or rows at a time.')
 const res=await fetch('/api/'+path,body?{method:'POST',headers:{'Content-Type':'application/json'},body:payload}:{})
 if(res.status===413)throw Error('Request too large. Save fewer images or rows at a time.')
 const result=await res.json().catch(()=>{throw Error('Unexpected server response. Please retry.')})
 if(path==='dashboard'||path==='login'){
  if(res.status===503&&!data)connectionIssue(result.error)
  else if(res.ok||res.status===401)connectionIssue()
 }
 if(!res.ok){
  if(res.status===401&&path!=='login')signout()
  throw Object.assign(Error(result.error),{status:res.status})
 }
 if(body)updates?.postMessage('update')
 return result
}
window.addEventListener('unhandledrejection',e=>{toast(e.reason.message);e.preventDefault()})
async function load(quiet=false){
 if(busy&&quiet===true)return
 const ticket=++dashboardRequest
 busy=true
 let result
 try{result=await request('dashboard')}catch(e){
  if(!data&&e.status!==401){signout();connectionIssue(e.message)}
  else if(e.status!==401)toast(e.message)
  return
 }finally{if(ticket===dashboardRequest)busy=false}
 // Discard a delayed response after logout or a newer dashboard refresh.
 if(ticket!==dashboardRequest)return
 if(quiet===true&&(dirty||$('#record').open||!data))return
 const logoChanged=c&&c.version!==result.config.version
 const saved=$('#filter')&&[1,2,8].includes(tab)?[$('#filter').value,$('#filterPay').value,$('.scroll').scrollLeft,document.activeElement===$('#filter'),$('#filter').selectionStart]:null
 const restoreFilters=filterSnapshot()
 const resultSearch=tab===15&&$('#resultFilter')?[$('#filter').value,$('#resultFilter').value]:null
 data=result;c=data.config;dirty=false
 if(logoChanged)refreshLogo()
 login.hidden=true;panel.hidden=false
 render()
 restoreFilters()
 if(resultSearch&&$('#resultFilter')){$('#filter').value=resultSearch[0];$('#resultFilter').value=resultSearch[1];$('#filter').oninput()}
 if(saved&&$('#filter')){
  $('#filter').value=saved[0];$('#filterPay').value=saved[1];$('#filter').oninput();$('.scroll').scrollLeft=saved[2];if(saved[3]){$('#filter').focus({preventScroll:true});$('#filter').setSelectionRange(saved[4],saved[4])}
 }
}
async function sync(){
 if(!data||document.hidden||busy)return
 const sync=$('#sync')
 try{
 const ticket=dashboardRequest
 const info=await request('revision')
 if(!data||ticket!==dashboardRequest||busy)return
 if(info.rev!==data.rev||info.version!==c.version){
 if(dirty||$('#record').open||work.contains(document.activeElement)&&!document.activeElement.closest('.rosterFilters,.cityPicker')&&document.activeElement.matches('input:not(#filter),select:not(#filterPay),textarea')){
 sync.className='wait';sync.textContent='Updates waiting';return
 }
 if(info.version!==c.version||[0,1,2,8,9,15,16].includes(tab))await load(true)
 else {const result=await request('dashboard');if(data&&ticket===dashboardRequest&&result.rev>=data.rev&&result.config.version===c.version){data.players=result.players;data.events=result.events;data.rev=result.rev}}
 }
 sync.className='';sync.textContent='Live'
 }catch{sync.className='off';sync.textContent='Offline'}
}
setInterval(sync,3000)
document.addEventListener('visibilitychange',sync)
if(updates)updates.onmessage=sync
$('#login form').onsubmit=async e=>{
 e.preventDefault()
 const btn=e.target.querySelector('button[type=submit]')
 btn.disabled=true
 try{
 await request('login',Object.fromEntries(new FormData(e.target)))
 e.target.reset();tab=linkedTab();await load()
 }catch(error){
  if(error.status!==503)toast(error.message)
 }finally{btn.disabled=!$('#loginIssue').hidden}
}
$('#logout').onclick=async()=>{await request('logout',{});signout()}
const groups=[['Operations',[0,1,2,16,15,5]],['Website',[11,6,12,7,14,13]],['Settings',[4,3,8,9,10]]]
$('nav').innerHTML=groups.map(([label,items])=>'<div class="group">'+label+'</div>'+items.map(i=>'<button data-tab="'+i+'">'+icon(i)+names[i]+'</button>').join('')).join('')
function navigate(i){
 if(dirty&&!confirm('Discard unsaved changes?'))return
 dirty=false;toggleMenu(false);tab=i;render();window.scrollTo(0,0);sync()
}
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>navigate(+b.dataset.tab))
function render(){
 $('header h1').textContent=names[tab]
 work.dataset.tab=tab
 document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('active',tab===+b.dataset.tab))
 ;[overview,players,players,gateway,fees,trials,pages,images,players,historyLog,password,slides,customPages,siteInfo,questions,resultMaker,attendanceReport][tab]()
}
async function save(changes){
 const body={version:c.version,...changes}
 await request('config',body)
 await load();toast('Saved to website')
}
const input=(key,label,value='',type='text',extra='')=>'<label>'+esc(label)+'<input name="'+esc(key)+'" type="'+type+'" value="'+esc(value)+'" '+extra+'></label>'
const currency=n=>'₹'+Number(n).toLocaleString('en-IN')
const statuses=['New','Contacted','Confirmed','Shortlisted','Cancelled']
const select=(values,v)=>values.map(k=>'<option '+(v===k?'selected':'')+'>'+esc(k)+'</option>').join('')
const paymentLabel=v=>v==='Verified'?'Approved':v==='Rejected'?'Declined':v
const badge=v=>'<span class="badge '+(v==='Verified'?'green':v==='Rejected'?'red':'')+'">'+esc(paymentLabel(v))+'</span>'
const current=()=>data.players.filter(p=>!p.archived)
function overview(){
 const all=current()
 work.innerHTML='<section class="overviewChooser">'+cityPicker(all)+'</section><div id="overviewBody"></div>'
 function draw(){
  const active=selectedCity?all.filter(r=>citiesFor(r).includes(selectedCity)):all
  const paid=active.filter(r=>r.payment==='Verified')
  const counts=cityList(all).map(([city,n])=>{
   const rows=all.filter(r=>citiesFor(r).includes(city))
   return [city,n,rows.filter(r=>r.payment==='Verified').length,rows.filter(r=>r.attendance[city]==='Present').length,rows.filter(r=>resultState(r)==='Published').length]
  })
  const totals=[[active.length,'Registrations',1,1],[active.filter(r=>r.payment==='Under review').length,'To verify',2,2],[paid.length,'Approved',2,5],[currency(paid.reduce((a,r)=>a+r.received,0)),'Collected',2,4]]
  const actions=[['Unpaid',active.filter(r=>r.payment==='Unpaid').length,1,'Unpaid'],['Declined',active.filter(r=>r.payment==='Rejected').length,1,'Rejected'],['Draft results',active.filter(r=>resultState(r)==='Draft').length,15,'Draft'],['No result',active.filter(r=>!r.trial_result).length,15,'No result']]
  $('#overviewBody').innerHTML='<div class="stats">'+totals.map(([v,label,i,symbol],idx)=>'<button class="stat" data-route="'+i+'" data-index="'+idx+'"><span>'+icon(symbol)+label+'</span><b>'+v+'</b></button>').join('')+'</div>'+
   resultsSummary(active,selectedCity)+
   '<div class="taskLinks">'+actions.map(([label,n,route,filter])=>'<button data-route="'+route+'" data-scope="'+filter+'"><span>'+label+'</span><b>'+n+'</b>›</button>').join('')+'</div>'+
   '<section class="cityReport"><div class="sectionTitle"><h2>City comparison</h2><button id="cityCSV">Export all cities ↓</button></div>'+
   '<div class="cityColumns"><span>Trial city</span><span>Registrations</span><span>Approved</span><span>Present</span><span>Published</span><span>Open list</span></div>'+
   '<div class="cityRows">'+counts.map(([city,n,paid,present,published])=>
    '<div class="cityLine '+(selectedCity===city?'chosen':'')+'"><div class="bar"><b>'+esc(city)+'</b><progress value="'+n+'" max="'+(counts[0][1]||1)+'"></progress></div>'+
    [n,paid,present,published].map((value,i)=>'<span><small>'+['Registrations','Approved','Present','Published'][i]+'</small>'+value+'</span>').join('')+
    '<div class="cityActions"><button data-open-city="'+esc(city)+'" data-route="1">Registrations</button><button data-open-city="'+esc(city)+'" data-route="15">Results</button></div></div>').join('')+'</div>'+
   '<small>Each selected city counts a player once. All cities counts each registration once.</small></section>'+
   '<div class="overviewGrid"><section class="latest"><div class="sectionTitle"><h2>Recent registrations</h2><button data-route="1">View all →</button></div>'+
   (active.slice(0,6).map(r=>'<button class="playerRow" data-id="'+r.id+'"><span class="initial">'+esc(r.name.slice(0,1).toUpperCase())+'</span><span><b>'+esc(r.name)+'</b><small>'+esc(r.role)+' · '+esc(r.trials)+'</small></span>'+badge(r.payment)+'</button>').join('')||'<p>No registrations for this selection.</p>')+
   '</section><section><div class="sectionTitle"><h2>Recent activity · All cities</h2><button data-route="9">Activity log →</button></div>'+historyRows(data.events.slice(0,5))+'</section></div>'
  $('#cityCSV').onclick=()=>exportReport('City-comparison',[['Trial city','Registrations','Approved payments','Present','Published results'],...counts])
  work.querySelectorAll('[data-route]').forEach(b=>b.onclick=()=>{
   const {route,index,scope,openCity}=b.dataset
   if(openCity)selectedCity=openCity
   navigate(+route)
   if(+index>=1){$('#filterPay').value=+index===1?'Under review':'Verified';$('#filterPay').onchange()}
   if(scope){
    const el=+route===15?$('#resultFilter'):$('#filterPay')
    el.value=scope;el.onchange()
   }
   if(+route===16&&selectedCity){$('#dayCity').value=selectedCity;$('#dayCity').onchange()}
  })
  work.querySelectorAll('[data-id]').forEach(b=>b.onclick=()=>record(active.find(r=>r.id===+b.dataset.id)))
 }
 wireCityPicker(draw)
 draw()
}
function players(){
 const rows=data.players.filter(r=>r.archived===(tab===8))
 const cols=['player','source','name','phone','email','state','trials','role','payment_plan','fee','ground_fee','token_fee','online','total','received','ground','ground_paid_at','ground_method','ground_ref','shirt','shirt_at','payment','provider','payment_id','payment_method','receipt','payee','utr','verified','status','created']
 work.innerHTML='<section><div class="toolbar">'+(tab===1?'<button id="manualAdd">+ Add player</button>':tab===2?'<a href="/gateway/admin/" class="btn">Payment ledger</a>':'')+'<button id="refresh">Refresh</button><button class="secondary" id="export">Export CSV</button></div><div class="cols"><input id="filter" placeholder="Search ID, UTR, name, phone, city…" aria-label="Search players"><select aria-label="Payment filter" id="filterPay">'+select(['All payments','Under review','Unpaid','Verified','Rejected'],tab===2&&rows.some(r=>r.payment==='Under review'&&(!selectedCity||citiesFor(r).includes(selectedCity)))?'Under review':'All payments')+'</select></div>'+commonFilters(rows)+'<div class="sectionTitle filterSummary"><p id="total"></p><button id="clearFilters">Reset filters</button></div><div class="scroll"></div></section>'
 if($('#manualAdd'))$('#manualAdd').onclick=addPlayer
 const filtered=()=>{
  const matches=rosterPredicate(),pay=$('#filterPay'),term=$('#filter').value.toLowerCase().trim()
  return rows.filter(r=>matches(r)&&(!pay.selectedIndex||r.payment===pay.value)&&(!term||Object.values(r).join(' ').toLowerCase().includes(term)))
 }
 function table(){
 let list=filtered()
 $('#total').textContent=(selectedCity||'All cities')+' · '+list.length+(list.length===1?' registration · ':' registrations · ')+currency(list.filter(r=>r.payment==='Verified').reduce((sum,r)=>sum+r.received,0))+' collected'
 const area=$('.scroll')
 if(tab===2&&$('#filterPay').value==='Under review')return paymentCards(list)
 const pending=tab===2?list.filter(r=>r.payment==='Under review'):[]
 if(pending.length){
  paymentCards(pending)
  list=list.filter(r=>r.payment!=='Under review')
  if(!list.length)return
 }else area.replaceChildren()
 const tableHTML='<table><thead><tr><th>Player</th><th>Online status</th><th>Fees</th><th>Manage</th><th>Free T-shirt</th><th>Trial cities</th><th>Role</th><th>Mobile</th><th>Status</th><th>Reference</th><th>Submitted (UTC)</th>'+([1,8].includes(tab)?'<th>Delete</th>':'')+'</tr></thead><tbody>'+list.map(r=>'<tr><td><b>'+esc(r.name)+'</b><br><small>'+r.player+' · '+esc(r.source)+'</small></td><td>'+badge(r.payment)+'</td><td>'+amountSummary(r)+'</td><td><button data-id="'+r.id+'">'+(r.payment==='Under review'?'Review payment':r.archived?'Details':'Edit')+'</button></td>'+[r.shirt,r.trials,r.role,r.phone,r.status,r.utr||r.receipt||'—',r.created.slice(0,16)].map(v=>'<td>'+esc(v)+'</td>').join('')+([1,8].includes(tab)?'<td><button class="danger deleteRow" data-delete="'+r.id+'" aria-label="Delete '+esc(r.player)+'">Delete</button></td>':'')+'</tr>').join('')+'</tbody></table>'+(!list.length?'<p>No matching applications.</p>':'')
 area.insertAdjacentHTML('beforeend',tableHTML)
 work.querySelectorAll('tbody [data-id]').forEach((b,i)=>{
  b.setAttribute('aria-label',b.textContent+' · '+list[i].player)
  b.closest('tr').onclick=e=>e.target.closest('[data-delete]')?deleteRegistration(list[i]):record(list[i])
 })
 }
 for(const opt of $('#filterPay').options){opt.value=opt.text;opt.text=paymentLabel(opt.value)}
 wireFilters(table)
 $('#refresh').onclick=load
 $('#export').onclick=()=>exportReport('registrations-'+(selectedCity||'all'),[cols,...filtered().map(r=>cols.map(k=>r[k]))])
}
function playerFields(r={}){
 const roles=[...new Set([r.role,...Object.keys(c.fees)].filter(Boolean))]
 const locked=r.token_fee?!!r.ground_paid_at:['Verified','Under review'].includes(r.payment)
 const states=r.state&&!data.states.includes(r.state)?[r.state,...data.states]:data.states
 return '<div class="cols">'+input('name','Full name',r.name,'text','required minlength="2" maxlength="80"')+
 input('phone','Mobile number',r.phone,'tel','required pattern="[6-9][0-9]{9}" maxlength="10"')+
 input('email','Email (optional)',r.email,'email','maxlength="160"')+
 '<label>State<select name="state" required><option value="">Select state</option>'+select(states,r.state)+'</select></label></div>'+
 '<label>Playing role<select name="role">'+roles.map(k=>'<option value="'+esc(k)+'">'+esc(k)+' · '+currency(locked||k===r.role?r.fee:c.fees[k])+'</option>').join('')+'</select></label>'+
 (r.id?'<p class="feeHint">'+(locked?'Changing the role keeps the recorded fee.':'Changing the role applies the fee shown above.')+'</p>':'')+
 chooseTrials(r.trials?.split(', ')) 
}
function methodFields(r={}){
 const method=r.payment_method||(r.utr?'UPI':'')
 return '<div class="methodFields"><label>Payment method<select name="method">'+select(['Cash','UPI','Bank transfer','Card','Other'],method)+'</select></label>'+
 '<label><span class="refLabel"></span><input name="reference" value="'+esc(r.utr||r.receipt)+'"></label></div>'
}
function setupMethod(f,show){
 const {method,reference}=f.elements
 const refs={[method.value]:reference.value}
 let previous=method.value
 function refresh(){
  const visible=show(),upi=method.value==='UPI'
  f.querySelector('.methodFields').hidden=!visible
  method.disabled=reference.disabled=!visible
  f.querySelector('.refLabel').textContent=upi?'UPI reference (12 digits)':'Receipt or reference (optional)'
  reference.inputMode=upi?'numeric':'text'
  reference.required=upi
  reference.pattern=upi?'[0-9]{12}':'.*'
  reference.maxLength=upi?12:80
 }
 method.onchange=()=>{
  refs[previous]=reference.value
  previous=method.value
  reference.value=refs[previous]||''
  refresh()
 }
 refresh()
 return refresh
}
function amountSummary(r){
 if(!r.token_fee)return (r.payment_plan==='full'?'Full · ':'')+currency(r.fee)
 return 'Token '+currency(r.token_fee)+'<br><small>Ground '+currency(r.fee)+' · '+esc(r.ground)+'</small>'
}
function groundEditor(r){
 if(r.payment_plan==='legacy')return ''
 const summary='<div class="paymentInfo">'+(r.token_fee?'Token '+currency(r.token_fee)+' · Ground '+currency(r.fee)+' · Total ':'Full payment · ')+currency(r.total)+'<br>Received '+currency(r.received)+' · Free T-shirt '+esc(r.shirt)+'</div>'
 if(r.archived||r.payment!=='Verified')return summary
 return summary+'<form id="groundForm"><h3>At the ground</h3>'+
 '<label '+(r.token_fee?'':'hidden')+'><input type="checkbox" name="paid" '+(r.ground_paid_at?'checked':'')+(r.token_fee&&r.fee?'':' disabled')+'>Ground fee received · '+currency(r.fee)+'</label>'+
 methodFields({payment_method:r.ground_method,receipt:r.ground_ref})+
 '<label><input type="checkbox" name="issued" '+(r.shirt_at?'checked':'')+'>Free T-shirt collected</label>'+
 '<button>Save ground details</button></form>'
}
function bindGround(r,change){
 const f=$('#groundForm')
 if(!f)return
 const {paid,issued,method,reference}=f.elements
 const refresh=setupMethod(f,()=>paid.checked)
 paid.onchange=refresh
 if($('#manualPayment')){
 f.oninput=()=>{$('#manualPayment button').disabled=true}
 $('#manualPayment').oninput=()=>{f.querySelector('button').disabled=true}
 }
 f.onsubmit=e=>{
  e.preventDefault()
  if(!confirm('Update '+r.name+'? Ground fee '+(!r.token_fee?'not required':paid.checked?currency(r.fee)+' received':'not collected')+' · T-shirt '+(issued.checked?'collected':'not collected')))return
  change('ground',{paid:paid.checked,issued:issued.checked,method:method.value,reference:reference.value})
 }
}
function proofLink(r){
 return r.has_proof&&r.payment_id?'<a class="proofLink" target="_blank" rel="noopener" href="/api/payment-proof/'+encodeURIComponent(r.payment_id)+'">View payment screenshot ↗</a>':''
}
function paymentEditor(r){
 const ref=r.utr||r.receipt
 const info=groundEditor(r)+proofLink(r)+(r.token_fee?'<h3>Registration token · '+currency(r.token_fee)+'</h3>':'')+((ref||r.verified||r.payment_method)?'<div class="paymentInfo">'+
 (ref?'<strong>'+esc(r.payment_method==='Bank transfer'?'Bank reference':r.utr?'UPI reference':r.payment_method+' receipt')+' · '+esc(ref)+'</strong>':'')+
 (r.payment_id?'<div class="orderId">'+gatewayName[r.provider]+' · '+esc(r.payment_id)+'</div>':'')+
 (r.payee?'<div>Receiving account · '+esc(r.payee)+'</div>':'')+
 (r.verified?'<div>Approved '+esc(new Date(r.verified.replace(' ','T')+'Z').toLocaleString('en-IN',{timeZone:'Asia/Kolkata'}))+' IST</div>':'')+'</div>':'')
 if(r.payment_method==='PhonePe')return info+'<p>Automatically verified by PhonePe. This receipt is read-only.</p>'
 if(r.archived)return info
 if(r.payment==='Under review')return info+decisions(r)
 return info+'<form id="manualPayment"><div class="cols"><label>Payment status<select name="payment">'+
 ['Unpaid','Verified','Rejected'].map(k=>'<option value="'+k+'" '+(r.payment===k?'selected':'')+'>'+paymentLabel(k)+'</option>').join('')+
 '</select></label>'+input('fee',r.token_fee?'Ground fee (₹)':'Fee (₹)',r.fee,'number','min="0" max="999999" required '+(r.ground_paid_at?'readonly':''))+'</div>'+methodFields(r)+
 '<p>Approve after verifying '+currency(r.online)+'. Receipt details stay private to admins.</p><button>Save payment</button></form>'
}
function deleteRegistration(r){
 const dlg=$('#record')
 dlg.innerHTML='<button class="close">Cancel</button><h2>Delete registration?</h2>'+
  '<div class="recordSummary"><b>'+esc(r.name)+'</b> · '+esc(r.player)+'<br>'+esc(r.role)+' · '+esc(r.trials)+'<br>'+badge(r.payment)+' '+currency(r.received)+' received</div>'+
  '<p>This permanently removes the player profile, trial results, attendance and receipt access. Payment records and the activity log are retained. This cannot be undone.</p>'+
  (r.payment==='Under review'?'<p class="red">This payment is still under review. Check the bank reference before deleting.</p>':'')+
  '<form id="purge">'+input('password','Confirm admin password','','password','required autocomplete="current-password"')+
  '<p id="recordError" role="alert"></p><button type="submit">Delete permanently</button></form>'
 dlg.querySelector('.close').onclick=()=>dlg.close()
 const f=$('#purge')
 f.onsubmit=async e=>{
  e.preventDefault()
  const button=f.querySelector('button')
  button.disabled=true
  try{
   await request('delete',{id:r.id,revision:r.revision,player:r.player,password:f.elements.password.value})
   dlg.close()
   await load()
   toast('Deleted '+r.player)
  }catch(err){if(f.isConnected){f.reset();f.querySelector('#recordError').textContent=err.message}else toast(err.message)}
  finally{button.disabled=false}
 }
 if(!dlg.open)dlg.showModal()
 dlg.scrollTop=0
}
function record(r){
 const dlg=$('#record'),review=r.payment==='Under review',id=r.id
 dlg.innerHTML='<button class="close">Close</button><small>'+esc(r.player)+' · '+esc(r.source)+'</small><h2>'+esc(r.name)+'</h2>'+
 '<div class="recordSummary">'+badge(r.payment)+'<strong>'+amountSummary(r)+'</strong><span>'+esc(r.role)+' · '+esc(r.trials)+'</span></div>'
 if(r.archived){
  dlg.insertAdjacentHTML('beforeend','<p>'+esc([r.phone,r.email,r.state].filter(Boolean).join(' · '))+'</p>'+paymentEditor(r))
 }else{
  const editable=statuses.filter(k=>r.payment==='Verified'||!['Confirmed','Shortlisted'].includes(k))
  dlg.insertAdjacentHTML('beforeend','<div class="recordTabs"><button data-panel="edit">Player details</button><button data-panel="paymentPanel">Payment</button></div>'+
   '<form id="edit">'+playerFields(r)+'<label>Trial status<select name="status" '+(review?'disabled':'')+'>'+select(editable,r.status)+'</select></label>'+
   '<div class="editActions"><button type="submit">Submit</button></div></form><div id="paymentPanel">'+paymentEditor(r)+'</div>')
  let modified=false
  function activate(panel){
   dlg.querySelectorAll('[data-panel]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.panel===panel))
   $('#edit').hidden=panel!=='edit'
   $('#paymentPanel').hidden=panel!=='paymentPanel'
  }
  activate(review||tab===2?'paymentPanel':'edit')
  dlg.querySelectorAll('[data-panel]').forEach(b=>b.onclick=()=>{
   if(b.getAttribute('aria-pressed')==='true')return
   if(modified){showError('Save your changes or close the record before switching.');return}
   $('#recordError').textContent=''
   activate(b.dataset.panel)
  })
  $('#edit').oninput=$('#paymentPanel').oninput=()=>{modified=true}
  $('#edit').onsubmit=e=>{
   e.preventDefault()
   const fd=new FormData(e.target),obj=Object.fromEntries(fd)
   if(!fd.getAll('trial').length)return showError('Choose a trial city.')
   change('edit',{...obj,fee:c.fees[obj.role],trials:fd.getAll('trial')})
  }
  if(review){
   dlg.querySelectorAll('[data-decision]').forEach(btn=>btn.onclick=()=>change('verify',{decision:btn.dataset.decision,utr:r.utr}))
  }else{
   bindGround(r,change)
   const f=$('#manualPayment')
   if(f){
   const refresh=setupMethod(f,()=>f.elements.payment.value==='Verified'&&(r.token_fee||+f.elements.fee.value>0))
   f.elements.payment.onchange=f.elements.fee.oninput=refresh
   f.onsubmit=e=>{
    e.preventDefault()
    const obj=Object.fromEntries(new FormData(f))
    if(!r.token_fee&&!+obj.fee&&obj.payment!=='Verified')return showError('Select Approved for a free registration.')
    if(!confirm('Save '+paymentLabel(obj.payment)+' for '+r.name+' ('+currency(r.token_fee||obj.fee)+')? This updates the player’s status.'))return
    change('manual-payment',{...obj,fee:+obj.fee})
   }}
  }
 }
 if(!review){
 dlg.insertAdjacentHTML('beforeend','<button id="archive" class="secondary">'+(r.archived?'Restore player':'Move to archive')+'</button>')
 $('#archive').onclick=()=>{if(confirm(r.archived?'Restore profile access?':'Remove this player from active records and block profile access?'))change('archive',{archive:!r.archived})}
 }
 if([1,8].includes(tab)){
  const actions=r.archived?dlg:dlg.querySelector('.editActions')
  actions.insertAdjacentHTML('beforeend','<button type="button" id="deleteRegistration" class="deleteRow">Delete</button>')
  $('#deleteRegistration').onclick=()=>deleteRegistration(r)
 }
 dlg.insertAdjacentHTML('beforeend','<p id="recordError" role="alert"></p>')
 dlg.querySelector('.close').onclick=()=>dlg.close()
 dlg.showModal()
 dlg.scrollTop=0
 async function change(endpoint,body){
 const buttons=dlg.querySelectorAll('button')
 buttons.forEach(b=>b.disabled=true)
 try{await request(endpoint,{id,revision:r.revision,...body});dlg.close();await load();toast('Record updated')}
 catch(err){showError(err.message)}
 finally{buttons.forEach(b=>b.disabled=false)}
 }
}
const fileInput='<input type="file" accept="image/png,image/jpeg,image/webp">'
function fileData(file){
 if(file.size>2500000)throw Error('Choose an image under 2.5 MB.')
 return new Promise((resolve,reject)=>{
 const reader=new FileReader()
 reader.onerror=()=>reject(Error('Could not open image.'))
 reader.onload=()=>resolve(reader.result)
 reader.readAsDataURL(file)
 })
}
function accountCard(account={},active=false){
 const item=document.createElement('section')
 item.className='account'
 item.innerHTML='<div class="sectionTitle"><label><input type="radio" name="active" required '+(active?'checked':'')+'> Use for checkout</label><button type="button" class="secondary remove">Remove</button></div><div class="cols">'+input('vendor','Vendor / business',account.vendor,'text','required maxlength="70"')+input('name','Payee display name',account.name,'text','required maxlength="80"')+input('upi','UPI ID',account.upi,'text','required maxlength="140"')+'</div><div class="qrEditor"><img alt="Uploaded payment QR" '+(account.qr?'src="/'+esc(account.qr)+'"':'hidden')+'><div><label>Upload or replace QR code'+fileInput+'</label><button type="button" class="secondary clearQr">Use automatic QR</button><p></p></div></div>'
 const image=item.querySelector('img'),file=item.querySelector('[type=file]'),clear=item.querySelector('.clearQr')
 item.savedQR=account.qr||''
 function describe(){
 clear.hidden=image.hidden
 item.querySelector('p').textContent=image.hidden?'Automatic QR for the selected amount.':'Saved account QR. Checkout generates an amount-specific QR for this UPI ID.'
 }
 describe()
 file.onchange=()=>{
 if(!file.files.length)return
 image.src=URL.createObjectURL(file.files[0]);image.hidden=false;describe()
 }
 clear.onclick=()=>{file.value='';image.hidden=true;image.removeAttribute('src');item.savedQR='';dirty=true;describe()}
 item.querySelector('.remove').onclick=()=>{
 if(document.querySelectorAll('.account').length<2)return toast('Keep one account. You can pause checkout below.')
 if(!confirm('Remove this account when settings are saved?'))return
 item.remove();dirty=true
 if(!$('.account input:checked'))$('.account input[type=radio]').checked=true
 }
 $('#accounts').append(item)
 return item
}
function gateway(){
 work.innerHTML='<form id="bank"><div class="sectionTitle"><h2>Receiving accounts</h2><button type="button" id="addVendor">+ Add vendor / UPI</button></div><p>Use a separate row for each UPI ID, including additional IDs for the same vendor. Only the selected account is shown to players. A saved QR must match the account ID. Each checkout generates its own QR with the selected amount.</p><div id="accounts"></div><label><input name="enabled" type="checkbox" '+(c.merchant.enabled?'checked':'')+'> Accept UPI payments through the selected gateway</label>'+input('password','Confirm admin password','','password','required autocomplete="current-password"')+'<button type="submit">Save payment settings</button></form>'
 const current=c.provider||'direct'
 const pp=data.phonepe
 if(current==='phonepe'){
  $('#bank [name=enabled]').closest('label').hidden=true
  $('#bank h2').textContent='Saved UPI accounts'
  $('#bank p').textContent='These accounts are for Direct UPI and YouPI-PG only. Manage your PhonePe settlement bank account in PhonePe Business.'
 }
 const vendor=(id,name,description)=>{
  const active=current===id&&c.merchant.enabled
  return '<div class="vendorLine"><div><strong>'+name+'</strong><span class="'+(active?'on':'')+'">'+(active?'Enabled':'Disabled')+'</span><p>'+description+'</p></div><button name="provider" '+(id==='phonepe'&&!pp.ready&&!active?'disabled':'')+' value="'+id+'" class="'+(active?'secondary':'')+'">'+(active?'Disable':'Enable')+'</button></div>'
 }
 work.insertAdjacentHTML('afterbegin','<form id="gateSwitch" class="gatewayVendor"><div class="sectionTitle"><h2>Payment gateways</h2><a href="/gateway/admin/">Gateway admin ↗</a></div>'+
  '<p>'+(c.merchant.enabled?'Live checkout · <b>'+gatewayName[current]+'</b>'+(current==='phonepe'?' · Merchant '+esc(pp.merchant):' · '+esc(c.merchant.upi)):'Online payments paused')+'</p>'+
  vendor('phonepe','PhonePe PG',!pp.ready?'Setup required · Add production credentials below.':current==='phonepe'&&c.merchant.enabled&&!data.connected?'Connection changed. Disable and reconnect.':'Hosted checkout · Automatic status checks for UPI and supported bank payments.')+
  vendor('youpi','YouPI-PG','UPI QR with payment ID · Verify the bank credit manually.')+
  vendor('direct','Direct UPI','Original UPI checkout · Verify the bank credit manually.')+
  '<p>Enabling a gateway switches new orders to it. In-progress PhonePe orders stay linked to PhonePe.</p>'+
  input('password','Admin password to change gateway','','password','required autocomplete="current-password"')+
  '<div class="vendorLinks"><a href="/gateway/admin/">Review live payments →</a></div></form>'+
  '<details class="phonepeSetup" '+(!pp.ready?'open':'')+'><summary>PhonePe PG · '+(!pp.production?'Production only':!pp.ready?'Setup required':data.connected?'Credentials checked':'Ready to connect')+'</summary>'+
  '<p>Use the live PhonePe Business dashboard. Only orders created through PhonePe PG can be verified automatically. Set up the settlement bank account with PhonePe.</p>'+
  (pp.missing.length?'<p>Missing Vercel Production variables</p><code>'+pp.missing.map(esc).join('<br>')+'</code>':'')+
  '<p>In Developer Settings create a SHA webhook for <b>checkout.order.completed</b> and <b>checkout.order.failed</b>.</p><code>'+esc(pp.webhook)+'</code>'+
  '<p>Match the webhook username and password in Vercel. Set the numeric client version, redeploy and enable PhonePe PG here. Keep credentials private.</p></details>')
 $('#gateSwitch').onsubmit=async e=>{
  e.preventDefault()
  const button=e.submitter
  if(!button||button.disabled)return
  const provider=button.value, enabled=!(current===provider&&c.merchant.enabled)
  if(!confirm(enabled?'Enable '+gatewayName[provider]+' for new payments? This replaces the current checkout.':'Pause new online payments? Existing payments stay available for review.'))return
  const buttons=e.target.querySelectorAll('button:enabled')
  buttons.forEach(b=>b.disabled=true)
  try{
   await request('provider',{provider,enabled,password:e.target.elements.password.value,version:c.version})
   await load();toast(enabled?'Gateway enabled':'Online payments paused')
  }finally{buttons.forEach(b=>b.disabled=false)}
 }
 const bank=c.bank||{}
 $('#gateSwitch').insertAdjacentHTML('afterend','<form id="transfers"><div class="sectionTitle"><h2>Bank transfer · IMPS / NEFT</h2></div>'+
  '<p>Show your receiving account to players alongside YouPI or Direct UPI. Check each credit against the bank statement. PhonePe PG uses its own checkout.</p>'+
  '<div class="cols">'+input('name','Account holder',bank.name,'text','required maxlength="80"')+input('bank','Bank name',bank.bank,'text','required maxlength="80"')+
  input('number','Receiving account number',bank.number,'text','required inputmode="numeric" pattern="[0-9]{6,20}" autocomplete="off"')+
  input('confirm','Confirm account number',bank.number,'text','required inputmode="numeric" pattern="[0-9]{6,20}" autocomplete="off"')+
  input('ifsc','IFSC',bank.ifsc,'text','required maxlength="11"')+'</div>'+
  '<label><input type="checkbox" name="enabled" '+(bank.enabled?'checked':'')+'> Offer bank transfers with UPI</label>'+
  input('password','Confirm admin password','','password','required autocomplete="current-password"')+
  '<button type="submit">Save bank settings</button> '+(c.bank?'<button type="button" class="secondary" id="removeBank">Remove account</button>':'')+'</form>')
 const transfer=$('#transfers')
 const saveTransfer=async remove=>{
  const obj=Object.fromEntries(new FormData(transfer))
  if(!obj.password)return toast('Enter your admin password.')
  if(!confirm(remove?'Remove this bank account from checkout?':'Confirm the account number and IFSC with your bank before saving. Save transfer settings?'))return
  const buttons=transfer.querySelectorAll('button')
  buttons.forEach(b=>b.disabled=true)
  try{
   await request('bank',{...obj,enabled:transfer.elements.enabled.checked,version:c.version,remove})
   await load();toast('Bank transfer settings updated')
  }finally{buttons.forEach(b=>b.disabled=false)}
 }
 transfer.onsubmit=e=>{e.preventDefault();saveTransfer(false)}
 transfer.elements.number.oninput=()=>transfer.elements.confirm.value=''
 if($('#removeBank'))$('#removeBank').onclick=()=>saveTransfer(true)
 c.accounts.forEach(a=>accountCard(a,a.upi===c.merchant.upi))
 $('#addVendor').onclick=()=>{dirty=true;accountCard().querySelector('[name=vendor]').focus()}
 $('#bank').onsubmit=async e=>{
 e.preventDefault()
 const f=e.target,btn=f.querySelector('[type=submit]'),items=[...f.querySelectorAll('.account')]
 btn.disabled=true
 try{
 const accounts=await Promise.all(items.map(async item=>{
 const val=k=>item.querySelector('[name='+k+']').value.trim()
 const file=item.querySelector('[type=file]').files[0]
 return {name:val('name'),vendor:val('vendor'),upi:val('upi'),qr:file?await fileData(file):item.savedQR}
 }))
 await request('merchant',{version:c.version,accounts,active:items.findIndex(el=>el.querySelector('[type=radio]').checked),enabled:f.elements.enabled.checked,password:f.elements.password.value})
 await load();toast('Checkout updated')
 }finally{btn.disabled=false}
 }
}
function paymentCards(list){
 const area=$('.scroll')
 area.innerHTML='<div class="paymentQueue">'+list.map(r=>'<article class="paymentItem"><div class="sectionTitle"><h2>'+esc(r.name)+'</h2>'+badge(r.payment)+'</div><small>'+r.player+' · '+esc(r.phone)+'</small><p>'+esc(r.role)+' · '+esc(r.trials)+'</p><div class="receipt"><span>'+(r.token_fee?'Partial · token':'Full payment')+'<b>'+currency(r.online)+'</b></span><span>Payment reference<b>'+esc(r.utr)+'</b></span></div><p>Receiving account<br><b>'+esc(r.payee)+'</b></p>'+(r.payment_id?'<p class="orderId">'+gatewayName[r.provider]+' · '+esc(r.payment_id)+'</p>':'')+proofLink(r)+decisions(r)+'</article>').join('')+'</div>'+(!list.length?'<p>No references awaiting review.</p>':'')
 area.querySelectorAll('[data-decision]').forEach(button=>button.onclick=async()=>{
 const item=list.find(r=>r.id===Number(button.dataset.id))
 const buttons=button.parentElement.querySelectorAll('button')
 buttons.forEach(b=>b.disabled=true)
 try{
 await request('verify',{id:item.id,revision:item.revision,decision:button.dataset.decision,utr:item.utr})
 await load();toast('Payment '+paymentLabel(button.dataset.decision).toLowerCase())
 }finally{buttons.forEach(b=>b.disabled=false)}
 })
}
function decisions(r){
 return '<p>Check the receiving bank statement before approval.</p><div class="decisions"><button data-id="'+r.id+'" data-decision="Verified">Approve</button><button data-id="'+r.id+'" data-decision="Rejected">Decline</button></div>'
}
function historyRows(items){
 return '<div class="scroll"><table><tr><th>Time (UTC)</th><th>Activity</th><th>Player ID</th><th>Details</th></tr>'+items.map(r=>'<tr>'+[r.created.slice(0,19),paymentLabel(r.action),r.player,r.details].map(x=>'<td>'+esc(x)+'</td>').join('')+'</tr>').join('')+'</table></div>'
}
function historyLog(){work.innerHTML='<section><p>Latest 250 events · PostgreSQL</p>'+historyRows(data.events)+'</section>'}
function fees(){
 work.innerHTML='<form><p>Set the full fee for each role. Partial payment adds a ₹199 token to this fee, collected separately online. Both options include a free T-shirt. Earlier registrations retain their recorded fees.</p><div class="cols">'+Object.entries(c.fees).map(([r,v])=>input(r,r+' (₹)',v,'number','min="0" max="999999" required')).join('')+'</div><button>Save fees</button></form>'
 work.insertAdjacentHTML('beforeend','<section><h2>Add playing role</h2><form id="newRole">'+input('role','Role name','','text','required maxlength="36"')+input('amount','Role fee (₹)','','number','min="0" max="999999" required')+'<button>Add role</button></form><h3>Remove a role</h3><select id="deleteRole">'+select(Object.keys(c.fees))+'</select><button id="dropRole" class="secondary">Remove role</button></section>')
 $('#newRole').onsubmit=e=>{e.preventDefault();const {role,amount}=Object.fromEntries(new FormData(e.target));if(Object.keys(c.fees).some(k=>k.toLowerCase()===role.trim().toLowerCase()))return toast('This role already exists.');save({fees:{...c.fees,[role.trim()]:+amount}})}
 $('#dropRole').onclick=()=>{const fees={...c.fees},role=$('#deleteRole').value;if(Object.keys(fees).length<2)return toast('Keep at least one role.');if(confirm('Remove '+role+' for new applications?')){delete fees[role];save({fees})}}
 $('#work form').onsubmit=e=>{e.preventDefault();save({fees:Object.fromEntries([...new FormData(e.target)].map(([k,v])=>[k,Number(v)]))})}
}
function trials(){
 work.innerHTML='<p>Edit a city to update its landing page. Adding a city creates its page and a registration option.</p>'+[...Object.keys(c.trials),''].map(k=>{
 const t=c.trials[k]||{}
 return '<details><summary>'+esc(k||'+ Add trial city')+'</summary><div><form>'+(!k?input('name','City name (English)','','text','required pattern="[a-zA-Z ]+"'):'')+'<div class="cols">'+input('state','State',t.state,'text','required')+input('near','Nearby towns',t.near,'text','required')+input('date','Trial date',t.date,'date')+input('venue','Venue & reporting time',t.venue)+input('tip','Travel advice',t.tip,'text','required')+'</div><button>Save city</button>'+(k?'<button type="button" class="secondary">Remove city</button>':'')+'</form></div></details>'
 }).join('')
 document.querySelectorAll('#work form').forEach((f,i)=>{
 const key=Object.keys(c.trials)[i]
 f.onsubmit=e=>{
 e.preventDefault()
 const entry=Object.fromEntries(new FormData(f)),name=key||entry.name.trim()
 if(!key&&Object.keys(c.trials).some(k=>k.toLowerCase()===name.toLowerCase()))return toast('City already exists')
 delete entry.name
 save({trials:{...c.trials,[name]:entry}})
 }
 if(key)f.querySelector('.secondary').onclick=()=>{
 if(confirm('Remove '+key+' and its landing page? Saved registrations will remain.')){
 const trials={...c.trials};delete trials[key];save({trials})
 }
 }
 })
}
const read=(el,key)=>el.querySelector('[name="'+key+'"]').value.trim()
const field=(key,label,value='',max=160)=>input(key,label,value,'text','maxlength="'+max+'"')
const big=(key,label,value='',max=6000)=>'<label>'+esc(label)+'<textarea name="'+key+'" maxlength="'+max+'">'+esc(value)+'</textarea></label>'
function reorder(container){
 container.querySelectorAll(':scope > .reorder').forEach((el,i,rows)=>{
 el.querySelector('.up').disabled=i===0
 el.querySelector('.down').disabled=i===rows.length-1
 })
}
function orderButtons(el,allowEmpty){
 const box=document.createElement('div')
 box.className='order'
 box.innerHTML='<button type="button" class="secondary up">↑ Move up</button><button type="button" class="secondary down">↓ Move down</button><button type="button" class="danger">Delete</button>'
 el.append(box)
 for(const btn of box.querySelectorAll('button'))btn.onclick=()=>{
 const parent=el.parentElement
 if(btn.classList.contains('up'))parent.insertBefore(el,el.previousElementSibling)
 else if(btn.classList.contains('down'))parent.insertBefore(el.nextElementSibling,el)
 else{
 if(!allowEmpty&&parent.children.length===1)return toast('Keep at least one slide.')
 if(!confirm('Delete this item when you publish?'))return
 el.remove()
 }
 dirty=true;reorder(parent)
 }
}
function photoControl(box,current,defaultPic,removable=true){
 let selected=current||''
 box.classList.add('photoControl')
 box.innerHTML='<img alt="Photo preview"><label>Upload photo'+fileInput+'</label><div>'+(removable?'<button class="danger" type="button">Remove image</button>':'')+(defaultPic?'<button type="button" class="secondary reset">Use original</button>':'')+'</div>'
 const file=box.querySelector('input'),img=box.querySelector('img')
 function preview(url){
 img.hidden=!url
 if(url)img.src=url;else img.removeAttribute('src')
 if(removable)box.querySelector('.danger').hidden=!url
 }
 preview(selected?'/'+selected:'')
 file.onchange=()=>{if(file.files.length)preview(URL.createObjectURL(file.files[0]))}
 if(removable)box.querySelector('.danger').onclick=()=>{dirty=true;file.value='';selected='';preview('')}
 if(defaultPic)box.querySelector('.reset').onclick=()=>{dirty=true;file.value='';selected=defaultPic;preview('/'+selected)}
 box.valueForSave=async()=>file.files.length?fileData(file.files[0]):selected
}
function layoutEditor(container,key){
 const existing=c.layouts[key]||{sections:[],overrides:{}}
 const originals=data.pageImages[key]||[]
 container.innerHTML='<h2>Page images & sections</h2><p>Replace or hide photos on this page. Add new sections with text, a photo, or both. Shared logos are managed in Images.</p><div class="cols originals"></div><div class="sections"></div><button class="addBlock" type="button">+ Add text or image</button>'
 const list=container.querySelector('.sections')
 for(const name of originals){
 const slot=document.createElement('div')
 slot.dataset.name=name
 container.querySelector('.originals').append(slot)
 photoControl(slot,existing.overrides[name]??name,name)
 }
 function add(item={}){
 const el=document.createElement('div')
 el.className='reorder'
 el.innerHTML='<div class="cols"><div class="media"></div><div>'+field('heading','Heading',item.title)+big('copy','Paragraphs',item.body)+field('alt','Image description',item.alt,200)+'<label>Position<select name="position"><option value="after">Below page content</option><option value="before">Above page content</option></select></label></div></div>'
 el.querySelector('select').value=item.position||'after'
 photoControl(el.querySelector('.media'),item.image)
 orderButtons(el,true)
 list.append(el);reorder(list)
 return el
 }
 existing.sections.forEach(add)
 container.querySelector('.addBlock').onclick=()=>{dirty=true;add().querySelector('[name=heading]').focus()}
 return async path=>{
 const overrides={},sections=[]
 for(const slot of container.querySelectorAll('.originals .photoControl')){
 const photo=await slot.valueForSave()
 if(photo!==slot.dataset.name)overrides[slot.dataset.name]=photo
 }
 for(const el of list.children){
 sections.push({title:read(el,'heading'),body:read(el,'copy'),alt:read(el,'alt'),position:read(el,'position'),image:await el.querySelector('.media').valueForSave()})
 }
 return {...c.layouts,[path]:{sections,overrides}}
 }
}
function pages(){
 if(!data.pages[page])page='/'
 const texts=data.pages[page],changes=c.edits[page]||{}
 work.innerHTML='<section><div class="cols"><label>Page<select id="pageSelect">'+Object.keys(data.pages).map(k=>'<option value="'+esc(k)+'" '+(k===page?'selected':'')+'>'+esc(k==='/'?'Homepage':k)+'</option>').join('')+'</select></label><a target="_blank" href="'+esc(page)+'">View page →</a></div></section><form id="editor"><div id="layout"></div><details id="pageCopy"><summary>Page text</summary><input id="find" placeholder="Find text on this page">'+texts.map((t,i)=>'<label>'+esc(t.slice(0,54))+'<textarea maxlength="3000" name="'+i+'">'+esc(changes[t]??t)+'</textarea></label>').join('')+'</details><div class="saveBar"><button type="submit">Publish changes</button><button type="button" class="secondary" id="restore">Restore page</button></div></form>'
 const collect=layoutEditor($('#layout'),page)
 $('#pageSelect').onchange=e=>{if(dirty&&!confirm('Discard unsaved changes?')){e.target.value=page;return}dirty=false;page=e.target.value;pages()}
 $('#find').oninput=e=>document.querySelectorAll('#pageCopy label').forEach(l=>l.hidden=!l.textContent.toLowerCase().includes(e.target.value.toLowerCase()))
 $('#editor').onsubmit=async e=>{
 e.preventDefault()
 const entries=[...$('#pageCopy').querySelectorAll('textarea')].map((t,i)=>[texts[i],t.value]).filter(([t,v])=>t!==v)
 await save({layouts:await collect(page),edits:{...c.edits,[page]:Object.fromEntries(entries)}})
 }
 $('#restore').onclick=()=>{
 if(!confirm('Reset local text edits, photo overrides and added sections for this page?'))return
 const layouts={...c.layouts};delete layouts[page]
 save({layouts,edits:{...c.edits,[page]:{}}})
 }
}
function questions(){
 work.innerHTML='<div class="sectionTitle"><p>Shared across the homepage, FAQs and privacy pages. The first three also appear on trial pages.</p><button id="addFAQ">+ Add FAQ</button></div><div id="items"></div>'
 function item(i,q='',a=''){
 const el=document.createElement('details')
 el.innerHTML='<summary>'+esc(q||'New FAQ')+'</summary><form>'+input('question','Question',q,'text','required maxlength="200"')+big('answer','Answer',a,2000)+'<button>'+(q?'Update FAQ':'Save FAQ')+'</button>'+(q?'<button type="button" class="secondary">Delete FAQ</button>':'')+'</form>'
 el.querySelector('textarea').required=true
 el.querySelector('form').onsubmit=e=>{
 e.preventDefault()
 const questions=c.questions.slice()
 questions[i]=[read(el,'question'),read(el,'answer')]
 save({questions})
 }
 if(q)el.querySelector('.secondary').onclick=()=>{
 if(c.questions.length===1)return toast('Keep at least one FAQ.')
 if(confirm('Delete this question everywhere?'))save({questions:c.questions.filter((_,idx)=>idx!==i)})
 }
 return el
 }
 c.questions.forEach(([q,a],i)=>$('#items').append(item(i,q,a)))
 $('#addFAQ').onclick=()=>{
 if(!$('#newFAQ')){const el=item(c.questions.length);el.id='newFAQ';$('#items').prepend(el)}
 $('#newFAQ').open=true;$('#newFAQ input').focus()
 }
}
function siteInfo(){
 const s=c.info
 work.innerHTML='<form id="settings"><div class="whatsappSetting"><h2>WhatsApp support</h2>'+input('whatsapp','WhatsApp chat number',s.whatsapp,'tel','maxlength="24" placeholder="+91 …"')+'<small>Use 10 digits for India or include the country code. Clear to hide WhatsApp. The AI assistant stays available.</small><output id="waPreview"></output><button type="submit">Save settings</button></div><h2>Site identity</h2><p>Browser titles, search descriptions and footer content.</p><div class="cols">'+input('title','Website name',s.title,'text','required maxlength="80"')+field('tagline','Footer tagline',s.tagline,120)+'</div>'+big('description','Search description',s.description,300)+field('notice','Announcement above navigation (optional)',s.notice,240)+'<h2>Player support</h2><div class="cols">'+input('phone','Contact number',s.phone,'tel','maxlength="20"')+input('email','Support email',s.email,'email','maxlength="160"')+input('instagram','Instagram URL',s.instagram,'url','placeholder="https://"')+input('youtube','YouTube URL',s.youtube,'url','placeholder="https://"')+'</div>'+field('address','Address',s.address,200)+'<h2>Registration & carousel</h2><label><input type="checkbox" name="registration" '+(s.registration?'checked':'')+'> Accept public registrations</label><label><input type="checkbox" name="autoplay" '+(s.autoplay?'checked':'')+'> Automatically play homepage slides</label>'+input('delay','Seconds between slides',s.delay,'number','min="3" max="30" step="0.5" required')+'<button>Save site settings</button></form>'
 const number=$('#settings [name=whatsapp]')
 number.oninput=()=>{
  const raw=number.value.replace(/[\s()-]/g,'')
  const digits=/^[6-9]\d{9}$/.test(raw)?'91'+raw:raw.replace(/^\+/,'')
  const valid=/^[1-9]\d{7,14}$/.test(digits)&&(!digits.startsWith('91')||/^91[6-9]\d{9}$/.test(digits))
  number.setCustomValidity(raw&&!valid?'Check the WhatsApp number.':'')
  $('#waPreview').textContent=!raw?'WhatsApp hidden':valid?'Chat destination   +'+digits:'Enter a valid number'
 }
 number.oninput()
 $('#settings').onsubmit=e=>{
 e.preventDefault()
 const f=e.target
 save({info:{...Object.fromEntries(new FormData(f)),registration:f.elements.registration.checked,autoplay:f.elements.autoplay.checked,delay:+f.elements.delay.value}})
 }
}
function slides(){
 work.innerHTML='<form id="slides"><div class="sectionTitle"><h2>Homepage carousel</h2><button id="newSlide" type="button">+ Add slide</button></div><p>Use wide photos up to 2.5 MB each. Publish to save the photos, text and order together.</p><div id="slideList"></div><div class="saveBar"><button>Publish slides</button></div></form>'
 const list=$('#slideList')
 function add(v){
 const el=document.createElement('div')
 el.className='reorder slideEditor'
 el.innerHTML='<div class="media"></div><div class="cols">'+[['tag','Label',45],['top','Heading',14],['bottom','Gold heading',14],['description','Description',90],['button','Link text',20]].map(([k,label,max])=>input(k,label,v[k],'text','required maxlength="'+max+'"')).join('')+'<label>Destination<select name="target">'+select(['trials','selection','guide','about','status','gallery','faq'],v.target)+'</select></label></div>'
 photoControl(el.querySelector('.media'),v.pic.endsWith('.webp')?v.pic:v.pic+'.webp','',false)
 orderButtons(el,false);list.append(el);reorder(list)
 return el
 }
 c.slides.forEach(add)
 $('#newSlide').onclick=()=>{
 if(list.children.length>=12)return toast('Up to 12 slides are supported.')
 dirty=true;add({pic:'hero',tag:'Cricket trials',top:'Your next',bottom:'Trial',description:'Explore upcoming trials near you.',button:'Find your city',target:'trials'}).scrollIntoView({block:'center'})
 }
 $('#slides').onsubmit=async e=>{
 e.preventDefault()
 const slides=[]
 for(const row of list.children){
 const obj=Object.fromEntries([...row.querySelectorAll('[name]')].map(el=>[el.name,el.value.trim()]))
 const pic=await row.querySelector('.media').valueForSave()
 obj.pic=pic.startsWith('data:')||pic.startsWith('asset-')?pic:pic.replace('.webp','')
 slides.push(obj)
 }
 await save({slides})
 }
}
function customPages(){
 work.innerHTML='<section><div class="sectionTitle"><h2>Custom pages</h2><button id="newPage">+ Create page</button></div><p>Published pages appear in the footer and Page editor.</p><div class="pageRows">'+Object.entries(c.extra).map(([slug,v])=>'<div><span><b>'+esc(v.title)+'</b><a href="/pages/'+esc(slug)+'/" target="_blank">/pages/'+esc(slug)+'/ →</a></span><button data-edit="'+esc(slug)+'">Edit</button></div>').join('')+'</div></section><div id="customPanel"></div>'
 function open(key){
 if(dirty&&!confirm('Discard unsaved changes?'))return
 dirty=false
 const item=c.extra[key]||{},path='/pages/'+key+'/'
 $('#customPanel').innerHTML='<form id="custom"><h2>'+(key?'Edit page':'New page')+'</h2>'+(!key?input('slug','Page URL ending','','text','required pattern="[a-z0-9\\-]{1,64}" maxlength="64" placeholder="trial-rules"'):'')+input('title','Page title',item.title,'text','required maxlength="80"')+big('body','Page content',item.body,10000)+'<label><input name="register" type="checkbox" '+(item.register!==false?'checked':'')+'> Show registration button</label><div id="layout"></div><div class="saveBar"><button>Publish page</button>'+(key?'<button type="button" class="danger">Delete page</button>':'')+'</div></form>'
 const f=$('#custom'),collect=layoutEditor($('#layout'),path)
 f.elements.body.required=true
 f.onsubmit=async e=>{
 e.preventDefault()
 const slug=key||read(f,'slug')
 if(!key&&Object.hasOwn(c.extra,slug))return toast('This URL is in use.')
 const obj={title:read(f,'title'),body:read(f,'body'),register:f.elements.register.checked}
 await save({extra:{...c.extra,[slug]:obj},layouts:await collect('/pages/'+slug+'/')})
 }
 if(key)f.querySelector('.saveBar .danger').onclick=()=>{
 if(!confirm('Delete this page, its images and footer link?'))return
 const extra={...c.extra},edits={...c.edits},layouts={...c.layouts}
 delete extra[key];delete edits[path];delete layouts[path]
 save({extra,edits,layouts})
 }
 f.scrollIntoView({block:'start'})
 }
 $('#newPage').onclick=()=>open('')
 document.querySelectorAll('[data-edit]').forEach(b=>b.onclick=()=>open(b.dataset.edit))
}
function images(){
 const all=[...new Set([...data.assets,...c.gallery])].filter(n=>!['55.webp','58.webp','59.webp','61.webp'].includes(n)||c.gallery.includes(n)||['55.webp','58.webp'].includes(n))
 const labels={'logo.svg':'Brand logo','hero.webp':'Batting banner','bowler.webp':'Bowling banner','keeper.webp':'Keeper banner'}
 work.innerHTML='<p>Replace the logo everywhere, update banners or manage gallery photos. Maximum 2.5 MB per image.</p><div class="cols">'+['new-gallery',...all].map((name,i)=>{
 const add=!i
 return '<section><h3>'+esc(add?'Add gallery photo':labels[name]||(c.gallery.includes(name)?'Gallery photo '+(c.gallery.indexOf(name)+1):name.split('.')[0]))+'</h3><img '+(add?'hidden':'src="/'+esc(name)+'"')+' alt=""><input type="file" accept="image/png,image/jpeg,image/webp"><button>'+(add?'Add photo':'Replace')+'</button>'+(c.gallery.includes(name)&&c.gallery.length>1?'<button class="secondary">Remove</button>':'')+'</section>'
 }).join('')+'</div>'
 document.querySelectorAll('#work section').forEach((s,i)=>{
 const file=s.querySelector('input'),pic=s.querySelector('img'),name=['new-gallery',...all][i]
 file.onchange=()=>{if(file.files.length){pic.src=URL.createObjectURL(file.files[0]);pic.hidden=false}}
 s.querySelector('button').onclick=async()=>{
 const f=file.files[0]
 if(!f||f.size>2500000)return toast('Select an image under 2.5 MB')
 await pic.decode()
 const reader=new FileReader()
 reader.onload=async()=>{await request('image',{name,version:c.version,data:reader.result.split(',')[1]});await load();toast('Image published')}
 reader.readAsDataURL(f)
 }
 if(s.querySelector('.secondary'))s.querySelector('.secondary').onclick=async()=>{
 if(confirm('Remove this photo from the gallery?')){
 await request('remove-photo',{name,version:c.version});await load();toast('Gallery updated')
 }}
 })
}
function chooseTrials(list=[]){
 return '<fieldset><legend>Trial cities</legend>'+[...new Set([...Object.keys(c.trials),...list])].map(k=>'<label><input name="trial" type="checkbox" value="'+esc(k)+'" '+(list.includes(k)?'checked':'')+'>'+esc(k)+'</label>').join('')+'</fieldset>'
}
function addPlayer(){
 const request_key=Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,'0')).join('')
 const dlg=$('#record')
 dlg.innerHTML='<button class="close">Close</button><h2>Add player</h2><form>'+playerFields()+
 '<label>Payment option<select name="payment_plan"><option value="full">Full payment</option><option value="partial">Partial payment · ₹199 token</option></select></label>'+
 '<div class="addPayment"><label><input name="paid" type="checkbox"><span id="receiptLabel"></span></label>'+methodFields()+'<small id="planAdmin"></small></div>'+
 '<button>Create registration</button></form><p id="recordError" role="alert"></p>'
 const f=dlg.querySelector('form')
 const refresh=setupMethod(f,()=>f.elements.paid.checked)
 f.elements.paid.onchange=refresh
 const plan=f.elements.payment_plan
 f.elements.role.onchange=plan.onchange=()=>{
  const amount=c.fees[f.elements.role.value]
  plan.options[1].disabled=!amount
  if(!amount)plan.value='full'
  const partial=plan.value==='partial'
  f.querySelector('.addPayment').hidden=!amount
  $('#receiptLabel').textContent=(partial?'Token received · ':'Full payment received · ')+currency(partial?data.token:amount)
  $('#planAdmin').textContent=(partial?currency(amount)+' due at the ground. ':'No extra token or ground fee. ')+'Record T-shirt collection in the Payment tab.'
  f.elements.paid.checked=false
  refresh()
 }
 plan.onchange()
 dlg.querySelector('.close').onclick=()=>dlg.close()
 f.onsubmit=async e=>{
  e.preventDefault()
  const fd=new FormData(f),obj=Object.fromEntries(fd),submit=f.querySelector('button')
  if(!fd.getAll('trial').length)return showError('Choose a trial city.')
  const fee=c.fees[obj.role],paid=f.elements.paid.checked
  if(paid&&!confirm('Confirm receipt of '+currency(obj.payment_plan==='partial'?data.token:fee)+' by '+obj.method+' for '+obj.name+'?'))return
  submit.disabled=true
  try{
   const result=await request('add-player',{...obj,request_key,paid,fee,trials:fd.getAll('trial')})
   f.innerHTML='<h3>Application created</h3><p>Registration ID</p><b class="playerId">'+esc(result.player)+'</b> '+badge(paid||!fee?'Verified':'Unpaid')+'<p>Use this ID for payment status and the registered mobile number for trial results.</p>'
   $('#recordError').textContent=''
   $('#clearFilters').click()
   await load()
  }catch(err){showError(err.message);submit.disabled=false}
 }
 dlg.showModal()
 dlg.scrollTop=0
}
function showError(message){
 const error=$('#recordError')
 if(!error)return
 error.textContent=message
 error.scrollIntoView({block:'nearest'})
}
function password(){
 work.innerHTML='<form>'+input('current','Current password','','password','required')+input('password','New password (10 characters minimum)','','password','minlength="10" required')+'<button>Change password</button></form>'
 $('#work form').onsubmit=async e=>{e.preventDefault();await request('password',Object.fromEntries(new FormData(e.target)));signout();toast('Password updated. Sign in again.')}
}
load()
