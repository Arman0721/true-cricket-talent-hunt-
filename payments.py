from cms import require
import segno,io,base64,re,time,secrets
import live_payments,phonepe
from handbook import TOKEN

def account(r):
 token=r['token_fee']
 paid=r['payment']=='Verified'
 ground='Paid' if r['ground_paid_at'] else 'Due' if r['fee'] else 'No charge'
 shirt='Collected' if r['shirt_at'] else 'Eligible' if paid and r['status']!='Cancelled' else 'Pending'
 if not token:ground='No charge'
 if r['payment_plan']=='legacy' and not token:ground=shirt='N/A'
 if r['status']=='Cancelled':
  if ground=='Due':ground='Cancelled'
  if shirt!='Collected':shirt='Cancelled'
 received=((token or r['fee']) if paid else 0)+(r['fee'] if r['ground_paid_at'] else 0)
 return dict(payment_plan=r['payment_plan'],ground_fee=r['fee'] if token else 0,token_fee=token,fee=r['fee'],online=token or r['fee'],total=token+r['fee'],
             received=received,ground=ground,shirt=shirt)

def ground_update(db,r,d):
 require(r['payment_plan']!='legacy' and not r['archived'] and r['payment']=='Verified','Approve the registration payment before recording ground activity.')
 paid,issued=d['paid'],d['issued']
 require(type(paid)==bool and type(issued)==bool,'Choose a payment and shirt status.')
 method=ref=''
 if paid:
  method=d['method']
  ref=d.get('reference','').strip()
  require(r['token_fee'] and r['fee']>0 and method in ('Cash','UPI','Bank transfer','Card','Other') and len(ref)<=80,'Check ground payment details.')
  if method=='UPI':
   require(re.fullmatch('[0-9]{12}',ref),'Enter the 12-digit ground UPI reference.')
   require(not db.execute("select 1 from registrations where (utr=? and payment in ('Verified','Under review')) or (ground_method='UPI' and ground_ref=? and id<>?)",(ref,ref,r['id'])).fetchone(),'That UPI reference is already in use.')
 require(r['status']!='Cancelled' or (not paid and not issued),'This registration was cancelled.')
 before=(bool(r['ground_paid_at']),r['ground_method'],r['ground_ref'])
 after=(paid,method,ref)
 if before==after and issued==bool(r['shirt_at']):return
 db.execute("""update registrations set ground_paid_at=case when ? then coalesce(ground_paid_at,now()) else null end,
            ground_method=?,ground_ref=?,shirt_at=case when ? then coalesce(shirt_at,now()) else null end where id=?""",(paid,method,ref,issued,r['id']))
 if before!=after:
  audit(db,'Ground payment updated',r['player'],f"₹{r['fee']} · {before[1] or 'Due'} {before[2]} → {method or 'Due'} {ref}")
 if issued!=bool(r['shirt_at']):audit(db,'T-shirt collected' if issued else 'T-shirt collection reversed',r['player'])

merchant={'upi':'','name':'True Cricket Talent Hunt','enabled':False}
def audit(db,action,player='',details=''):
 db.execute('insert into history(action,player,details) values(?,?,?)',(action,player,details))
