const $=s=>document.querySelector(s)
const nav=$('nav'), menu=$('#menu'), signup=$('#signup'), form=$('#signup form'), statusText=$('#signup [role=status]')
function toggle(open){
 nav.classList.toggle('open',open)
 menu.setAttribute('aria-expanded',open)
 menu.textContent=open?'×':'☰'
}
menu.onclick=()=>toggle(!nav.classList.contains('open'))
nav.onclick=()=>toggle(false)
const viewer=$('#viewer'),photos=[...document.querySelectorAll('.grid button')]
if(photos.length){
 viewer.insertAdjacentHTML('beforeend','<div class="photoControls"><button aria-label="Previous photo">‹</button><span aria-live="polite"></span><button aria-label="Next photo">›</button></div>')
 let index=0
 function showPhoto(n){
  index=(n+photos.length)%photos.length
  const photo=photos[index].querySelector('img')
  $('#viewer img').src=photo.src
  $('#viewer img').alt=photo.alt
  $('.photoControls span').textContent=(index+1)+' / '+photos.length+' · '+photo.alt+(photos[index].querySelector('small')?' · AI illustration':'')
 }
 photos.forEach((b,i)=>b.onclick=()=>{showPhoto(i);viewer.showModal()})
 const arrows=viewer.querySelectorAll('.photoControls button')
 arrows.forEach((b,i)=>{b.hidden=photos.length===1;b.onclick=()=>showPhoto(index+(i?1:-1))})
 viewer.onkeydown=e=>{
  if(e.key==='ArrowRight')showPhoto(index+1)
  if(e.key==='ArrowLeft')showPhoto(index-1)
 }
}
document.querySelectorAll('.close').forEach(b=>b.onclick=()=>b.parentNode.close())
let opts,registrationKey
const newRequestKey=()=>Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,'0')).join('')
const money=v=>v==null?'Pending':'₹'+Number(v).toLocaleString('en-IN')
const primary=$('#trialCity'),others=$('#otherCities'),addCity=$('#addCity')
function cityOptions(){
 const boxes=[...form.querySelectorAll('select[name=trial]')]
 const selected=boxes.map(box=>box.value)
 for(const box of boxes){
  const previous=box.value
  box.replaceChildren(new Option('Select trial city',''))
  for(const name of opts.cities){
   if(!selected.includes(name)||name===previous)box.add(new Option(name,name))
  }
  box.value=previous
 }
 addCity.disabled=selected.includes('')||boxes.length>=opts.cities.length
 addCity.hidden=opts.cities.length<=1
}
addCity.onclick=()=>{
 const row=document.createElement('div'),box=document.createElement('select'),remove=document.createElement('button')
 box.name='trial';box.required=true;box.setAttribute('aria-label','Additional trial city')
 remove.type='button';remove.textContent='×';remove.setAttribute('aria-label','Remove additional city')
 remove.onclick=()=>{row.remove();cityOptions();addCity.focus()}
 row.append(box,remove);others.append(row);cityOptions();box.focus()
}
function calculate(){
 const role=form.elements.role.value

 const fee=opts.fees[role]
 const token=form.querySelector('[value="partial"]')
 token.disabled=fee===0
 if(token.disabled)form.elements.payment_plan.value='full'
 const partial=token.checked
 const online=partial?opts.token:fee,ground=partial?fee:0
 $('#fullNow').textContent=role?money(fee)+' now':'Choose role'
 $('#later').textContent=role?money(fee)+' at the ground':'Full role fee at the ground'
 $('#amount').innerHTML='<span>Pay online<b>'+money(online)+'</b></span><span>At the ground<b>'+money(ground)+'</b></span><span>Total cost<b>'+money(role?online+ground:null)+'</b></span><small>'+(partial?'The ₹199 token is extra. ':'No token required. ')+'Free T-shirt at the ground after payment approval.</small>'
 const paused=opts.checkout===false&&fee>0
 if(!paused&&fee>0)$('#amount').insertAdjacentHTML('beforeend','<small>'+(opts.provider==='phonepe'?'PhonePe PG · Automatic payment verification':opts.provider==='youpi'?'YouPI-PG · Submit your UPI reference for bank review':'UPI · Submit your reference for bank review')+'</small>')
 if(paused)$('#amount').insertAdjacentHTML('beforeend','<small>Online payment is paused. Save your ID and return through Payment Status to complete payment later.</small>')
 form.querySelector('[type=submit]').textContent=paused?'Save application →':role&&online?'Continue to pay '+money(online)+' →':'Continue registration →'
 statusText.textContent=''
}
form.onchange=e=>{if(e.target.name==='trial')cityOptions();calculate()}
document.querySelectorAll('.register,[data-reg]').forEach(b=>b.onclick=async()=>{
 toggle(false)
 form.hidden=true
 statusText.textContent='Loading registration…'
 signup.showModal()
 try{
 const response=await fetch('/options')
 if(!response.ok)throw Error('Unavailable')
 opts=await response.json()
 registrationKey=newRequestKey()
 form.reset()
 form.elements.state.length=1
 opts.states.forEach(x=>form.elements.state.add(new Option(x,x)))
 others.replaceChildren()
 primary.value=''
 cityOptions()
 if(opts.cities.includes(document.body.dataset.city))primary.value=document.body.dataset.city
 cityOptions()
 const role=form.elements.role
 role.length=1
 for(const [name,fee] of Object.entries(opts.fees))role.add(new Option(name+' · '+money(fee),name))
 role.value=b.dataset.role||''
 form.hidden=false
 statusText.textContent=''
 signup.scrollTop=0
 calculate()
 }catch{statusText.textContent='Registration unavailable. Please try again.'}
})
form.onsubmit=async e=>{
 e.preventDefault()
 const submit=form.querySelector('button[type=submit]'),fd=new FormData(form),data=Object.fromEntries(fd)
 if(submit.disabled)return
 data.request_key=registrationKey
 data.trials=fd.getAll('trial')
 data.fee=opts.fees[data.role]
 if(!data.trials.length){primary.focus();return}
 submit.disabled=true
 try{
 const response=await fetch('/register',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)})
 if(!response.ok){statusText.textContent=(await response.json()).error;return}
 const result=await response.json()
 try{
  sessionStorage.setItem('trialProfile',JSON.stringify({player:result.player,phone:data.phone}))
 }catch{
  form.hidden=true
  statusText.textContent='Application saved. Your ID is '+result.player+'. Open Payment Status with this ID to continue.'
  return
 }
 // Changing just the fragment on the status page does not reload the profile.
 if($('#lookup')){
  history.replaceState(null,'','/status/#payment')
  location.reload()
 }else location.assign('/status/#payment')
 }catch{statusText.textContent='Could not save registration. Please try again.'}
 finally{submit.disabled=false}
}
if(document.body.dataset.open==='0')document.querySelectorAll('.rates button').forEach(b=>{b.disabled=true;b.title='Registration closed'})
const hero=$('.hero')
if(hero&&$('.track').children.length===1){$('.dots').hidden=true;$('.arrows').hidden=true}
else if(hero){
 const track=$('.track'),pause=$('#pause'),dots=[...document.querySelectorAll('.dots button:not(#pause)')]
 let index=0,timer,paused=document.body.dataset.auto==='0'||matchMedia('(prefers-reduced-motion: reduce)').matches,start
 function schedule(){
  clearInterval(timer)
  if(!paused)timer=setInterval(()=>{if(!document.hidden&&!signup.open&&!hero.querySelector(".slide :focus"))go(index+1)},Number(document.body.dataset.delay)*1000)
 }
 function go(i){
  index=(i+dots.length)%dots.length
  track.style.transform='translateX(-'+index*100+'%)'
  dots.forEach((d,j)=>{
   d.classList.toggle('active',index===j)
   d.setAttribute('aria-pressed',index===j)
   track.children[j].inert=j!==index
  })
  $('.count').textContent=String(index+1).padStart(2,'0')
  schedule()
 }
 function update(){
  pause.textContent=''
  pause.setAttribute('aria-label',paused?'Play slideshow':'Pause slideshow')
  schedule()
 }
 pause.onclick=()=>{paused=!paused;update()}
 dots.forEach((d,i)=>d.onclick=()=>go(i))
 $('#prev').onclick=()=>go(index-1)
 $('#next').onclick=()=>go(index+1)
 hero.onkeydown=e=>{if(e.key==='ArrowLeft')go(index-1);if(e.key==='ArrowRight')go(index+1)}
 hero.onpointerdown=e=>{if(!e.target.closest('a,button')){start=e.clientX;hero.setPointerCapture(e.pointerId)}}
 hero.onpointercancel=()=>start=null
 hero.onpointerup=e=>{
  if(start!=null&&Math.abs(start-e.clientX)>45)go(index+Math.sign(start-e.clientX))
  start=null
 }
 go(0);update()
}
if($('#search'))$('#search').oninput=e=>{
 let visible=0
 document.querySelectorAll('.cities a').forEach(a=>{
  a.hidden=!a.textContent.toLowerCase().includes(e.target.value.toLowerCase().trim())
  if(!a.hidden)visible++
 })
 $('#empty').hidden=visible>0
}
if($('.rail')){
 for(const b of document.querySelectorAll('.move'))b.onclick=()=>{
 const row=$('.rail'),dir=Number(b.dataset.dir)
 let x=row.scrollLeft+dir*(row.firstElementChild.offsetWidth+20)
 if(dir>0&&row.scrollLeft+row.clientWidth>=row.scrollWidth-2)x=0
 if(dir<0&&row.scrollLeft<2)x=row.scrollWidth
 row.scrollTo({left:x,behavior:'smooth'})
 }
}
if($('#lookup')){
 const holder=$('#player'),msg=$('#message'),lookup=$('#lookup')
 const safe=s=>String(s??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
 const verification=p=>p.verified?line('Verified · IST',new Date(p.verified).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'})):''
 let nextCheck=0,checking=false
 async function phonepeRequest(action,body){
  const res=await fetch('/phonepe/'+action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...credentials,...body})})
  const data=await res.json()
  if(!res.ok)throw Error(data.error||'Check Payment Status before paying again.')
  return data
 }
 function phonepePanel(pay,p){
  pay.innerHTML='<div class="youpiReceipt"><b>PhonePe Payment Gateway</b>'+(p.payment_id?'<small>ORDER ID</small><strong>'+safe(p.payment_id)+'</strong>':'')+'</div>'+
   '<p role="status">'+(p.conflict?'Contact the organiser about this payment. Do not pay again.':
      p.pending?'Waiting for PhonePe confirmation. If debited, do not pay again. This page updates automatically.':
      p.failed&&p.can_start?'PhonePe reported a failed payment. If debited, contact the organiser before retrying.':
      p.can_start?'Choose UPI or another available payment method on PhonePe. Your registration updates after PhonePe confirms the payment.':
      'Checkout is unavailable. Please return later with your registration ID.')+'</p>'+
   (p.can_start?'<button id="phonepePay">'+(p.pending?'Resume checkout':'Pay '+money(p.online)+' with PhonePe')+' →</button>':'')
  if($('#phonepePay'))$('#phonepePay').onclick=async e=>{
   const button=e.currentTarget
   button.disabled=true
   try{
    const data=await phonepeRequest('start',{amount:p.online})
    if(button.isConnected)location.assign(data.url)
   }catch(err){pay.querySelector('[role=status]').textContent=err.message;button.disabled=false}
  }
 }
 let checkoutMethod='upi'
 function manualPanel(pay,p){
  const bank=p.provider==='bank'
  const switcher=p.bank_available?'<div class="methodChoice"><button id="selectUPI" aria-pressed="'+!bank+'">UPI / QR</button><button id="selectBank" aria-pressed="'+bank+'">Bank transfer</button></div>':''
  const label=bank?'IMPS / NEFT':p.provider==='youpi'?'YouPI-PG · UPI checkout':'Direct UPI'
  const order='<div class="youpiReceipt"><b>'+label+'</b><small>PAYMENT ID</small><strong>'+safe(p.payment_id)+'</strong></div>'
  const details=bank&&p.bank?line('Account holder',p.bank.name)+line('Bank',p.bank.bank)+line('Account number',p.bank.number)+line('IFSC',p.bank.ifsc)+
    '<button class="copyPayment" id="copyAccount">Copy account number</button><ol><li>Transfer '+money(p.online)+' by IMPS or NEFT. Verify the beneficiary name in your bank app first.</li><li>Submit the successful transfer reference below. Do not pay by UPI as well.</li></ol>':
    p.uri?'<img class="qr" alt="Scan to pay by UPI" src="data:image/png;base64,'+p.qr+'">'+line('Recipient',p.payee)+line('UPI ID',p.upi)+
    '<button class="copyPayment" id="copyAccount">Copy UPI ID</button><a class="btn payLink" href="'+safe(p.uri)+'">Pay with UPI →</a>'+
    (/Android/i.test(navigator.userAgent)?'<div class="upiApps">'+[['Google Pay','com.google.android.apps.nbu.paisa.user'],['PhonePe','com.phonepe.app'],['Paytm','net.one97.paytm']].map(([name,app])=>'<a href="intent://pay?'+safe(p.uri.split('?')[1])+'#Intent;scheme=upi;package='+app+';end">'+name+'</a>').join('')+'</div>':'')+
    '<ol><li>Scan the QR or choose an installed UPI app. If an app does not open, use the QR or copy the UPI ID.</li><li>Check the recipient and '+money(p.online)+'. Pay once only. Never share your PIN or OTP.</li><li>Submit the successful 12-digit UPI reference for manual verification.</li></ol>':
    '<p>New payments are paused. If already paid, submit your reference below.</p>'
  pay.innerHTML=switcher+order+(p.payment==='Rejected'?'<p class="warn">Receipt declined. Check your bank statement before retrying. Do not pay twice.</p>':'')+details+
    '<form id="proof"><label>'+(bank?'Bank reference (IMPS / NEFT)':'UPI reference (UTR)')+'<input name="utr" autocomplete="off" required '+(bank?'pattern="[a-zA-Z0-9]{8,30}" maxlength="30" placeholder="8–30 letters and digits"':'inputmode="numeric" pattern="[0-9]{12}" maxlength="12" placeholder="12 digits"')+'></label><button>Submit for verification</button></form>'
  if($('#copyAccount'))$('#copyAccount').onclick=async e=>{
   const value=bank?p.bank.number:p.upi
   try{await navigator.clipboard.writeText(value);e.target.textContent='Copied ✓'}catch{window.prompt('Copy',value)}
  }
  if(p.bank_available){
   const switchTo=method=>{
    if((bank?'bank':'upi')===method)return
    if($('#proof input').value&&!confirm('Clear the reference and change payment method?'))return
    checkoutMethod=method;view(null,true)
   }
   $('#selectUPI').onclick=()=>switchTo('upi')
   $('#selectBank').onclick=()=>switchTo('bank')
  }
  $('#proof').onsubmit=async e=>{
   e.preventDefault()
   const button=e.target.querySelector('button')
   if(button.disabled)return
   button.disabled=true
   try{await view(e.target.elements.utr.value)}finally{button.disabled=false}
  }
 }
 function refundPanel(pay,p){
  if(!p.received)return
  const available=p.received-p.refunded
  const history=p.refunds.map(r=>line('Refund #'+r.id+' · '+r.state,money(r.amount))).join('')
  pay.insertAdjacentHTML('beforeend','<section class="refundBox"><h3>Refunds</h3>'+history+
    (p.reserved?'<p>Your request is being processed. Approved requests are marked Returned once the organiser records the payout.</p>':
      available?'<details><summary>Request a refund</summary><p>We review requests individually. Never share a PIN, OTP or bank password.</p><form id="refundRequest"><label>Amount (up to '+money(available)+')<input name="amount" type="number" min="1" max="'+available+'" step="1" required></label><label>Reason<textarea name="reason" maxlength="350" required></textarea></label><button>Submit request</button><p role="alert"></p></form></details>':'<p>All payments have been returned.</p>')+'</section>')
  const f=$('#refundRequest')
  if(f)f.onsubmit=async e=>{
   e.preventDefault()
   const btn=f.querySelector('button')
   btn.disabled=true
   try{
    const res=await fetch('/refund',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...credentials,amount:Number(f.elements.amount.value),reason:f.elements.reason.value})})
    const result=await res.json()
    if(!res.ok)throw Error(result.error)
    await view()
   }catch(error){f.querySelector('[role=alert]').textContent=error.message}finally{btn.disabled=false}
  }
 }
 let credentials,reviewTimer,lastProfile,recipient,amount,payment_id,sequence=0
 const line=(k,v)=>'<div><small>'+safe(k)+'</small><strong>'+safe(v)+'</strong></div>'
 function tokenDetails(p){
  if(p.payment_plan==='legacy')return ''
  return line('Ground fee · '+p.ground,money(p.ground_fee))+line('Total cost',money(p.total))+
   line('Amount received',money(p.received))+(p.refunded?line('Refunded',money(p.refunded))+line('Net paid',money(p.received-p.refunded)):'')+line('Free T-shirt',p.shirt)
 }
 async function view(utr,watch=false){
  const ticket=++sequence
  clearTimeout(reviewTimer)
  msg.textContent=''
  try{
   const resp=await fetch(utr?'/payment':'/profile',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...credentials,utr,recipient,amount,payment_id,method:checkoutMethod})})
   const p=await resp.json()
   if(ticket!==sequence)return
   if(!resp.ok){
    if(resp.status===403){
     try{sessionStorage.removeItem('trialProfile')}catch{}
     holder.hidden=true;holder.replaceChildren();$('.lookup').hidden=false
     msg.textContent=p.error;return
    }
    throw Error(p.error)
   }
   try{sessionStorage.setItem('trialProfile',JSON.stringify(credentials))}catch{}
   if(p.pending&&!p.conflict&&!checking&&Date.now()>nextCheck){
    nextCheck=Date.now()+10000
    checking=true
    phonepeRequest('check',{}).then(result=>{
     if(result.state!=='Pending'&&ticket===sequence)view(null,true)
    }).catch(()=>{nextCheck=Date.now()+20000}).finally(()=>{checking=false})
   }
   const check=()=>{if(document.hidden||$('#proof input')?.value)reviewTimer=setTimeout(check,3000);else view(null,true)}
   reviewTimer=setTimeout(check,3000)
   const signature=JSON.stringify(p)
   if(watch&&lastProfile===signature)return
   lastProfile=signature;recipient=p.upi;amount=p.online;payment_id=p.payment_id
   $('.lookup').hidden=true;holder.hidden=false
   const paid=p.payment==='Verified',review=p.payment==='Under review',cancel=p.status==='Cancelled'
   holder.innerHTML='<div class="tag">Player centre</div><h1>'+safe(p.name)+'</h1><div class="profileLayout"><article><small>YOUR REGISTRATION ID</small><h3>'+safe(p.player)+'</h3><button id="copy">Copy ID</button> '+(!paid&&!review&&!cancel?'<button id="goPay">Go to payment ↓</button>':'')+'<p>Save this ID for payment status. Use your registered mobile number to check trial results.</p>'+
    line('Registration',cancel?'Cancelled':paid?'Successfully registered':p.payment==='Rejected'?'Incomplete · check the review note':'Pending payment verification')+line(p.token_fee?'Partial payment · Token':p.payment_plan==='full'?'Full payment':'Payment',paid?'Approved':p.payment==='Rejected'?'Declined':p.payment)+verification(p)+tokenDetails(p)+line('Trial status',p.status)+line('Playing role',p.role)+line('Trial cities',p.trials)+
    '<div class="panelActions"><button id="refreshProfile">Refresh</button><button id="leave">Back to status &amp; results</button></div></article><article><div class="tag">'+(p.token_fee?'Partial payment · Token':p.payment_plan==='full'?'Full payment':'Registration fee')+'</div><h2>'+money(p.online)+'</h2>'+(p.payment_plan!=='legacy'&&!cancel?'<p class="groundNote">'+(p.ground==='Due'?'Pay the full '+money(p.fee)+' separately at the ground. ':'No extra token or ground fee. ')+(p.shirt==='Collected'?'Free T-shirt collected.':paid?'Show your ID at the ground to collect your free T-shirt.':'Payment approval includes a free T-shirt at the ground.')+'</p>':'')+'<div id="pay"></div></article></div>'
   if($('#goPay'))$('#goPay').onclick=()=>$('#pay').parentElement.scrollIntoView({behavior:'smooth'})
   $('#copy').onclick=async()=>{try{await navigator.clipboard.writeText(p.player);$('#copy').textContent='ID copied'}catch{window.prompt('Copy your ID',p.player)}}
   $('#refreshProfile').onclick=()=>view()
   $('#leave').onclick=()=>{++sequence;clearTimeout(reviewTimer);try{sessionStorage.removeItem('trialProfile')}catch{};if(location.hash)location.replace('/status/');else location.reload()}
   const pay=$('#pay')
   if(cancel)pay.textContent='Application cancelled. Do not pay.'
   else if(paid)pay.innerHTML='<h3>✓ Registration successful</h3><p>Payment approved. Wait for your invitation before booking travel.</p>'+p.schedule.map(s=>line(s.city,[s.date,s.venue].filter(Boolean).join(' · ')||'To be announced')).join('')+'<button id="print">Print confirmation</button>'
   else if(review)pay.innerHTML='<h3>Payment under review</h3>'+'<p>We will check the credit against the bank statement. Do not pay again. This page updates automatically.</p>'
   else if(p.provider==='phonepe')phonepePanel(pay,p)
   else if(p.can_submit===false)pay.innerHTML='<p>Online payments are paused. Keep your registration ID and check Payment Status later. Do not transfer money to any other account.</p>'
   else manualPanel(pay,p)
   if(paid){
    if(p.refunded>0){
     const note=p.refunded===p.received?'Payment refunded in full.':'Partially refunded · '+money(p.refunded)+' returned.'
     const heading=pay.querySelector('h3')
     if(heading)heading.textContent=note
     const description=pay.querySelector('p')
     if(description)description.textContent='Your registration status is shown separately. Contact the organiser if your trial plans have changed.'
    }
    refundPanel(pay,p)
   }
   if($('#print'))$('#print').onclick=()=>window.print()
   if(!watch)window.scrollTo(0,0)
  }catch(e){if(watch){reviewTimer=setTimeout(()=>view(null,true),10000);return}msg.textContent=e.message;msg.scrollIntoView({block:'center'})}
 }
 const identity=(name,label,value)=>'<div class="lookupIdentity"><small>Player name</small><b>'+safe(name)+'</b>'+
  (value?'<span>'+safe(label)+' · '+safe(value)+'</span>':'')+'</div>'
 const quick=$('#quickResult'),code=lookup.elements.player,submit=lookup.querySelector('button')
 let requestNo=0,resultMode=false,poll
 function clearResult(){
  ++requestNo;clearTimeout(poll);quick.hidden=true;quick.replaceChildren();msg.textContent='';submit.disabled=false
 }
 function mode(result){
  clearResult()
  resultMode=result
  $('#quickMode').setAttribute('aria-pressed',!result)
  $('#resultMode').setAttribute('aria-pressed',result)
  code.value=''
  $('#lookupTitle').innerHTML=result?'Result <em>check</em>':'Payment <em>status</em>'
  code.type=result?'tel':'text'
  code.name=result?'phone':'player'
  code.autocomplete=result?'tel-national':'off'
  code.inputMode=result?'numeric':'text'
  code.maxLength=result?10:20
  code.pattern=result?'[6-9][0-9]{9}':'(?:[Tt][Cc][Tt][Hh])?[0-9]{6}|[Tt][Cc][Tt]-[0-9A-Fa-f]{16}'
  code.placeholder=result?'10-digit mobile number':'TCTH123456 or 123456'
  code.title=result?'Enter your registered 10-digit mobile number.':'Enter a full registration ID or the six digits of your TCTH ID.'
  $('#lookupLabel').textContent=result?'Registered mobile number':'Registration ID'
  $('#lookupIntro').textContent=result?'Enter the mobile number used at registration to see your trial result.':'Enter your TCTH ID, its six digits or your original TCT- ID.'
  submit.textContent=result?'Check result →':'Check payment →'
 }
 $('#quickMode').onclick=()=>mode(false)
 $('#resultMode').onclick=()=>mode(true)
 code.oninput=clearResult
 lookup.onsubmit=e=>{
  e.preventDefault()
  clearResult()
  const player=code.value.trim().toUpperCase().replace(/^([0-9]{6})$/,'TCTH$1')
  const payload=resultMode?{phone:code.value.trim()}:{player}
  const ticket=requestNo
  submit.disabled=true
  let previous=''
  async function checkCode(){
   if(ticket!==requestNo||$('.lookup').hidden)return
   if(document.hidden){poll=setTimeout(checkCode,8000);return}
   try{
    const res=await fetch(resultMode?'/trial-result':'/payment-status',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)})
    const info=await res.json()
    if(ticket!==requestNo)return
    if(!res.ok)throw Error(info.error)
    poll=setTimeout(checkCode,8000)
    const signature=JSON.stringify(info)
    if(signature===previous)return
    previous=signature
    if(resultMode){
     quick.dataset.state='Result'
     quick.innerHTML=info.results.length?info.results.map(t=>
      identity(t.name,'Registration ending in',t.ending?'••'+t.ending:'')+
      line('Grade',t.grade)+line('Score',t.score==null?'—':t.score+' / 100')).join(''):
      '<p>No published result for this number yet. Check the registered mobile number or try again later.</p>'
    }else{
     const actions={Pending:'Waiting for confirmation from PhonePe. Do not pay again if debited.','Check required':'Contact the organiser before paying again.',Failed:'PhonePe reported a failed payment. If debited, contact the organiser before retrying.','Under review':'Your payment is being checked. Do not pay again.',Approved:'Payment approved. Your registration is confirmed.',Unpaid:'Payment pending. If debited, check the status before trying again.',Declined:'Check your bank statement before submitting another reference. Do not pay twice.'}
     const cancelled=info.registration==='Cancelled'
     quick.dataset.state=cancelled?'Cancelled':info.payment
     quick.innerHTML=identity(info.name,info.trials.includes(',')?'Trial cities':'Trial city',info.trials)+
      line(info.token_fee?'Token · '+money(info.token_fee):info.payment_plan==='full'?'Full · '+money(info.fee):'Payment status',info.payment)+line('Registration',info.registration)+verification(info)+tokenDetails(info)+'<p>'+safe(cancelled?'Registration cancelled. Do not pay.':info.refunded>0?'Refund recorded. See Receipt & refunds for details.':info.payment_plan!=='legacy'&&info.payment==='Approved'?(info.ground==='Due'?'Token approved. Pay '+money(info.fee)+' at the ground. ':'Payment complete. ')+(info.shirt==='Eligible'?'Show your TCTH ID to collect your free T-shirt.':'Free T-shirt collected.'):actions[info.payment])+'</p>'
     const refundable=info.payment==='Approved'&&info.received>0
     if(info.refund_state)quick.insertAdjacentHTML('beforeend',line('Latest refund',info.refund_state))
     if(refundable||(!cancelled&&['Unpaid','Declined','Pending','Failed'].includes(info.payment))){
      quick.insertAdjacentHTML('beforeend','<details><summary>'+(refundable?'Receipt &amp; refunds':info.payment==='Pending'?'View or resume payment':'Continue to payment')+'</summary><form id="resume"><label>Confirm your registered mobile number<input name="phone" type="tel" pattern="[6-9][0-9]{9}" maxlength="10" required></label><button>'+(refundable?'View receipt':'Open payment')+' →</button></form></details>')
      $('#resume').onsubmit=e=>{
       e.preventDefault()
       credentials={player,phone:e.target.elements.phone.value}
       clearTimeout(poll)
       location.hash='payment'
       view()
      }
     }
    }
    if(quick.hidden){quick.hidden=false;quick.scrollIntoView({block:'nearest'})}
   }catch(err){
    if(ticket===requestNo){quick.hidden=true;msg.textContent=err.message;msg.scrollIntoView({block:'nearest'})}
   }finally{if(ticket===requestNo)submit.disabled=false}
  }
  checkCode()
 }
 mode(location.hash==='#result')
 if(location.hash==='#payment'){
  try{credentials=JSON.parse(sessionStorage.getItem('trialProfile'))}catch{}
  if(credentials?.player&&credentials?.phone)view()
 }
 window.onhashchange=()=>{if(location.hash!=='#payment')location.reload()}
 window.onpageshow=e=>{if(e.persisted)location.reload()}
}

// Keep the public view in sync without discarding a registration or UTR.
async function syncPage(){
 if(document.hidden||$('.refundBox details[open]')||signup.open||$('#viewer').open||$('#resume input')?.value||$('#proof input')?.value||(!$('.lookup')?.hidden&&[...document.querySelectorAll('#lookup input')].some(el=>el.value))||$('#search')?.value)return
 try{
  const res=await fetch('/revision')
  if(res.ok&&String((await res.json()).version)!==document.body.dataset.version)location.reload()
 }catch{}
}
setInterval(syncPage,15000)
document.addEventListener('visibilitychange',syncPage)
if('BroadcastChannel' in window)new BroadcastChannel('tcth-live').onmessage=syncPage
