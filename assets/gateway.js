'use strict'
const $=id=>document.getElementById(id)
const admin=location.pathname.replace(/\/$/,'')==='/gateway/admin'
const live=admin&&new URLSearchParams(location.search).get('mode')!=='test'
const money=n=>'₹'+Number(n).toLocaleString('en-IN')
const time=s=>new Date(s).toLocaleString('en-IN',{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit',timeZone:'Asia/Kolkata'})
let data,plan='full',key,receipt,busy=false,generation=0
$(admin?'manage':'shop').setAttribute('aria-current','page')
if(admin){
 document.querySelector('h1').innerHTML='Gateway <em>admin</em>'
 document.querySelector('.banner p').textContent='Review simulated UPI references. Decisions here only affect the sandbox.'
}
if(live){
 document.title='Live payments | True Cricket Talent Hunt'
 document.querySelector('.banner .label').innerHTML='<i></i> Player payments'
 document.querySelector('.banner p').textContent='Compare each UTR, recipient and amount with the bank statement. Approval confirms the player’s registration.'
 document.querySelector('#login button').textContent='Sign in to review →'
 document.querySelector('#access section').innerHTML='<div class="label">Live payments</div><h2>Payment review</h2><ol><li>Match the payment ID and UPI reference.</li><li>Check the credit in the receiving bank account.</li><li>Approve or decline the reference. The player sees the updated status.</li></ol>'
 document.querySelector('.provider .label').textContent='Player checkout · Manual verification'
 document.querySelector('.provider .actions').innerHTML='<a class="btn" href="/admin/#upi">UPI settings →</a><a href="/gateway/admin/?mode=test">Test history ↗</a>'
 document.querySelector('.ledger h2').textContent='Player payments'
 document.querySelector('.ledger > small').textContent='Latest 500 payments · Pending reviews first · India Standard Time'
 $('search').placeholder='Search player, ID or UTR'
 $('search').setAttribute('aria-label','Search player payments')
 $('filter').lastElementChild.remove()
 document.querySelector('footer span').textContent='Live payments · Bank verification required'
}
function show(section){
 for(const id of ['access','dashboard','checkout','loading'])$(id).hidden=id!==section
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
 receipt=null
 $('rows').replaceChildren();$('revision').textContent='';$('metrics').replaceChildren()
 $('qr').removeAttribute('src')
 $('receipt').hidden=true
 $('empty').hidden=false
 $('login').reset()
 show('access')
}
async function request(body,path='gateway'){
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
 for(const id of ['role','full','partial'])$(id).disabled=true
 try{await fn()}catch(e){message(e.message)}
 finally{busy=false;button.disabled=false;for(const id of ['role','full','partial'])$(id).disabled=false;if(data&&!admin)price()}
}
async function load(){
 const ticket=++generation
 const selected=admin?'':new URLSearchParams(location.search).get('payment')
 const result=await request(null,live?'live-payments':selected?'gateway?payment='+encodeURIComponent(selected):'gateway')
 if(!result||ticket!==generation)return
 data=result
 show(admin?'dashboard':'checkout')
 if(admin){render();return}
 const previous=$('role').value
 $('role').replaceChildren(...Object.keys(data.fees).map(role=>new Option(role,role)))
 if(previous in data.fees)$('role').value=previous
 if(result.current&&!receipt){
  plan=result.current.plan
  $('role').value=result.current.role
  display(result.current)
 }
 price()
 if(receipt){
  const row=result.current||data.rows.find(r=>r.id===receipt.id)
  if(row)status(row)
 }
}
$('login').onsubmit=e=>{
 e.preventDefault()
 action(e.target.querySelector('button'),async()=>{
  await request(Object.fromEntries(new FormData(e.target)),'login')
  e.target.reset();await load()
 })
}
$('exit').onclick=e=>action(e.target,async()=>{await request({},'logout');reset()})
function price(){
 const role=$('role').value,fee=data.fees[role],partial=plan==='partial'
 const amount=partial?data.token:fee,ground=partial?fee:0
 for(const option of ['full','partial']){
  $(option).querySelector('strong').textContent=money(option==='full'?fee:data.token)
  $(option).setAttribute('aria-pressed',option===plan)
 }
 $('explain').textContent=partial?'The token is separate. The entire role fee stays due at the ground.':'The full role fee is paid online. Nothing remains due at the ground.'
 $('ground').textContent=money(ground)
 $('total').textContent=money(amount+ground)
 $('start').disabled=data.paused||!fee||busy
 $('start').textContent=receipt&&receipt.state==='Active'&&!data.paused?'Show current QR':data.paused?'Testing paused':!fee?'No active fees':'Generate test QR · '+money(amount)
 return {role,plan,amount,ground}
}
function change(){
 history.replaceState(null,'','/gateway/');key=null;receipt=null;$('receipt').hidden=true;$('empty').hidden=false;price()
}
$('role').onchange=change
for(const option of ['full','partial'])$(option).onclick=()=>{plan=option;change()}
function status(row){
 receipt.state=row.state
 const active=row.state==='Active'
 $('state').textContent=row.state
 $('scan').hidden=!active
 $('submit').hidden=!active||data.paused
 $('start').textContent=data.paused?'Testing paused':active?'Show current QR':'Start another test'
 $('hint').textContent=active?(data.paused?'Testing paused':'This test QR expires in five minutes.'):
  row.state==='Under review'?'Open Gateway admin to approve or decline the sample.':
  row.state==='Approved'?'Test approved. Ground fee '+money(row.ground)+' · Free T-shirt eligible.':
  'You can start a new test.'
 if(!active)key=null
}
$('start').onclick=e=>action(e.currentTarget,async()=>{
 if(receipt?.state==='Active'){$('receipt').scrollIntoView({block:'nearest'});return}
 const payload=price()
 key??=crypto.randomUUID().replaceAll('-','')
 const result=await request({...payload,action:'start',key})
 if(!result)return
 history.replaceState(null,'','/gateway/?payment='+encodeURIComponent(result.id))
 display(result)
 $('receipt').scrollIntoView({block:'nearest'})
})
function display(result){
 receipt=result
 $('receiptTitle').textContent=money(result.amount)+' · '+(plan==='full'?'Full payment':'Token payment')
 $('paymentId').textContent=result.id
 $('reference').textContent=result.reference
 if(result.qr)$('qr').src='data:image/png;base64,'+result.qr
 $('empty').hidden=true;$('receipt').hidden=false
 status({...result,state:result.state||'Active'})
}
$('submit').onclick=e=>action(e.currentTarget,async()=>{
 const result=await request({action:'submit',id:receipt.id,reference:receipt.reference})
 if(result)status(result)
})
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
 if(live){
  $('health').textContent=data.enabled?(data.provider==='youpi'?'YouPI-PG enabled':'Direct UPI enabled'):'Online payments paused'
  $('revision').textContent='Receiving UPI ID · '+(data.upi||'No account configured')
 }else{
 $('health').textContent=data.paused?'Testing paused':'Sandbox enabled'
 $('revision').textContent='YouPI '+data.revision+' · '+(data.ready?'Core loaded':'Loads on first test')+' · Simulated payments only'
 $('pause').textContent=data.paused?'Resume testing':'Pause testing'
 }
 $('metrics').replaceChildren(...[live?'Payments':'All tests','Under review','Approved','Declined'].map((name,i)=>{
  const item=element('div',name,'metric')
  item.append(element('b',data.rows.filter(r=>!i||r.state===name).length));return item
 }))
 const query=$('search').value.toLowerCase().trim(),filter=$('filter').value
 const rows=data.rows.filter(r=>(!filter||filter===r.state)&&[r.id,r.role,r.reference,r.name,r.player,r.upi,r.provider].join(' ').toLowerCase().includes(query))
 $('rows').replaceChildren(...rows.map(row=>{
  const entry=element('article','','entry'),badge=element('span',row.state,'pill')
  badge.dataset.state=row.state
  if(live){
   const player=cell(row.name,row.player+' · '+row.role)
   const details=cell(row.provider==='youpi'?'YouPI-PG':'Direct UPI',row.id)
   details.append(element('small',time(row.created)))
   const receipt=cell(money(row.amount)+(row.plan==='partial'?' token':''),row.reference?'UTR '+row.reference:'No reference')
   receipt.append(element('small',row.upi))
   entry.append(player,details,receipt,badge)
  }else{
  const link=element('a',row.id)
  link.href='/gateway/?payment='+encodeURIComponent(row.id)
  const identity=cell('',time(row.created))
  identity.firstChild.append(link)
  entry.append(identity,cell(row.role,row.plan==='partial'?'Token':'Full payment'),
               cell(money(row.amount),row.reference),badge)
  }
  if(row.state==='Under review'){
   const buttons=element('div','','actions')
   for(const name of ['Approve','Decline']){
    const btn=element('button',name,name==='Decline'?'plain':'')
    btn.onclick=()=>action(btn,async()=>{
     if(live){
      if(!confirm(name+' '+money(row.amount)+' for '+row.name+'? Check the bank credit against UTR '+row.reference+' first.'))return
      if(await request({id:row.reg_id,revision:row.revision,utr:row.reference,decision:name==='Approve'?'Verified':'Rejected'},'verify'))await load()
      return
     }
     if(await request({action:name.toLowerCase(),id:row.id,reference:row.reference}))await load()
    })
    buttons.append(btn)
   }
   entry.append(buttons)
  }
  return entry
 }))
 if(!rows.length)$('rows').append(element('p',data.rows.length?'No matching payments.':live?'No player payments yet. New checkouts will appear here.':'No tests yet. Choose New test to try a payment.'))
}
$('filter').onchange=render;$('search').oninput=render
if(!live)$('pause').onclick=e=>action(e.currentTarget,async()=>{
 if(await request({action:'pause',paused:!data.paused}))await load()
})
$('refresh').onclick=e=>action(e.currentTarget,load)
function sync(){
 if(!data||busy||document.hidden)return
 load().catch(()=>message('Unable to refresh. Check your connection.'))
}
setInterval(sync,10000)
document.addEventListener('visibilitychange',sync)
window.onpageshow=e=>{if(e.persisted)location.reload()}
load().catch(e=>{reset();message(e.message)})
