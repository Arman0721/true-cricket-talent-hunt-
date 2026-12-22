// Train a small nearest-neighbour intent classifier in the player's browser.
// Fit TF–IDF to labelled questions and current public FAQ and guide headings.
// No chat text, credentials or payment details are sent to a model provider.
;(()=>{
const find=s=>document.querySelector(s)
const toggle=find('#aiToggle'),panel=find('#aiPanel'),thread=find('#aiThread'),log=find('#aiLog')
const actions=find('#aiAction'),tools=find('#aiTools'),ask=find('#aiAsk'),field=ask.elements.question
const examples={
 about:'tell me about yourself|what is TCTH|who are you|true cricket talent hunt|tell me about cricket trials|information about trial|TCTH kya hai|more information|more inquiry|details about cricket trial|आप कौन हैं|टीसीटीएच क्या है|जानकारी चाहिए',
 hello:'hi|hello|hello there|hey|help|good morning|namaste|नमस्ते|हेलो|कैसे हो|how are you|hi bhai|hey bro',
 thanks:'thanks|thank you|ok|okay|dhanyavad|धन्यवाद|shukriya|शुक्रिया',
 register:'register|register me|registration|how to register|start new registration|sign up|apply|book a slot|enrol me|trial registration|new player|application form|create my account|registration karna hai|mujhe trial dena hai|mera registration kar do|form bharna hai|join trial|enroll|trial booking|admission|मेरा रजिस्ट्रेशन कर दो|फॉर्म भरना है|ट्रायल देना है|पंजीकरण|रजिस्ट्रेशन',
 fees:'fee|fees|registration fees|how much do trials cost|trial price|amount|full payment|ground fee|half payment|token payment|partial payment|kitna paisa lagega|fees kya hai|kitne paise|charges|payment options|199|999|1199|फीस|फ़ीस|कितने पैसे|कितना खर्चा|टोकन|पैसे कितने लगेंगे|रुपये',
 city:'city|cities|trial cities|nearest trials|trial location|where are trials|state|venue|selection venue|trial date|date and time|upcoming trials|trial kab hai|trial kahan hoga|kab|kaha|schedule|stadium|address|next trial|ground address|ट्रायल कब है|शहर|तारीख|कहाँ|कहां|कब होगा|मैदान|ट्रायल सिटी|लोकेशन|डेट',
 age:'age|age limit|eligibility|minimum age|maximum age|who can apply|can my child register|under 14|can I play|eligible|guardian|age kitni honi chahiye|umar|umra|saal|years old|12 years|कितनी उम्र|आयु सीमा|साल|उम्र|पात्रता|कौन खेल सकता है',
 status:'status|payment status|check payment|registration status|my application status|check my id|confirmation|confirmed or not|pending|approved|declined|already paid|payment ho gaya|i have paid|paisa kat gaya|पेमेंट स्टेटस|पैसे कट गए|भुगतान की स्थिति|रजिस्ट्रेशन स्टेटस|पेमेंट कर दिया|स्टेटस',
 pay:'how to pay|payment|upi|qr code|payment gateway|pay online|transfer money|screenshot|upload proof|utr|transaction number|payment kaise kare|पेमेंट कैसे करें|भुगतान|स्क्रीनशॉट|क्यूआर|यूपीआई',
 result:'results|result|check my result|score|grade|marks|trial results|mera result batao|result kab aayega|selected or not|रिजल्ट|ग्रेड|परिणाम|रिज़ल्ट|नतीजा',
 receipt:'payment receipt|receipt|download pdf|download confirmation|print receipt|invoice|download slip|रसीद|डाउनलोड|स्लिप|रिसीप्ट',
 kit:'what to bring|documents|document needed|age proof|identity card|adhar card|id proof|kit|cricket bat|dress code|kya lana hai|क्या लाना है|दस्तावेज|किट|डॉक्यूमेंट',
 selection:'selection|how do trials work|procedure|process|trial format|selection kaise hoga|next round|shortlist|selected|camp|team selection|चयन प्रक्रिया|सिलेक्शन|ट्रायल कैसे होगा',
 support:'contact|whatsapp|helpline|talk to human|customer support|phone number|lost registration id|forgot my id|change name|wrong details|correction|edit registration|modify city|number chahiye|number bhul gaya|संपर्क|हेल्पलाइन|बात करनी है|नंबर बदलना|आईडी भूल गया',
 shirt:'t shirt|tshirt|jersey|free shirt|टीशर्ट|टी शर्ट|जर्सी',
 refund:'cancel|cancellation|refund|money back|return payment|double payment|रिफंड|रिफ़ंड|पैसे वापस|कैंसल'
}
const normal=s=>s.normalize('NFKC').toLowerCase().replace(/[^\p{L}\p{M}\d]+/gu,' ').trim()
const stop=new Set('can you me my please tell i about is it do what how a the to in on for of sir bhai ka ki ke hai hain kya mujhe ko batao mujko meri मेरा मुझे मेरी की का यह है में और'.split(' '))
function features(q){
 const grams=new Map()
 const terms=normal(q).split(' ').filter(t=>t&&!stop.has(t))
 for(const word of terms){
  grams.set('='+word,1.8)
  const t='_'+word+'_'
  for(let i=0;i<=t.length-3;i++)grams.set(t.slice(i,i+3),.85)
 }
 return grams
}
function fit(site){
 const rows=[],df=new Map()
 function learn(intent,q,detail){
  const x=features(q)
  if(!x.size)return
  for(const k of x.keys())df.set(k,(df.get(k)||0)+1)
  rows.push({intent,x,detail})
 }
 for(const [intent,list] of Object.entries(examples))for(const q of list.split('|'))learn(intent,q)
 for(const [q,a] of site.faqs)learn('faq',q,[a,'/faq/'])
 for(const [q,a,path] of site.guidance)learn('guide',q,[a,path])
 function weigh(x){
  let sum=0
  for(const [k,v] of x){
   const w=v*(1+Math.log((rows.length+1)/(1+(df.get(k)||0))))
   x.set(k,w);sum+=w*w
  }
  for(const [k,v] of x)x.set(k,v/Math.sqrt(sum))
 }
 for(const row of rows)weigh(row.x)
 return q=>{
  const x=features(q)
  weigh(x)
  const scores=rows.map(({intent,detail,x:sample})=>{
   let score=0
   for(const [k,w] of sample)score+=w*(x.get(k)||0)
   return {intent,score,detail}
  }).sort((a,b)=>b.score-a.score)
  const votes=new Map()
  for(const row of scores.slice(0,5)){
   const key=row.detail||row.intent
   const v=votes.get(key)||{...row,total:0}
   v.total+=row.score**3
   votes.set(key,v)
  }
  const best=[...votes.values()].sort((a,b)=>b.total-a.total)[0]
  return best.score>=(best.detail ? .58 : .35)?best:{intent:'unknown'}
 }
}
const cityAliases={'पटना':'Patna','इंदौर':'Indore','जयपुर':'Jaipur','आगरा':'Agra','लखनऊ':'Lucknow','ग्वालियर':'Gwalior','रुड़की':'Roorkee','रूड़की':'Roorkee','दिल्ली':'Delhi','मुंबई':'Mumbai','कोलकाता':'Kolkata','मेरठ':'Meerut','कानपुर':'Kanpur','भोपाल':'Bhopal','वाराणसी':'Varanasi','नोएडा':'Noida','चंडीगढ़':'Chandigarh','पुणे':'Pune','बरेली':'Bareilly','गोरखपुर':'Gorakhpur'}
const aliases={
 'Bowler':['bowling','baller','blower','बॉलर','गेंदबाज','गेंदबाज़'],
 'Batsman':['batter','batting','batsmen','bats man','बल्लेबाज','बल्लेबाज़','बैट्समैन'],
 'Wicketkeeper-Batsman':['wicket keeper batsman','wk batsman','wicketkeeper','wicket keeper','wk','keeper','विकेटकीपर','कीपर'],
 'All-rounder':['allrounder','all round','ऑलराउंडर','ऑल राउंडर']
}
let site,classify,city='',role='',hindi=false,loading=false,saving=false,turn=0,registered=false
const say=(en,hi)=>hindi?hi:en
const el=(tag,text,cls)=>{
 const node=document.createElement(tag)
 if(text)node.textContent=text
 if(cls)node.className=cls
 return node
}
function scroll(){thread.scrollTop=thread.scrollHeight}
function bubble(text,mine=false){
 log.append(el('div',text,'aiBubble'+(mine?' mine':'')))
 if(log.children.length>40)log.firstChild.remove()
 scroll()
}
function button(label,run,parent=actions,main=false){
 const b=el('button',label,main?'main':'')
 b.type='button';b.onclick=run;parent.append(b)
 return b
}
function link(label,path,parent=actions){
 const a=el('a',label)
 a.href=path;parent.append(a)
 return a
}
function human(){
 if(find('#waToggle'))button('WhatsApp',()=>{open(false);setTimeout(()=>find('#waToggle').click(),0)})
 else link('Player support','/guide/')
}
function open(state){
 if(state&&find('#waPanel')?.hidden===false)find('#waClose')?.click()
 toggle.setAttribute('aria-expanded',String(state))
 panel.hidden=!state
 if(state){
  if(!site&&!loading)load()
  else scroll()
  find('#aiClose').focus({preventScroll:true})
 }else toggle.focus({preventScroll:true})
}
toggle.onclick=()=>open(panel.hidden)
find('#aiClose').onclick=()=>open(false)
find('#waToggle')?.addEventListener('click',()=>{if(!panel.hidden)open(false)})
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!panel.hidden)open(false)})
document.addEventListener('click',e=>{if(!panel.hidden&&!e.composedPath().includes(panel)&&!e.composedPath().includes(toggle))open(false)})
const cash=n=>'₹'+n.toLocaleString('en-IN')
function clear(){
 ++turn
 tools.hidden=false
 actions.replaceChildren()
}
function choices(){
 if(!registered&&site.registration)button(say('Register now','रजिस्टर करें'),()=>answer('register'),actions,true)
 for(const [id,en,hi] of [['fees','Fees','फीस'],['city','Trial dates','ट्रायल तारीख'],['status','Payment status','पेमेंट स्टेटस'],['result','Results','रिजल्ट']])
  button(say(en,hi),()=>answer(id))
 human();scroll()
}
async function load(){
 loading=true
 tools.hidden=true
 log.replaceChildren()
 bubble('Loading trial information…')
 try{
  const r=await fetch('/assistant',{cache:'no-store',signal:AbortSignal.timeout(12000)})
  if(!r.ok)throw Error()
  site=await r.json()
  classify=fit(site)
  city=Object.hasOwn(site.trials,document.body.dataset.city)?document.body.dataset.city:''
  role='';hindi=false;registered=false
  clear();log.replaceChildren()
  bubble('Hi! I can register you for a cricket trial, explain fees or check your status. What would you like to do?\n\nआप हिंदी में भी पूछ सकते हैं।')
  choices()
 }catch{
  site=null;log.replaceChildren();actions.replaceChildren()
  bubble('Unable to load current trial information.')
  button('Retry',load);human()
 }finally{loading=false}
}
find('#aiReset').onclick=()=>{
 if(!loading&&!saving&&confirm('Clear this conversation and start again?')){clear();load()}
}
function match(text,items){
 for(const [label,words] of items)for(const word of [label,...words]){
  const token=' '+normal(word)+' '
  if((' '+text+' ').includes(token))return [label,(' '+text+' ').replace(token,' ').trim()]
 }
 return ['',text]
}
function classifyMessage(message){
 let q=normal(message)
 if(/[\u0900-\u097f]/.test(q))hindi=true
 else if(/[a-z]/.test(q))hindi=false
 const [place,rest]=match(q,Object.keys(site.trials).map(k=>[k,Object.keys(cityAliases).filter(c=>cityAliases[c]===k)]))
 const [type,query]=match(rest,Object.keys(site.fees).sort((a,b)=>b.length-a.length).map(k=>[k,aliases[k]||[]]))
 if(place)city=place
 if(type)role=type
 if(/(?:otp|pin|password|admin|पासवर्ड|ओटीपी)/i.test(q))return {intent:'safety'}
 if(/(?:wrong details|change (?:my )?(?:trial|city|name|role|number)|edit registration|बदलना|गलत जानकारी)/.test(q))return {intent:'support'}
 if(/(?:\b(?:i am|im|aged?|under|my son is|my daughter is) \d{1,2}\b|[0-9०-९]+ (?:वर्ष|साल|years|saal)|उम्र)/.test(q))return {intent:'age'}
 if(/(?:registration open|trials open|registration chalu|रजिस्ट्रेशन खुला)/.test(q))return {intent:'open'}
 if(/(?:lost|forgot|missing|bhul|भूल|खो गई)/.test(q)&&/(?:id|code|number|आईडी)/.test(q))return {intent:'support'}
 if(/(?:refund|रिफंड|रिफ़ंड|पैसे वापस)/.test(q))return {intent:'refund'}
 if(/(?:receipt|invoice|रसीद|download pdf)/.test(q))return {intent:'receipt'}
 if(/(?:status|स्टेटस|already paid|पैसे कट|payment pending|payment done|registration hua|रजिस्ट्रेशन हुआ|payment nhi hua|पैसे जमा)/.test(q))return {intent:'status'}
 if(/(?:results?|रिजल्ट|रिज़ल्ट|परिणाम)/.test(q))return {intent:'result'}
 if(/(?:fees?|cost|charges?|price|फीस|फ़ीस|खर्च|token|टोकन|kitna paisa)/.test(q))return {intent:'fees'}
 if(/^(?:(?:trial|new|player|cricket) )?(?:registration|register|पंजीकरण|रजिस्ट्रेशन)$/.test(query))return {intent:'register'}
 if(/(?:register me|register now|apply now|start registration|registration kar|registration kr|form bhar|join now|रजिस्टर कर|रजिस्ट्रेशन कर|पंजीकरण कर|फॉर्म भर)/.test(q))return {intent:'register'}
 const prediction=classify(query)
 if(prediction.intent==='unknown'&&type)return {intent:'fees'}
 if(prediction.intent==='unknown'&&place)return {intent:'city'}
 return prediction
}
ask.onsubmit=e=>{
 e.preventDefault()
 const q=field.value.trim()
 if(!q||!site||tools.hidden)return
 field.value=''
 if(/\d{6,}|@|(?:\bpin\b|\botp\b|password|ओटीपी|पासवर्ड)/i.test(q)){answer('safety');return}
 bubble(q,true)
 const {intent,detail}=classifyMessage(q)
 answer(intent,detail)
}
function answer(intent,detail){
 clear()
 const apply=()=>{if(!registered&&site.registration)button(say('Start registration','रजिस्टर करें'),()=>answer('register'),actions,true)}
 switch(intent){
 case 'open':bubble(site.registration?say('Registration is open. Choose a city and role to start.','रजिस्ट्रेशन खुला है। शहर और रोल चुनें।'):say('Registration is currently closed.','अभी रजिस्ट्रेशन बंद है।'))
  apply();link('City trials','/trials/');break
 case 'about':bubble(say('True Cricket Talent Hunt runs cricket trials for players aged 12 and above. I can register you, compare fees, find a trial city, or check payment status and published grades.','True Cricket Talent Hunt में 12 साल और उससे अधिक उम्र के खिलाड़ी ट्रायल दे सकते हैं। मैं रजिस्ट्रेशन, फीस, ट्रायल शहर, पेमेंट स्टेटस और रिजल्ट में मदद कर सकता हूँ।'))
  choices();link('About TCTH','/about/');break
 case 'register':
  if(!site.registration){bubble(say('Registration is currently closed.','अभी रजिस्ट्रेशन बंद है।'));human();break}
  if(registered){bubble(say('Your application was saved. Open Payment Status to continue.','आपकी एंट्री सेव हो गई है। पेमेंट स्टेटस खोलें।'));link('Payment status','/status/');break}
  return registration()
 case 'status':case 'result':return lookup(intent==='result')
 case 'fees':{
  const fees=(role?[[role,site.fees[role]]]:Object.entries(site.fees)).map(([r,v])=>r+'  ·  '+cash(v)).join('\n')
  const token=cash(site.token)
  const example=role&&site.fees[role]?'\n'+token+' + '+cash(site.fees[role])+' = '+cash(site.token+site.fees[role]):''
  bubble(fees+(role&&!site.fees[role]?'':say('\n\nPay in full online or pay an extra '+token+' token now and the full role fee at the ground. Both include a free T-shirt after approval.','\n\nपूरी फीस ऑनलाइन दें या अभी अलग से '+token+' टोकन और ग्राउंड पर पूरी रोल फीस दें। मंज़ूरी के बाद दोनों में टी-शर्ट फ्री है।')+example))
  apply()
  if(role)button('All fees',()=>{role='';answer('fees')})
  break
 }
 case 'city':{
  if(city){
   const t=site.trials[city]
   bubble(city+' · '+t.state+'\n'+(t.date||say('Date to be announced','तारीख की घोषणा बाकी है'))+'\n'+(t.venue||say('Venue to be announced','मैदान की घोषणा बाकी है'))+say('\nWait for your invitation before travelling.','\nयात्रा से पहले निमंत्रण का इंतज़ार करें।'))
   apply();button('Other cities',()=>{city='';answer('city')})
  }else{
   bubble(say('Select a trial city to see its latest date and venue.','तारीख और मैदान देखने के लिए शहर चुनें।'))
   const select=selectBox('Trial city',Object.keys(site.trials),'')
   select.onchange=()=>{if(select.value){city=select.value;answer('city')}}
   actions.append(select)
  }
  link('City trials','/trials/');break
 }
 case 'age':bubble(say('Players must be 12 or older. A parent or legal guardian must register and pay for anyone under 18.','खिलाड़ी की उम्र कम से कम 12 साल होनी चाहिए। 18 से कम उम्र के खिलाड़ियों का फॉर्म और पेमेंट अभिभावक करें।'))
  apply();link('Eligibility','/who-can-register/');break
 case 'receipt':bubble(say('Open Payment Status and enter your TCTH ID. Once approved, choose View receipt, confirm your registered mobile number and tap Download Receipt.','पेमेंट स्टेटस में TCTH ID डालें। मंज़ूरी के बाद View receipt चुनें, रजिस्टर्ड मोबाइल नंबर डालें और Download Receipt दबाएँ।'))
  link('Payment status','/status/');break
 case 'pay':bubble(!site.checkout?say('Online payments are paused. Keep your ID and check back later.','ऑनलाइन पेमेंट अभी बंद है। अपनी ID सुरक्षित रखें।'):site.provider==='phonepe'?say('Pay through the official PhonePe checkout. Wait for server confirmation.','PhonePe चेकआउट से पेमेंट करें और कन्फर्मेशन का इंतज़ार करें।'):say('Pay on the checkout page. For UPI, send your 12-digit UTR there. You can attach a screenshot. Wait for admin review and avoid paying twice.','चेकआउट पेज पर पेमेंट करें। UPI का 12 अंकों का UTR वहीं डालें। स्क्रीनशॉट भी लगा सकते हैं। मंज़ूरी का इंतज़ार करें, दोबारा पेमेंट न करें।'))
  link('Continue payment','/status/');apply();break
 case 'selection':bubble(say('Selectors assess batting, bowling, fielding, fitness and match decisions. Shortlisted players may be invited to state matches or a camp. Payment does not guarantee selection.','ट्रायल में बल्लेबाज़ी, गेंदबाज़ी, फील्डिंग, फिटनेस और फैसले देखे जाते हैं। शॉर्टलिस्ट खिलाड़ियों को मैच या कैंप का निमंत्रण मिल सकता है। चयन की गारंटी नहीं है।'))
  link('Selection process','/selection/');apply();break
 case 'kit':bubble(say('Bring photo ID, age proof, registration ID, receipt, cricket kit, protective gear, shoes and water. Check the invitation for extra requirements.','फोटो ID, जन्मतिथि का प्रमाण, रजिस्ट्रेशन ID, रसीद, क्रिकेट किट, सुरक्षा उपकरण, जूते और पानी लाएँ। निमंत्रण में बाकी निर्देश देखें।'))
  link('Documents','/mandatory-documents/');break
 case 'refund':bubble(say('The organiser reviews refund requests individually. Keep the payment date, amount and reference ready.','आयोजक हर रिफंड अनुरोध की अलग समीक्षा करते हैं। तारीख, रकम और रेफ़रेंस अपने पास रखें।'))
  human();link('Refund policy','/refund-policy/');break
 case 'shirt':bubble(say('Both payment plans include a free T-shirt at the ground after approval. Show your registration ID.','दोनों पेमेंट विकल्पों में मंज़ूरी के बाद ग्राउंड पर टी-शर्ट फ्री है। अपनी ID दिखाएँ।'));apply();break
 case 'support':bubble(say('For corrections or a missing ID, contact the team. Please avoid creating a second registration.','सुधार या गुम ID के लिए टीम से बात करें। दोबारा रजिस्ट्रेशन न करें।'));human();break
 case 'guide':case 'faq':bubble(detail[0]);link('Read more',detail[1]);break
 case 'hello':case 'thanks':bubble(say('How can I help with your trial?','आपको ट्रायल के बारे में क्या जानना है?'));choices();break
 case 'safety':bubble(say('Use the dedicated forms for registration or status. Never share OTPs, passwords or PINs.','रजिस्ट्रेशन या स्टेटस के लिए नीचे दिए विकल्प इस्तेमाल करें। OTP, पासवर्ड या PIN शेयर न करें।'));choices();break
 default:bubble(say('I couldn’t match that question. Ask about fees, age, venues or selection, or contact the team.','सवाल समझ नहीं आया। फीस, उम्र, शहर या चयन के बारे में पूछें या टीम से संपर्क करें।'));choices()
 }
 scroll()
}
function input(name,label,type='text',max=80){
 const i=el('input')
 i.type=type;i.name=name;i.placeholder=label;i.maxLength=max;i.required=true
 return i
}
function selectBox(label,values,current){
 const select=el('select')
 select.required=true;select.setAttribute('aria-label',label)
 select.add(new Option(label,''))
 values.forEach(v=>select.add(new Option(v,v)))
 select.value=current||''
 return select
}
function addField(f,label,item){
 const wrap=el('label',label)
 wrap.append(item);f.append(wrap)
 return item
}
function card(title){
 tools.hidden=true
 const f=el('form')
 f.append(el('strong',title));actions.replaceChildren(f)
 return f
}
function footer(f,label,submit,back){
 const row=el('div','','aiRow'),issue=el('div','','aiIssue')
 issue.setAttribute('role','alert')
 const cancel=button(back?'Back':'Cancel',back||(()=>{clear();choices()}),row)
 const send=el('button',label,'main')
 send.type='submit';row.append(send);f.append(issue,row)
 f.onsubmit=async e=>{
  e.preventDefault()
  if(send.disabled)return
  send.disabled=cancel.disabled=true
  issue.textContent=''
  try{await submit()}catch(error){issue.textContent=error.message;scroll()}
  finally{send.disabled=cancel.disabled=false}
 }
 scroll()
}
async function post(path,body){
 const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),signal:AbortSignal.timeout(18000)})
 const data=await r.json()
 if(!r.ok)throw Error(data.error||'Please try again.')
 return data
}
function lookup(result){
 const f=card(result?say('Check result','रिजल्ट देखें'):say('Check payment status','पेमेंट स्टेटस देखें'))
 const id=addField(f,result?'Registered mobile number':'Registration ID',input('identifier',result?'10 digits':'TCTH123456',result?'tel':'text',result?10:20))
 if(result)id.pattern='[6-9][0-9]{9}'
 const ticket=turn
 footer(f,'Check',async()=>{
  const v=id.value.trim()
  const data=await post(result?'/trial-result':'/payment-status',result?{phone:v}:{player:v})
  if(turn!==ticket)return
  clear()
  if(result)bubble(data.results.map(r=>[r.name,r.ending?'ID ending '+r.ending:'',r.grade,r.score==null?'':r.score+' / 100'].filter(Boolean).join(' · ')).join('\n')||say('No published results yet for this number.','इस नंबर के लिए अभी रिजल्ट उपलब्ध नहीं है।'))
  else{
   bubble(data.name+' · '+data.trials+'\nPayment · '+data.payment+'\nRegistration · '+data.registration+'\nReceived · '+cash(data.received)+(data.ground==='Due'?'\nAt ground · '+cash(data.ground_fee):''))
   link(data.payment==='Approved'?'Open receipt':'Payment details','/status/')
  }
  button('Clear chat',()=>{clear();load()})
  scroll()
 })
}
function registration(){
 const data={trials:[city],role,payment_plan:'full',request_key:newRequestKey()}
 function trial(){
  const f=card(say('1 of 3 · Choose your trial','1 / 3 · ट्रायल चुनें'))
  const group=el('div','','aiCities')
  const add=button('+ Add another city',()=>addPlace(''),group)
  function addPlace(v){
   const row=el('div'),s=selectBox('Trial city',Object.keys(site.trials),v)
   s.name='trial'
   row.append(s)
   if(group.children.length>1)button('Remove',()=>{row.remove();add.hidden=false},row)
   group.insertBefore(row,add)
   add.hidden=group.children.length>Object.keys(site.trials).length
  }
  data.trials.forEach(addPlace)
  f.append(group)
  const roleSelect=addField(f,'Playing role',selectBox('Choose role',Object.keys(site.fees),data.role))
  roleSelect.name='role'
  const plan=addField(f,'Payment option',selectBox('Select payment',[],null))
  plan.name='plan'
  plan.replaceChildren(new Option('Full payment','full'),new Option(cash(site.token)+' token now','partial'))
  plan.value=data.payment_plan
  const summary=el('div','','aiSummary')
  function calculate(){
   const fee=site.fees[roleSelect.value]
   if(!fee)plan.value='full'
   plan.options[1].disabled=!fee
   summary.hidden=typeof fee!=='number'
   if(!summary.hidden){
    const partial=plan.value==='partial'
    summary.textContent='Now '+cash(partial?site.token:fee)+'  ·  Ground '+cash(partial?fee:0)+'\nTotal '+cash(fee+(partial?site.token:0))+(partial?' · Token is extra':'')+'\nFree T-shirt after payment approval.'
   }
  }
  calculate()
  roleSelect.onchange=plan.onchange=calculate
  f.append(summary)
  footer(f,'Next',()=>{
   const trials=new FormData(f).getAll('trial')
   if(new Set(trials).size!==trials.length)throw Error('Choose different trial cities.')
   Object.assign(data,{trials,role:roleSelect.value,payment_plan:plan.value,fee:site.fees[roleSelect.value]})
   contact()
  })
 }
 function contact(){
  const f=card(say('2 of 3 · Player details','2 / 3 · खिलाड़ी की जानकारी'))
  const name=addField(f,'Player name',input('name','Full name'))
  name.value=data.name||'';name.minLength=2;name.autocomplete='name'
  const phone=addField(f,'Mobile number (+91)',input('phone','10 digits','tel',10))
  phone.value=data.phone||'';phone.pattern='[6-9][0-9]{9}';phone.autocomplete='tel-national'
  const email=addField(f,'Email (optional)',input('email','you@example.com','email',160))
  email.required=false;email.value=data.email||'';email.autocomplete='email'
  const state=addField(f,'State / UT',selectBox('Choose state',site.states,data.state))
  state.name='state'
  function remember(){Object.assign(data,{name:name.value.trim(),phone:phone.value.trim(),email:email.value.trim(),state:state.value})}
  footer(f,'Review',()=>{remember();if(data.name.length<2)throw Error('Enter your full name.');review()},()=>{remember();trial()})
 }
 function review(){
  const f=card(say('3 of 3 · Review registration','3 / 3 · जानकारी जाँचें'))
  const partial=data.payment_plan==='partial'
  f.append(el('div',[data.name,data.phone,data.email,data.state,data.trials.join(', ')+' · '+data.role].filter(Boolean).join('\n'),'aiSummary'))
  f.append(el('strong','Now '+cash(partial?site.token:data.fee)+' · Ground '+cash(partial?data.fee:0)+'\nTotal '+cash(data.fee+(partial?site.token:0))))
  if(!site.checkout&&data.fee)f.append(el('small','Payments are paused. Keep your ID to pay later.'))
  const legal=el('div',say('Players must be 12+. A parent or guardian must complete this for under-18s. Confirmation follows payment approval. ','उम्र 12+ होनी चाहिए। 18 से कम उम्र में अभिभावक फॉर्म भरें। भुगतान की मंज़ूरी के बाद रजिस्ट्रेशन कन्फर्म होगा। '),'aiLegal')
  for(const [label,path] of [['Terms','/terms-and-conditions/'],['Privacy','/privacy/'],['Refund policy','/refund-policy/']]){
   link(label,path,legal).target='_blank';legal.append('  ')
  }
  f.append(legal)
  footer(f,say('Confirm registration','रजिस्ट्रेशन करें'),async()=>{
   saving=true
   try{
    const result=await post('/register',data)
    registered=true
    clear()
    log.replaceChildren()
    const id=result.player
    bubble(say('Application saved. Your registration ID is ','फॉर्म सेव हुआ। आपकी रजिस्ट्रेशन ID है ')+id+
      (data.fee?say('\nPayment approval is required to confirm registration.','\nरजिस्ट्रेशन कन्फर्म होने के लिए पेमेंट मंज़ूर होना ज़रूरी है।'):''))
    const checkout=()=>{
     try{sessionStorage.setItem('trialProfile',JSON.stringify({player:id,phone:data.phone}))}
     catch{location.assign('/status/');return}
     if(find('#lookup')){history.replaceState(null,'','/status/#payment');location.reload()}
     else location.assign('/status/#payment')
    }
    button(site.checkout&&data.fee?'Continue to pay '+cash(partial?site.token:data.fee):'Open status',checkout,actions,true)
    button('Copy ID',async e=>{
     const b=e.currentTarget
     try{await navigator.clipboard.writeText(id);b.textContent='Copied'}catch{window.prompt('Registration ID',id)}
    })
    scroll()
   }finally{saving=false}
  },contact)
 }
 trial()
}
})()
