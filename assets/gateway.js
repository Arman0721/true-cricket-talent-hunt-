'use strict'
const $=id=>document.getElementById(id)
const money=n=>'₹'+Number(n).toLocaleString('en-IN')
const time=s=>new Date(s).toLocaleString('en-IN',{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit',second:'2-digit',year:'numeric',timeZone:'Asia/Kolkata'})
let data,busy=false,generation=0,refreshing=false
const labels={direct:'Direct UPI',youpi:'YouPI-PG',phonepe:'PhonePe PG',bank:'Bank transfer',ground:'Ground fee',manual:'Staff receipt'}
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
 $('health').textContent=$('summary').textContent=''
 $('login').reset()
 show('access')
}
async function request(body,path='live-payments'){
 const controller=new AbortController()
 const timer=setTimeout(()=>controller.abort(),15000)
 try{
 const opts=body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{}
 const res=await fetch('/api/'+path,{...opts,cache:'no-store',signal:controller.signal})
 if(res.status===401&&path!=='login'){reset();return null}
 const result=await res.json().catch(()=>{throw Error('Payments are temporarily unavailable. Please retry.')})
 if(!res.ok)throw Error(result.error||'Unable to complete the request.')
 return result
 }catch(e){
  if(controller.signal.aborted)throw Error('The connection timed out. Refresh to check the latest status before retrying.')
  throw e
 }finally{clearTimeout(timer)}
}
async function perform(button,fn){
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
 render()
 show('dashboard')
 $('connection').textContent=''
 $('syncTime').textContent='Updated '+time(new Date())+' IST'
}
$('login').onsubmit=e=>{
 e.preventDefault()
 perform(e.target.querySelector('button'),async()=>{
  await request(Object.fromEntries(new FormData(e.target)),'login')
  e.target.reset();await load()
 })
}
$('exit').onclick=e=>perform(e.target,async()=>{await request({},'logout');reset()})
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
 if(data.bank)$('revision').textContent+=' · IMPS / NEFT enabled'
 const totals=data.totals
 const count=state=>data.rows.filter(r=>r.state===state).length
 $('metrics').replaceChildren(...[['Collected',money(totals.collected)],['To review',count('Under review')],
   ['Approved',count('Approved')],['Active / pending',count('Active')+count('Pending')]].map(([name,value])=>{
   const item=element('div',name,'metric')
   item.append(element('b',value));return item
 }))
 const rows=filteredPayments()
 $('summary').textContent=rows.length+' payment records · '+money(rows.reduce((n,r)=>n+(r.state==='Approved'?r.amount:0),0))+' approved in this view'
 $('rows').replaceChildren(...rows.map(row=>{
  const entry=element('article','','entry'),badge=element('span',row.state,'pill')
  badge.dataset.state=row.state
  const auto=row.provider==='phonepe'
  const player=cell(row.name,row.player+' · '+row.role)
  const details=cell(labels[row.provider],row.id)
  details.append(element('small','Created '+time(row.created)))
  const receipt=cell(money(row.amount)+(row.plan==='partial'?' token':''),row.reference?(auto?'Txn ':'Ref ')+row.reference:row.state==='Approved'?'Recorded by staff':'Awaiting payment')
  receipt.append(element('small',row.upi))
  if(!['Active','Pending','Expired'].includes(row.state))receipt.append(element('small',row.state+' · '+time(row.updated)))
  entry.append(player,details,receipt,badge)
  if(auto&&row.state==='Pending'){
   const btn=element('button','Check status','plain')
   btn.onclick=()=>perform(btn,async()=>{
    const checked=await request({id:row.id},'phonepe/check')
    if(checked){await load();message('PhonePe status · '+checked.state)}
   })
   entry.append(btn)
  }
  if(row.has_proof){
   const link=element('a','View screenshot ↗','proofLink')
   link.href='/api/payment-proof/'+encodeURIComponent(row.id)
   link.target='_blank'
   link.rel='noopener'
   receipt.append(link)
  }
  if(row.state==='Mismatch')entry.append(element('small','Credit received. Check the registration and contact the player before collecting more.'))
  if(row.state==='Under review'){
   const buttons=element('div','','actions')
   for(const name of ['Approve','Decline']){
    const btn=element('button',name,name==='Decline'?'plain':'')
    btn.onclick=()=>perform(btn,async()=>{

      if(!confirm(name+' '+money(row.amount)+' for '+row.name+'? Check the bank credit against reference '+row.reference+' first.'))return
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
function filteredPayments(){
 const term=$('search').value.toLowerCase().trim(),filter=$('filter').value,method=$('method').value
 return data.rows.filter(r=>(!method||r.provider===method)&&(!filter||filter===r.state)&&
   [r.id,r.role,r.reference,r.name,r.player,r.upi,r.provider,labels[r.provider]].join(' ').toLowerCase().includes(term))
}
function exportRows(name,keys,rows){
 const content=[keys,...rows.map(row=>keys.map(k=>row[k]))]
 const csv=content.map(row=>row.map(v=>'"'+String(v??'').replace(/^([\s]*[=+@-])/,"'$1").replaceAll('"','""')+'"').join(',')).join('\r\n')
 const a=element('a','')
 a.href=URL.createObjectURL(new Blob(['\ufeff'+csv],{type:'text/csv;charset=utf-8'}))
 a.download='TCTH-'+name+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
$('exportPayments').onclick=()=>exportRows('payments',['id','player','name','provider','amount','plan','state','reference','upi','created','updated'],filteredPayments())
$('method').onchange=$('filter').onchange=render;$('search').oninput=render
$('refresh').onclick=e=>perform(e.currentTarget,load)
function sync(){
 if(!data||busy||refreshing||document.hidden)return
 refreshing=true
 load().catch(()=>{$('syncTime').textContent='Offline · showing previous data. Refresh to retry.'}).finally(()=>{refreshing=false})
}
setInterval(sync,10000)
document.addEventListener('visibilitychange',sync)
window.onpageshow=e=>{if(e.persisted)location.reload()}
async function connect(){
 show('loading')
 $('connection').textContent='Checking your admin session…'
 try{await load()}catch(e){
  show('loading')
  $('connection').textContent=e.message
 }
}
$('retry').onclick=e=>{e.preventDefault();connect()}
connect()
