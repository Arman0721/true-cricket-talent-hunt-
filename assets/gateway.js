'use strict'
const $=id=>document.getElementById(id)
const money=n=>'₹'+Number(n).toLocaleString('en-IN')
const time=s=>new Date(s).toLocaleString('en-IN',{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit',second:'2-digit',year:'numeric',timeZone:'Asia/Kolkata'})
let data,busy=false,generation=0
const labels={direct:'Direct UPI',youpi:'YouPI-PG',phonepe:'PhonePe PG'}
function show(section){
 for(const id of ['access','dashboard','loading'])$(id).hidden=id!==section
 $('exit').hidden=!data
}
function message(value=''){
 $('message').textContent=value
 $('message').hidden=!value
 if(value)$('message').scrollIntoView({block:'center'})
}
function reset(){
 generation++
 data=null

 $('rows').replaceChildren();$('revision').textContent='';$('metrics').replaceChildren()
 $('login').reset()
 show('access')
}
async function request(body,path='live-payments'){
 const res=await fetch('/api/'+path,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})
 if(res.status===401&&path!=='login'){reset();return null}
 const result=await res.json()
 if(!res.ok)throw Error(result.error||'Unable to complete the request.')
 return result
}
async function action(button,fn){
 if(busy)return
 busy=true;generation++;message()
 button.disabled=true
 try{await fn()}catch(e){message(e.message)}
 finally{busy=false;button.disabled=false}
}
async function load(){
 const ticket=++generation
 const result=await request()
 if(!result||ticket!==generation)return
 data=result
 show('dashboard')
 render()
}
$('login').onsubmit=e=>{
 e.preventDefault()
 action(e.target.querySelector('button'),async()=>{
  await request(Object.fromEntries(new FormData(e.target)),'login')
  e.target.reset();await load()
 })
}
$('exit').onclick=e=>action(e.target,async()=>{await request({},'logout');reset()})
function element(tag,text,cls=''){
 const item=document.createElement(tag)
 item.className=cls;item.textContent=text
 return item
}
function cell(value,sub){
 const div=element('div','')
 div.append(element('b',value),element('small',sub));return div
}
function render(){
 const auto=data.provider==='phonepe'
 $('mode').textContent=auto?'PhonePe · Automatic verification':'UPI · Manual bank verification'
 $('health').textContent=data.enabled?labels[data.provider]+' enabled':'Online payments paused'
 $('revision').textContent=auto?(data.connected?'Merchant '+data.phonepe.merchant+' · Server confirmation required':'Connection unavailable · Check settings'):'Receiving UPI ID · '+(data.upi||'No account configured')
 $('metrics').replaceChildren(...['Payments','Needs attention','Approved','Pending'].map((name,i)=>{
  const item=element('div',name,'metric')
  item.append(element('b',data.rows.filter(r=>!i||(i===1?['Under review','Mismatch'].includes(r.state):r.state===name)).length));return item
 }))
 const query=$('search').value.toLowerCase().trim(),filter=$('filter').value
 const rows=data.rows.filter(r=>(!filter||filter===r.state)&&[r.id,r.role,r.reference,r.name,r.player,r.upi,r.provider].join(' ').toLowerCase().includes(query))
 $('rows').replaceChildren(...rows.map(row=>{
  const entry=element('article','','entry'),badge=element('span',row.state,'pill')
  badge.dataset.state=row.state
  const auto=row.provider==='phonepe'
  const player=cell(row.name,row.player+' · '+row.role)
  const details=cell(labels[row.provider],row.id)
  details.append(element('small','Created '+time(row.created)))
  const receipt=cell(money(row.amount)+(row.plan==='partial'?' token':''),row.reference?(auto?'Txn ':'UTR ')+row.reference:'Awaiting payment')
  receipt.append(element('small',row.upi))
  if(!['Active','Pending'].includes(row.state))receipt.append(element('small',row.state+' · '+time(row.updated)))
  entry.append(player,details,receipt,badge)
  if(auto&&row.state==='Pending'){
   const btn=element('button','Check status','plain')
   btn.onclick=()=>action(btn,async()=>{
    const checked=await request({id:row.id},'phonepe/check')
    if(checked){await load();message('PhonePe status · '+checked.state)}
   })
   entry.append(btn)
  }
  if(row.state==='Mismatch')entry.append(element('small','Credit received. Check the registration and contact the player before collecting more.'))
  if(row.state==='Under review'){
   const buttons=element('div','','actions')
   for(const name of ['Approve','Decline']){
    const btn=element('button',name,name==='Decline'?'plain':'')
    btn.onclick=()=>action(btn,async()=>{

      if(!confirm(name+' '+money(row.amount)+' for '+row.name+'? Check the bank credit against UTR '+row.reference+' first.'))return
      if(await request({id:row.reg_id,revision:row.revision,utr:row.reference,decision:name==='Approve'?'Verified':'Rejected'},'verify'))await load()
    })
    buttons.append(btn)
   }
   entry.append(buttons)
  }
  return entry
 }))
 if(!rows.length)$('rows').append(element('p',data.rows.length?'No matching payments.':'No player payments yet. New checkouts will appear here.'))
}
$('filter').onchange=render;$('search').oninput=render
$('refresh').onclick=e=>action(e.currentTarget,load)
function sync(){
 if(!data||busy||document.hidden)return
 load().catch(()=>message('Unable to refresh. Check your connection.'))
}
setInterval(sync,10000)
document.addEventListener('visibilitychange',sync)
window.onpageshow=e=>{if(e.persisted)location.reload()}
load().catch(e=>{reset();message(e.message)})