def profile(r,c,db,method=None,renew=None):
 result={k:r[k] for k in ('name','player','trials','role','status','fee','payment')}
 result.update(account(r))
 result['schedule']=[dict(city=k,date=v['date'],venue=v['venue']) for k,v in c['trials'].items() if k in r['trials'].split(', ')]
 if r['payment']=='Under review':
  pending=db.execute('''select payment_id,exists(select 1 from tcth_payment_proofs x
   where x.payment_id=p.payment_id) as has_proof from tcth_live_payments p
   where player=? and state='Under review' and utr=?''',(r['player'],r['utr'])).fetchone()
  if pending:result.update(pending)
 if r['verified']:result['verified']=r['verified'].isoformat()+'Z'
 if r['payment'] in ('Unpaid','Rejected') and not r['archived'] and r['status']!='Cancelled':
  if phonepe.profile(db,r['player'],c,result):return result
 m=c['merchant']
 result['can_submit']=bool(m.get('upi'))
 if not m['enabled'] and r['payment'] in ('Unpaid','Rejected'):
  pending=db.execute("select payment_id,provider,upi from tcth_live_payments where player=? and amount=? and state='Open' order by created desc limit 1",(r['player'],result['online'])).fetchone()
  if pending:result.update(pending)
  else:result['can_submit']=False
 if m['enabled'] and result['can_submit'] and r['payment'] in ('Unpaid','Rejected') and not r['archived'] and r['status']!='Cancelled':
  result['bank_available']=live_payments.bank_enabled(c)
  if method=='bank' and result['bank_available']:
   bank=c['bank']
   order=live_payments.open_order(db,r,c,bank)
   result.update(bank=bank,payment_id=order['payment_id'],provider='bank',upi=order['upi'])
   return result
  order=live_payments.open_order(db,r,c,renew=renew)
  expiry=order['created'].timestamp()+live_payments.WINDOW
  result.update(payment_id=order['payment_id'],provider=order['provider'],expires_at=expiry,upi=m['upi'],payee=m['name'])
  if time.time()>=expiry:return result
  uri=order['uri']
  output=io.BytesIO()
  segno.make_qr(uri,error='m').save(output,kind='png',scale=6)
  # The QR always encodes the exact online amount for this registration.
  result.update(qr=base64.b64encode(output.getvalue()).decode(),uri=uri,upi=m['upi'],payee=m['name'])
 return result
from collections import deque
attempts={}
quick_attempts={}
def published(r):
 res=r['trial_result']
 if res and res['published']:return dict(name=r['name'],grade=res['grade'],score=res['score'])
 return None

def quick_status(site,db,d,trial=False):
 # No contact or transaction details in either public response.
 now=time.monotonic()
 ip=site.client_address[0]
 if len(quick_attempts)>2000:
  for k,q in list(quick_attempts.items()):
   if not q or q[-1]<now-60:quick_attempts.pop(k)
 calls=quick_attempts.setdefault(ip,deque())
 while calls and calls[0]<now-60:calls.popleft()
 if len(calls)>=30:
  return site.reply(dict(error='Please wait one minute before checking again.'),429)
 calls.append(now)
 if trial:
  phone=d.get('phone','').strip()
  require(re.fullmatch('[6-9][0-9]{9}',phone),'Enter your 10-digit registered mobile number.')
  matches=db.execute("select player,name,trial_result from registrations where phone=? and not archived and trial_result->>'published'='true' order by id desc",(phone,)).fetchall()
  # A shared family number can have several results. Never return a full ID.
  results=[published(row) for row in matches]
  if len(results)>1:
   for item,row in zip(results,matches):item['ending']=row['player'][-2:]
  return site.reply(dict(results=results))
 code=d.get('player','').strip().upper()
 require(re.fullmatch(r'(?:TCTH)?[0-9]{6}|TCT-[A-F0-9]{16}',code),'Enter your complete registration ID or the six digits of your TCTH ID.')
 if re.fullmatch(r'[0-9]{6}',code):code='TCTH'+code
 row=db.execute('select name,trials,payment,status,fee,payment_plan,token_fee,ground_paid_at,shirt_at,verified from registrations where player=? and not archived',(code,)).fetchone()
 if not row:
  return site.reply(dict(error='Code not found. Check your registration ID and try again.'),404)
 paid=row['payment']=='Verified'
 result='Cancelled' if row['status']=='Cancelled' else ('Confirmed' if paid else 'Pending')
 payment={'Verified':'Approved','Rejected':'Declined'}.get(row['payment'],row['payment'])
 if row['payment'] in ('Unpaid','Rejected'):
  last=db.execute('select state from tcth_phonepe_orders where player=? order by created desc limit 1',(code,)).fetchone()
  if last and last['state'] in ('Pending','Mismatch'):payment='Pending' if last['state']=='Pending' else 'Check required'
  elif last and last['state']=='Failed' and row['payment']=='Unpaid':payment='Failed'
 return site.reply(dict(name=row['name'],trials=row['trials'],payment=payment,registration=result,verified=row['verified'].isoformat()+'Z' if paid and row['verified'] else None,**account(row)))
