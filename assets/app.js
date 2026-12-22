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
 let checkoutMethod='upi',tick,uploading=false
 const hasDraft=()=>!!($('#proof [name=utr]')?.value||$('#screenshot')?.files?.length||uploading)
 function countdown(p){
  clearInterval(tick)
  if(!p.expires_at||!$('#countdown'))return
  const deadline=Date.now()+(p.expires_at-p.server_time)*1000
  function update(){
   if(!$('#countdown')){clearInterval(tick);return}
   const seconds=Math.max(0,Math.ceil((deadline-Date.now())/1000))
   $('#countdown').textContent=String(Math.floor(seconds/60)).padStart(2,'0')+':'+String(seconds%60).padStart(2,'0')
   $('#countdown').classList.toggle('ending',seconds<=60)
   if(!seconds){
    clearInterval(tick)
    if($('#paymentChoices'))$('#paymentChoices').replaceChildren()
    if($('#expired'))$('#expired').hidden=false
    if($('#phonepePay'))$('#phonepePay').hidden=true
   }
  }
  tick=setInterval(update,500)
  update()
 }
 function appLinks(uri){
  const query=uri.slice(uri.indexOf('?')+1)
  const android=/Android/i.test(navigator.userAgent)
  const ios=/iPhone|iPad|iPod/.test(navigator.userAgent)||(navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1)
  const apps=[
   ['Google Pay','G','com.google.android.apps.nbu.paisa.user','gpay://upi/pay'],
   ['PhonePe','पे','com.phonepe.app','phonepe://pay'],
   ['Paytm','pay','net.one97.paytm','paytmmp://pay']
  ]
  return apps.map(([label,mark,pkg,scheme],i)=>{
   const href=android?'intent://pay?'+query+'#Intent;scheme=upi;package='+pkg+';end':ios?scheme+'?'+query:'#paymentQR'
   return '<a class="upiApp app'+i+'" href="'+safe(href)+'"><span aria-hidden="true">'+mark+'</span>'+label+'</a>'
  }).join('')+'<a class="upiApp" href="'+safe(android||ios?uri:'#paymentQR')+'"><span aria-hidden="true">UPI</span>Other UPI</a>'
 }
 async function screenshotData(file){
  if(!file)return
  if(!['image/png','image/jpeg','image/webp'].includes(file.type)||file.size>10*1024*1024)throw Error('Select a PNG, JPG or WebP up to 10 MB.')
  const url=URL.createObjectURL(file)
  try{
   const image=new Image()
   image.src=url
   await image.decode()
   const scale=Math.min(1,1600/Math.max(image.naturalWidth,image.naturalHeight))
   const canvas=document.createElement('canvas')
   canvas.width=Math.round(image.naturalWidth*scale)
   canvas.height=Math.round(image.naturalHeight*scale)
   const context=canvas.getContext('2d')
   context.fillStyle='white';context.fillRect(0,0,canvas.width,canvas.height)
   context.drawImage(image,0,0,canvas.width,canvas.height)
   return canvas.toDataURL('image/jpeg',.9)
  }finally{URL.revokeObjectURL(url)}
 }
 function proofForm(pay,p,review=false){
  const bank=p.provider==='bank'
  const form='<form id="proof" method="post">'+(review?'':'<label>'+(bank?'Bank reference':'UPI reference (UTR)')+'<input name="utr" required autocomplete="off" '+(bank?'pattern="[a-zA-Z0-9]{8,30}" maxlength="30" placeholder="IMPS or NEFT reference"':'inputmode="numeric" pattern="[0-9]{12}" maxlength="12" placeholder="12 digits"')+'></label>')+
   '<label class="uploadButton" for="screenshot"><span aria-hidden="true">↑</span><span id="fileName">Upload screenshot'+(review?'':' · optional')+'</span></label>'+
   '<small>Payment receipt only. Hide your balance and PIN.</small><div class="uploadError" role="alert"></div><button>'+(review?'Attach screenshot':'Submit for verification')+'</button></form>'+
   '<input type="file" id="screenshot" form="proof" accept="image/png,image/jpeg,image/webp" aria-label="Payment screenshot" '+(review?'required':'')+'>'
  pay.insertAdjacentHTML('beforeend',form)
  const file=$('#screenshot'),f=$('#proof'),button=f.querySelector('button')
  const original=$('#fileName').textContent
  file.onchange=()=>{
   $('#fileName').textContent=file.files[0]?.name||original
   f.querySelector('.uploadError').textContent=''
  }
  f.onsubmit=async e=>{
   e.preventDefault()
   if(uploading)return
   uploading=button.disabled=true
   const label=button.textContent
   button.textContent='Submitting…'
   try{
    const screenshot=await screenshotData(file.files[0])
    if(!f.isConnected)return
    await view(review?null:f.elements.utr.value,false,review?'/proof':'/payment',screenshot)
   }catch(err){f.querySelector('.uploadError').textContent=err.message}
   finally{uploading=button.disabled=false;button.textContent=label}
  }
 }
 function manualPanel(pay,p){
  const bank=p.provider==='bank'
  const switcher=p.bank_available?'<div class="methodChoice"><button id="selectUPI" aria-pressed="'+!bank+'">UPI / QR</button><button id="selectBank" aria-pressed="'+bank+'">Bank transfer</button></div>':''
  const details=bank&&p.bank?'<div class="bankDetails">'+line('Account holder',p.bank.name)+line('Bank',p.bank.bank)+line('Account number',p.bank.number)+line('IFSC',p.bank.ifsc)+
    '<button class="copyPayment" id="copyAccount">Copy account number</button></div>':
    p.uri?'<div class="payGrid"><div class="scanBlock"><img id="paymentQR" class="qr" alt="Scan with your UPI app" src="data:image/png;base64,'+p.qr+'"><small id="scanHint">Scan with any UPI app</small></div>'+
    '<div class="upiBlock"><b>Pay with UPI</b><div class="upiApps">'+appLinks(p.uri)+'</div>'+
    '<div class="payee">'+safe(p.payee)+'<button title="Copy UPI ID" id="copyAccount">'+safe(p.upi)+' <span>Copy</span></button></div></div></div>':''
  pay.innerHTML=switcher+(p.payment==='Rejected'?'<p class="warn">Reference declined. Check your bank before paying again.</p>':'')+
    '<div id="paymentChoices">'+details+'</div>'+
    (p.expires_at?'<div id="expired" hidden><b>QR expired</b><p>Already paid? Submit your reference below. Do not pay twice.</p><button id="renew">Get a new QR</button></div>':!details?'<p>New payments are paused. Submit your reference if already paid.</p>':'')
  if($('#copyAccount'))$('#copyAccount').onclick=async e=>{
   const value=bank?p.bank.number:p.upi
   const button=e.currentTarget
   try{await navigator.clipboard.writeText(value);(button.querySelector('span')||button).textContent='Copied ✓'}catch{window.prompt('Copy',value)}
  }
  pay.querySelectorAll('a[href="#paymentQR"]').forEach(a=>a.onclick=e=>{
   e.preventDefault()
   $('#scanHint').textContent='Scan in '+(a.classList.contains('app0')?'Google Pay':a.classList.contains('app1')?'PhonePe':a.classList.contains('app2')?'Paytm':'your UPI app')
   $('#paymentQR').scrollIntoView({block:'nearest'})
  })
  if(p.bank_available){
   const switchTo=method=>{
    if((bank?'bank':'upi')===method||uploading)return
    if(hasDraft()&&!confirm('Clear your draft and change payment method?'))return
    checkoutMethod=method;view(null,true)
   }
   $('#selectUPI').onclick=()=>switchTo('upi')
   $('#selectBank').onclick=()=>switchTo('bank')
  }
  if($('#renew'))$('#renew').onclick=async e=>{
   if(hasDraft()){msg.textContent='Submit your reference or clear your draft first.';msg.scrollIntoView({block:'nearest'});return}
   const button=e.currentTarget
   button.disabled=true
   try{await view(null,false,'/renew')}finally{button.disabled=false}
  }
  proofForm(pay,p)
 }
 let credentials,reviewTimer,lastProfile,recipient,amount,payment_id,sequence=0
 const line=(k,v)=>'<div><small>'+safe(k)+'</small><strong>'+safe(v)+'</strong></div>'
 function tokenDetails(p){
  if(p.payment_plan==='legacy')return ''
  return line('Ground fee · '+p.ground,money(p.ground_fee))+line('Total cost',money(p.total))+
   line('Amount received',money(p.received))+line('Free T-shirt',p.shirt)
 }
 async function view(utr,watch=false,path='/profile',screenshot){
  const ticket=++sequence
  clearTimeout(reviewTimer)
  msg.textContent=''
  try{
   const resp=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...credentials,utr,screenshot,recipient,amount,payment_id,method:checkoutMethod})})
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
   const check=()=>{if(document.hidden||hasDraft())reviewTimer=setTimeout(check,3000);else view(null,true)}
   reviewTimer=setTimeout(check,3000)
   const signature=JSON.stringify({...p,server_time:undefined})
   if(watch&&(lastProfile===signature||(hasDraft()&&p.payment_id===payment_id&&p.expires_at)))return
   lastProfile=signature;recipient=p.upi;amount=p.online;payment_id=p.payment_id
   $('.lookup').hidden=true;holder.hidden=false
   const paid=p.payment==='Verified',review=p.payment==='Under review',cancel=p.status==='Cancelled'
   clearInterval(tick)
   const kind=p.token_fee?'Trial token':'Trial fee'
   const timer=p.expires_at?'<span class="timer" title="Payment time remaining"><span aria-hidden="true">◷</span> <b id="countdown">05:00</b></span>':''
   holder.innerHTML='<section class="checkout"><div class="bill youpiReceipt"><div><small>'+kind+'</small><h1>'+money(p.online)+'</h1></div>'+timer+
    '<div class="payer"><b>'+safe(p.name)+'</b><button id="copy" title="Copy registration ID">'+safe(p.player)+' <span>Copy</span></button></div></div>'+
    '<div class="checkoutBody"><div class="trialLine">'+safe(p.role)+' · '+safe(p.trials)+(p.ground==='Due'?' · '+money(p.fee)+' due at ground':'')+'</div>'+
    '<div id="pay"></div><details class="orderDetails"><summary>Registration details</summary>'+
    line('Registration',cancel?'Cancelled':paid?'Confirmed':'Pending')+line('Payment',paid?'Approved':p.payment==='Rejected'?'Declined':p.payment)+verification(p)+tokenDetails(p)+
    (p.payment_id?'<div class="orderNumber"><small>Payment ID</small><strong>'+safe(p.payment_id)+'</strong></div>':'')+
    '</details><div class="panelActions"><button id="leave">← Back to status</button><button id="refreshProfile">Refresh ↻</button></div></div></section>'
   $('#copy').onclick=async()=>{try{await navigator.clipboard.writeText(p.player);$('#copy span').textContent='Copied ✓'}catch{window.prompt('Copy your ID',p.player)}}
   $('#refreshProfile').onclick=()=>{if(!hasDraft()||confirm('Clear your draft and refresh?'))view()}
   $('#leave').onclick=()=>{++sequence;clearTimeout(reviewTimer);try{sessionStorage.removeItem('trialProfile')}catch{};if(location.hash)location.replace('/status/');else location.reload()}
   const pay=$('#pay')
   if(cancel)pay.innerHTML='<p>Application cancelled. Do not pay.</p>'+(paid?'<button id="print">Download Receipt</button>':'')
   else if(paid)pay.innerHTML='<h3>✓ Registration successful</h3><p>Payment approved. Wait for your invitation before booking travel.</p>'+p.schedule.map(s=>line(s.city,[s.date,s.venue].filter(Boolean).join(' · ')||'To be announced')).join('')+'<button id="print">Download Receipt</button>'
   else if(review){
    pay.innerHTML='<h3>Payment under review</h3><p>Do not pay again. Your status will update here.</p>'
    if(p.has_proof)pay.insertAdjacentHTML('beforeend','<p>✓ Screenshot attached</p>')
    else if(p.payment_id)proofForm(pay,p,true)
   }
   else if(p.provider==='phonepe')phonepePanel(pay,p)
   else if(p.can_submit===false)pay.innerHTML='<p>Online payments are paused. Keep your registration ID and check Payment Status later. Do not transfer money to any other account.</p>'
   else manualPanel(pay,p)
   countdown(p)
   if($('#print'))$('#print').onclick=async e=>{
    const button=e.currentTarget
    button.disabled=true
    button.textContent='Preparing PDF…'
    try{
     const res=await fetch('/receipt',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(credentials)})
     if(!res.ok)throw Error((await res.json()).error)
     if(res.headers.get('Content-Type')!=='application/pdf')throw Error('Receipt unavailable. Please retry.')
     const link=document.createElement('a')
     link.href=URL.createObjectURL(await res.blob())
     link.download=p.player+'-receipt.pdf'
     document.body.append(link)
     link.click()
     link.remove()
     setTimeout(()=>URL.revokeObjectURL(link.href),60000)
    }catch(err){msg.textContent=err.message;msg.scrollIntoView({block:'center'})}
    finally{button.disabled=false;button.textContent='Download Receipt'}
   }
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
      line(info.token_fee?'Token · '+money(info.token_fee):info.payment_plan==='full'?'Full · '+money(info.fee):'Payment status',info.payment)+line('Registration',info.registration)+verification(info)+tokenDetails(info)+'<p>'+safe(cancelled?'Registration cancelled. Do not pay.':info.payment_plan!=='legacy'&&info.payment==='Approved'?(info.ground==='Due'?'Token approved. Pay '+money(info.fee)+' at the ground. ':'Payment complete. ')+(info.shirt==='Eligible'?'Show your TCTH ID to collect your free T-shirt.':'Free T-shirt collected.'):actions[info.payment])+'</p>'
     const receipt=info.payment==='Approved'
     if(receipt||(!cancelled&&['Unpaid','Declined','Pending','Failed'].includes(info.payment))){
      quick.insertAdjacentHTML('beforeend','<details><summary>'+(receipt?'View receipt':info.payment==='Pending'?'View or resume payment':'Continue to payment')+'</summary><form id="resume"><label>Confirm your registered mobile number<input name="phone" type="tel" pattern="[6-9][0-9]{9}" maxlength="10" required></label><button>'+(receipt?'View receipt':'Open payment')+' →</button></form></details>')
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
 if(document.hidden||$('#aiPanel')?.hidden===false||$('#waPanel')?.hidden===false||$('#screenshot')?.files?.length||signup.open||$('#viewer').open||$('#resume input')?.value||$('#proof input')?.value||(!$('.lookup')?.hidden&&[...document.querySelectorAll('#lookup input')].some(el=>el.value))||$('#search')?.value)return
 try{
  const res=await fetch('/revision')
  if(res.ok&&String((await res.json()).version)!==document.body.dataset.version)location.reload()
 }catch{}
}
setInterval(syncPage,15000)
document.addEventListener('visibilitychange',syncPage)
if('BroadcastChannel' in window)new BroadcastChannel('tcth-live').onmessage=syncPage