def player_request(site,db,path,d,c):
 key=(site.client_address[0],str(d.get('player',''))[:25])
 now=time.time()
 if len(attempts)>5000:
  for k in list(attempts):
   if attempts[k][-1]<now-120:attempts.pop(k)
 failures=[v for v in attempts.get(key,[]) if v>now-120]
 if len(failures)>=6:return site.reply(dict(error='Too many attempts. Try again in two minutes.'),429)
 r=db.execute('select * from registrations where player=? and phone=? for update',(d['player'].strip().upper(),d['phone'].strip())).fetchone()
 if not r or r['archived']:
  attempts[key]=failures+[now]
  return site.reply(dict(error='Player ID or mobile number not recognised.'),403)
 if path=='/receipt':
  require(r['payment']=='Verified','The receipt will be available after payment approval.')
  import receipt
  from pathlib import Path
  order=db.execute("""select id from tcth_phonepe_orders where player=? and transaction_id=? and state='Approved'
   union all select payment_id as id from tcth_live_payments where player=? and utr=? and state='Verified' limit 1""",
   (r['player'],r['receipt'],r['player'],r['utr'])).fetchone()
  logo=db.execute("select data from media where name='logo.svg'").fetchone()
  db.commit()
  image=logo['data'] if logo and bytes(logo['data'])[:4]==b'RIFF' else Path('brand.webp').read_bytes()
  pdf=receipt.generate(r,account(r),c['trials'],order,image)
  return site.reply(pdf,kind='application/pdf',filename=r['player']+'-receipt.pdf')
 if path=='/proof':
  require(r['payment']=='Under review','Refresh Payment Status before uploading.')
  pending=db.execute('''select payment_id from tcth_live_payments where player=? and
    payment_id=? and state='Under review' and utr=? for update''',(r['player'],d['payment_id'],r['utr'])).fetchone()
  require(pending,'Check the payment ID before uploading.')
  live_payments.save_proof(db,pending['payment_id'],d['screenshot'])
  audit(db,'Payment screenshot attached',r['player'],pending['payment_id'])
 if path=='/renew':
  require(d.get('payment_id') and d.get('method')!='bank' and c['merchant']['enabled'] and
    r['payment'] in ('Unpaid','Rejected') and r['status']!='Cancelled','Refresh Payment Status.')
 if path=='/phonepe/start':
  result=phonepe.start(db,r,c,d['amount'])
  db.commit()
  return site.reply(result)
 if path=='/phonepe/check':
  order=phonepe.pending(db,r['player'])
  db.commit()
  state=phonepe.reconcile(db,order['id']) if order else r['payment']
  db.commit()
  return site.reply(dict(state=state))
 if path=='/payment':
  require(not phonepe.pending(db,r['player']),'Check your PhonePe payment first. Do not pay again.')
  if not c['merchant']['enabled'] and not d.get('payment_id'):
   return site.reply(dict(error='Online payments paused. Refresh to resume a previous payment.'),409)
  if not d.get('payment_id') and d.get('recipient') and d['recipient']!=c['merchant']['upi']:
   return site.reply(dict(error='The receiving account changed. Do not pay again. Contact the organiser with your reference.'),409)
  if not c['merchant'].get('upi'):
   return site.reply(dict(error='No receiving account configured. Contact the organiser.'),409)
  if 'amount' in d and d['amount']!=(r['token_fee'] or r['fee']):
   return site.reply(dict(error='The fee changed. Refresh and check your receipt before submitting. Do not pay twice.'),409)
  utr=d['utr'].strip().upper()
  if not 8<=len(utr)<=30 or r['payment'] not in ('Unpaid','Rejected') or r['status']=='Cancelled':
   return site.reply(dict(error='Check the payment status and reference.'),400)
  if db.execute("select 1 from registrations where (utr=? and payment in ('Verified','Under review')) or (ground_method='UPI' and ground_ref=?)",(utr,utr)).fetchone():
   return site.reply(dict(error='Reference already submitted. Check your bank statement and contact the organiser.'),409)
  attempt=live_payments.claim(db,r,c,d,utr)
  if d.get('screenshot'):live_payments.save_proof(db,attempt['payment_id'],d['screenshot'])
  r=db.execute("update registrations set payment='Under review',payment_method=?,receipt='',utr=?,payee=?,note='' where id=? returning *",('Bank transfer' if attempt['provider']=='bank' else 'UPI',utr,attempt['upi'],r['id'])).fetchone()
  audit(db,'Reference submitted',r['player'],utr+' · '+attempt['provider']+' · '+attempt['payment_id'])
 info=profile(r,c,db,d.get('method'),d['payment_id'] if path=='/renew' else None)
 if info.get('expires_at'):info['server_time']=time.time()
 db.commit()
 return site.reply(info)
def record_payment(db,r,p):
 require(not r['archived'] and r['payment']!='Under review','Review the submitted reference first.')
 payment=p['payment']
 fee=p['fee']
 require(type(fee)==int and 0<=fee<=999999,'Enter a whole rupee amount.')
 require(not r['ground_paid_at'] or (payment=='Verified' and fee==r['fee']),'Reverse the ground receipt before changing the fee or token status.')
 require(not r['shirt_at'] or payment=='Verified','Reverse T-shirt collection before changing the token status.')
 require(payment in ('Unpaid','Verified','Rejected') and (r['token_fee'] or fee or payment=='Verified'),'A free registration must be approved.')
 method=reference=payee=''
 utr=None
 if payment=='Verified' and (r['token_fee'] or fee):
  method=p['method']
  require(method in ('Cash','UPI','Bank transfer','Card','Other'),'Select the payment method.')
  reference=p.get('reference','').strip()
  require(len(reference)<=80,'Reference must be 80 characters or less.')
  if method=='UPI':
   require(re.fullmatch('[0-9]{12}',reference),'Enter a 12-digit UPI reference.')
   utr,reference=reference,''
   require(not db.execute("select 1 from registrations where (id<>? and utr=? and payment in ('Under review','Verified')) or (ground_method='UPI' and ground_ref=?)",(r['id'],utr,utr)).fetchone(),'That UPI reference is already in use.')
   if r['utr']==utr:payee=r['payee']
 elif payment=='Rejected':
  method,reference,utr,payee=r['payment_method'],r['receipt'],r['utr'],r['payee']
 status=r['status']
 if status!='Cancelled':
  if payment=='Verified' and r['payment']!='Verified':status='Confirmed'
  elif payment!='Verified' and status in ('Confirmed','Shortlisted'):status='New'
 def entry(state,amount,kind,ref):
  return ' · '.join(str(x) for x in (state,'Token ₹'+str(r['token_fee']) if r['token_fee'] else '',('Ground ₹' if r['token_fee'] else '₹')+str(amount),kind,ref) if x)
 before=entry(r['payment'],r['fee'],r['payment_method'] or ('UPI' if r['utr'] else ''),r['utr'] or r['receipt'])
 after=entry(payment,fee,method,utr or reference)
 if before==after:return
 db.execute("""update registrations set payment=?,fee=?,payment_method=?,receipt=?,utr=?,payee=?,status=?,
             verified=case when ?='Verified' then now() else null end,note='' where id=?""",
            (payment,fee,method,reference,utr,payee,status,payment,r['id']))
 audit(db,'Manual payment update',r['player'],before+' → '+after)

def delete_registration(db,r):
 # Never reuse issued IDs or release a paid UTR. Keep financial records for
 # reconciliation, including late callbacks and entries from retired providers.
 pid=r['player']
 db.execute('delete from tcth_submissions where player=?',(pid,))
 keep=(r['payment'] in ('Verified','Under review') or r['ground_paid_at'] or
       db.execute("""select 1 from tcth_phonepe_orders where player=?
          union all select 1 from tcth_live_payments where player=? and utr is not null
          union all select 1 from history where player=? and action in ('Verified','Manual payment update','Ground payment updated')
          limit 1""",(pid,pid,pid)).fetchone())
 if not keep and db.execute("select to_regclass('tcth_refunds') as old").fetchone()['old']:
  keep=db.execute('select 1 from tcth_refunds where player=?',(pid,)).fetchone()
 if keep:
  db.execute("""update registrations set status='Deleted',archived=true,name='Deleted player',
     phone='',email='',state='',trials='',role='',trial_result=null,attendance='{}',note='',shirt_at=null
     where player=?""",(pid,))
  db.execute("update tcth_live_payments set state='Superseded',updated=now() where player=? and state='Open'",(pid,))
 else:
  db.execute('delete from registrations where player=?',(pid,))
 audit(db,'Registration deleted',pid,r['payment']+' · '+str(account(r)['received'])+' INR received')