if($('#waToggle')){
 const toggleChat=$('#waToggle'),panel=$('#waPanel'),message=$('#waText'),chat=$('#waChat')
 const destination=chat.href
 function openChat(open){
  panel.hidden=!open
  toggleChat.setAttribute('aria-expanded',String(open))
  if(open)$('#waClose').focus({preventScroll:true})
  else toggleChat.focus({preventScroll:true})
 }
 toggleChat.onclick=()=>openChat(panel.hidden)
 $('#waClose').onclick=()=>openChat(false)
 document.addEventListener('keydown',e=>{if(!panel.hidden&&e.key==='Escape')openChat(false)})
 document.addEventListener('click',e=>{if(!panel.hidden&&!e.target.closest('.waSupport'))openChat(false)})
 const answers=[
  ['Choose a trial city and playing role, then use Register Now.','See trial cities','/trials/'],
  ['Enter your registration ID to check payment. After approval, confirm your mobile number to download the receipt.','Check payment','/status/'],
  ['Use your registered mobile number to see published trial results.','Check results','/status/#result']
 ]
 let draft=''
 $('.waTopics').querySelectorAll('button').forEach((button,i)=>button.onclick=()=>{
  const [text,label,url]=answers[i],link=document.createElement('a')
  link.href=url
  link.textContent=label+' →'
  $('#waAnswer').replaceChildren(text+' ',link)
  $('#waAnswer').hidden=false
  if(!message.value.trim()||message.value===draft){
   draft='Hi TCTH, I need help with '+button.textContent.toLowerCase()+'.'
   message.value=draft
  }
  message.oninput()
 })
 message.oninput=()=>{chat.href=destination+'?text='+encodeURIComponent(message.value.trim()||'Hi TCTH, I have a question about cricket trials.')}
 message.oninput()
}