def manage(db,path,d,c,check):
 r=db.execute('select *,xmin::text as revision from registrations where id=? for update',(int(d['id']),)).fetchone()
 require(r and r['status']!='Deleted','Registration no longer available.')
 pid=r['player']
 require(d.get('revision')==r['revision'],'This registration changed. Close it and refresh before saving.')
 if path=='/api/delete':
  require(d.get('player')==pid,'Confirm the registration ID.')
  return delete_registration(db,r)
 if path!='/api/ground':
  require(not phonepe.pending(db,pid),'Reconcile the outstanding PhonePe payment before editing this registration.')
 if path=='/api/ground':ground_update(db,r,d)
 elif path=='/api/manual-payment':
  require(r['payment_method']!='PhonePe','Verified PhonePe receipts cannot be overwritten manually.')
  record_payment(db,r,d)
 elif path=='/api/archive':
  check(type(d['archive'])==bool and (not d['archive'] or r['payment']!='Under review'))
  db.execute('update registrations set archived=? where id=?',(d['archive'],r['id']))
  audit(db,'Archived' if d['archive'] else 'Restored',pid)
 elif path=='/api/verify':
  check(not r['archived'] and r['payment']=='Under review' and r['utr']==d['utr'])
  decision=d['decision']
  check(decision in ('Verified','Rejected'))
  if decision=='Verified':
   db.execute("update registrations set payment='Verified',verified=now(),note='',status='Confirmed' where id=?",(r['id'],))
  else:
   db.execute("update registrations set payment='Rejected',note='' where id=?",(r['id'],))
  live_payments.decision(db,r,decision)
  audit(db,decision,pid,r['utr']+' · '+('Token ' if r['token_fee'] else '')+'₹'+str(r['token_fee'] or r['fee']))
 elif path=='/api/edit':
  name,phone,email,state=[d[k].strip() for k in ('name','phone','email','state')]
  check(1<len(name)<=80 and re.fullmatch('[6-9][0-9]{9}',phone) and 1<len(state)<=80 and len(email)<=160 and (not email or re.fullmatch(r'[^@\s]+@[^@\s]+',email)))
  trials=d['trials']
  available=set(c['trials'])|set(r['trials'].split(', '))
  require(not r['archived'] and type(trials)==list and 0<len(trials)==len(set(trials)) and all(t in available for t in trials),'Select at least one valid trial city.')
  status=d.get('status',r['status'])
  check(status in ('New','Contacted','Shortlisted','Confirmed','Cancelled'))
  check(status not in ('Confirmed','Shortlisted') or r['payment']=='Verified')
  check(r['payment']!='Under review' or status==r['status'])
  role=d.get('role',r['role'])
  fee=r['fee']
  if role!=r['role']:
   check(role in c['fees'])
   if (r['token_fee'] and not r['ground_paid_at']) or r['payment'] in ('Unpaid','Rejected'):
    fee=c['fees'][role]
    require(fee==d.get('fee'),'The role fee changed. Refresh and try again.')
  fields=dict(name=name,phone=phone,email=email,state=state,trials=', '.join(trials),role=role,status=status)
  db.execute('update registrations set name=?,phone=?,email=?,state=?,trials=?,role=?,status=? where id=?',(*fields.values(),r['id']))
  audit(db,'Player details edited',pid,', '.join(k for k,v in fields.items() if r[k]!=v))
  if fee!=r['fee']:
   if r['token_fee']:
    db.execute('update registrations set fee=? where id=?',(fee,r['id']))
    audit(db,'Ground fee changed',pid,f"₹{r['fee']} → ₹{fee}")
   else:record_payment(db,{**r,'status':status},dict(payment=r['payment'] if fee else 'Verified',fee=fee))
 else:
  check(d['status'] in ('New','Contacted','Shortlisted','Confirmed','Cancelled'))
  check(d['status'] not in ('Confirmed','Shortlisted') or r['payment']=='Verified')
  check(not r['archived'] and r['payment']!='Under review')
  db.execute('update registrations set status=? where id=?',(d['status'],r['id']))
  audit(db,'Status changed',pid,d['status'])
