from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import urlsplit
from html import escape,unescape
from contextlib import closing,nullcontext
import gzip,json,re,os,secrets,hashlib,threading,io
os.chdir(Path(__file__).resolve().parent)
import database
import build,handbook
states='Andaman and Nicobar Islands|Andhra Pradesh|Arunachal Pradesh|Assam|Bihar|Chandigarh|Chhattisgarh|Dadra and Nagar Haveli and Daman and Diu|Delhi|Goa|Gujarat|Haryana|Himachal Pradesh|Jammu and Kashmir|Jharkhand|Karnataka|Kerala|Ladakh|Lakshadweep|Madhya Pradesh|Maharashtra|Manipur|Meghalaya|Mizoram|Nagaland|Odisha|Puducherry|Punjab|Rajasthan|Sikkim|Tamil Nadu|Telangana|Tripura|Uttar Pradesh|Uttarakhand|West Bengal'.split('|')
default=dict(fees={'Bowler':999,'Batsman':999,'Wicketkeeper-Batsman':1199,'All-rounder':1199},trials={c:dict(state=s,near=n,tip=t,date='',venue='') for c,s,n,t in build.cities},edits={},images=[],version=1)
def digest(p,s):
 return hashlib.pbkdf2_hmac('sha256',p.encode(),bytes.fromhex(s),600000).hex()
from database import DB,init,uid
from payments import TOKEN,account,merchant,manage,record_payment,audit,player_request,profile,quick_status
import cms,results,live_payments,phonepe
def initial_settings():
 password=os.environ.get('TCTH_ADMIN_PASSWORD','')
 if not password and not database.dsn and os.isatty(0):
  from getpass import getpass
  password=getpass('Create admin password (12+ characters): ')
  if password!=getpass('Repeat password: '):raise RuntimeError('Passwords did not match.')
 if len(password)<12:
  raise database.SetupRequired('Set TCTH_ADMIN_PASSWORD in Vercel to at least 12 characters for initial setup, then redeploy.')
 salt=secrets.token_hex(16)
 config=json.loads(Path('site.json').read_text(encoding='utf-8'))
 config['merchant']=merchant.copy()
 return json.dumps(config),salt,digest(password,salt)
lock=threading.RLock()
ready=False

def ensure_ready():
 global ready
 with lock:
  if not ready:
   init(initial_settings)
   ready=True

def session_hash(token):
 return hashlib.sha256(token.encode()).hexdigest()

def authenticated(db,token):
 return bool(token and db.execute(
  'select 1 from tcth_admin_sessions where token_hash=? and expires_at>now()',
  (session_hash(token),)).fetchone())

def check(test):
 if not test: raise ValueError
def fields(html):
 return list(dict.fromkeys(unescape(x.strip()) for x in re.findall('>([^<>]+)<',html) if any(c.isalpha() for c in x)))
def edited(html,changes):
 def sub(m):
  t=m[1].strip()
  return '>'+m[1].replace(t,escape(changes[unescape(t)]))+'<' if unescape(t) in changes else m[0]
 return re.sub('>([^<>]+)(?=<)',lambda m:sub(m)[:-1] if unescape(m[1].strip()) in changes else m[0],html)
def prepare(c):
 cms.defaults(c)
 c.setdefault('gallery',build.gallery_defaults.copy())
 c.setdefault('extra',{})
 c.setdefault('questions',build.default_questions)
 old_cost=['How much does it cost?', 'Pay by UPI in the player centre and submit the 12-digit reference for review. Choose a role on the form to see the latest fee information. Never pay someone promising selection.']
 if old_cost in c['questions']:
  original=[list(q) for q in build.default_questions[:2]]+[old_cost]+[list(q) for q in build.default_questions[5:]]
  if c['questions']==original:c['questions']=list(build.default_questions)
  else:c['questions'][c['questions'].index(old_cost)]=build.default_questions[2]
 c.setdefault('info',{'phone':'','email':''})
 c.setdefault('slides',[
  dict(pic='hero',tag='All India Cricket Trials',top='True Cricket',bottom='Talent Hunt',description='Showcase your skills. Get noticed. Take your game further.',button='Find Your City',target='trials'),
  dict(pic='bowler',tag='Pace & spin',top='Make every',bottom='Ball count',description='Bring your best spell to the nets. See how trials work.',button='Selection Process',target='selection'),
  dict(pic='keeper',tag='Behind the stumps',top='Own the',bottom='Gloves',description='Get ready for keeping drills, catches and quick returns.',button='Trial Day Guide',target='guide')])
def assets(c):
 return ['logo.svg','hero.webp','bowler.webp','keeper.webp','55.webp','58.webp','59.webp','61.webp']+[k.lower().replace(' ','-')+'.webp' for k in c['trials']]
def validate(c):
 check(1<=len(c['fees'])<=24 and all(re.fullmatch('[A-Za-z][A-Za-z -]{1,35}',x) and x.strip()==x for x in c['fees']))
 check(0<len(c['questions'])<=60)
 for q,a in c['questions']:
  check(1<=len(q.strip())<=200 and 1<=len(a.strip())<=2000)
 check(len(c['extra'])<=40)
 for slug,item in c['extra'].items():
  check(re.fullmatch('[a-z0-9-]{1,64}',slug) and 1<=len(item['title'].strip())<=80 and 1<=len(item['body'].strip())<=10000)
 check(re.fullmatch(r'[+0-9 -]{0,20}',c['info']['phone']))
 email=c['info']['email']
 check(not email or len(email)<160 and re.fullmatch(r'[^@\s]+@[^@\s]+',email))
 check(1<=len(c['slides'])<=12)
 for slide in c['slides']:
  check(slide['pic'] in ['hero','keeper','bowler',*c['library']] and slide['target'] in ('trials','selection','about','guide','status','gallery','faq'))
  for field,limit in [('tag',45),('top',14),('bottom',14),('description',90),('button',20)]:
   check(0<len(slide[field].strip())<=limit)
 for v in c['fees'].values(): check(type(v)==int and 0<=v<=999999)
 check(0<len(c['trials'])<=100)
 seen=set()
 for k,t in c['trials'].items():
  check(re.fullmatch('[A-Za-z]{2,40}(?: [A-Za-z]+)*',k) and k.lower() not in seen and k.lower() not in ['hero','bowler','keeper'])
  seen.add(k.lower())
  for field in ['state','near','tip','date','venue']:check(isinstance(t[field],str) and len(t[field])<1000)
  check(t['state'].strip())
 for changes in c['edits'].values():
  for v in changes.values():check(isinstance(v,str) and len(v)<=3000)
 build.render(c)
# Include the deployed asset digest even when browsers retain an earlier checkout.
asset_versions={f.name:hashlib.sha256(f.read_bytes()).hexdigest()[:16]
                for f in Path('assets').iterdir() if f.suffix in ('.js','.css')}
def versioned(html):
 return re.sub(r'((?:src|href)="/)([a-zA-Z0-9-]+[.](?:js|css))"',
               lambda m:m[1]+m[2]+'?v='+asset_versions[m[2]]+'"' if m[2] in asset_versions else m[0],html)
class Site(SimpleHTTPRequestHandler):
 def __init__(self,*a,**kw):super().__init__(*a,directory='assets',**kw)
 def end_headers(self):
  self.send_header('Cache-Control','public, max-age=0, must-revalidate' if getattr(self,'static_file',False) else 'no-store')
  self.send_header('X-Frame-Options','DENY')
  self.send_header('Permissions-Policy','camera=(), microphone=(), geolocation=()')
  self.send_header('Referrer-Policy','no-referrer')
  self.send_header('X-Content-Type-Options','nosniff')
  self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'")
  super().end_headers()
 def reply(self,obj,code=200,kind='application/json',cookie=None,filename=None):
  data=obj if isinstance(obj,bytes) else (json.dumps(obj,default=str) if kind=='application/json' else obj).encode()
  self.send_response(code)
  self.send_header('Content-Type',kind)
  if filename:self.send_header('Content-Disposition','attachment; filename="'+re.sub('[^A-Za-z0-9.-]','',filename)+'"')
  # Keep large admin rosters within the serverless response size limit.
  if kind=='application/json' and len(data)>128000:
   self.send_header('Vary','Accept-Encoding')
   if 'gzip' in self.headers.get('Accept-Encoding','').lower().replace(' ','').split(','):
    data=gzip.compress(data,compresslevel=3)
    self.send_header('Content-Encoding','gzip')
  self.send_header('Content-Length',str(len(data)))
  if cookie is not None:self.send_header('Set-Cookie','tcth='+cookie+'; Path=/; HttpOnly; SameSite=Strict; Max-Age='+('28800' if cookie else '0')+('; Secure' if os.environ.get('VERCEL_ENV')=='production' or self.headers.get('X-Forwarded-Proto')=='https' else ''))
  self.end_headers()
  if self.command!='HEAD':self.wfile.write(data)
 def do_HEAD(self):self.dispatch(False)
 def do_GET(self):self.dispatch(False)
 def do_POST(self):self.dispatch(True)
 def public_page(self,path,c,db):
  if path=='/revision':return self.reply({'version':c['version']})
  if path=='/assistant':
   # Only published information. Free-form messages are processed in the browser.
   pages={**handbook.GUIDES,**handbook.POLICIES,**handbook.SAFETY}
   return self.reply(dict(trials={name:{k:item.get(k,'') for k in ('date','venue','state')} for name,item in c['trials'].items()},
      registration=c['info']['registration'],faqs=c['questions'],
      guidance=[[q,a,'/'+slug+'/'] for slug,(_,_,sections) in pages.items() for q,a in sections],
      fees=c['fees'],token=TOKEN,states=states,provider=c.get('provider','direct'),
      checkout=bool(c['merchant']['enabled'] and (phonepe.connected(c) if c.get('provider')=='phonepe' else c['merchant']['upi']))))
  if path=='/options':return self.reply(dict(states=states,cities=list(c['trials']),fees=c['fees'],token=TOKEN,provider=c.get('provider','direct'),checkout=bool(c['merchant']['enabled'] and (phonepe.connected(c) if c.get('provider')=='phonepe' else c['merchant']['upi']))))
  if path in ('/admin','/admin/'):return self.reply(versioned(Path('admin.html').read_text()),kind='text/html;charset=utf-8')
  if re.fullmatch('/[a-zA-Z0-9-]+[.](webp|svg|js|css|ttf|txt)',path):
   img=db.execute('select * from media where name=?',(path[1:],)).fetchone() if db else None
   # Use the light display copy only for the matching upload. Keep the original in media.
   if path=='/logo.svg' and (not img or hashlib.sha256(img['data']).hexdigest()==Path('brand.sha256').read_text().strip()):
    return self.reply(Path('brand.webp').read_bytes(),kind='image/webp')
   if img:return self.reply(img['data'],kind=img['kind'])
   if path[1:] in assets(c) and not Path('assets'+path).exists():return self.reply(Path('assets/hero.webp').read_bytes(),kind='image/webp')
   return super().do_HEAD() if self.command=='HEAD' else super().do_GET()
  if not path.startswith('/api/'):
   key=path.removesuffix('index.html').rstrip('/')+'/'
   html=build.render(c).get(key)
   if html:return self.reply(versioned(edited(html,c['edits'].get(key,{}))),kind='text/html;charset=utf-8')
   return self.send_error(404)

 def unavailable(self,post,path,message):
  # Never write registrations or credentials to an ephemeral filesystem.
  if post or path.startswith('/api/') or path in ('/options','/assistant'):
   if path not in ('/api/login','/api/dashboard'):
    message='Player services are temporarily unavailable. Please try again later.'
   return self.reply(dict(error=message),503)
  c=json.loads(Path('site.json').read_text(encoding='utf-8'))
  c['merchant']=merchant.copy()
  prepare(c)
  c['info'].update(registration=False,notice='Registration and player services are temporarily unavailable.')
  c['version']=0
  return self.public_page(path,c,None)

 def dispatch(self,post):
  try:
   path=urlsplit(self.path).path
   if path==phonepe.WEBHOOK and (not post or not phonepe.authorized(self.headers)):
    return self.reply(dict(error='Unauthorized'),401)
   if path in ('/refund','/api/refund'):return self.reply(dict(error='Feature retired.'),410)
   if path=='/api/gateway':return self.reply(dict(error='Test checkout retired.'),410)
   if not post and path.rstrip('/')=='/gateway':
    self.send_response(302)
    self.send_header('Location','/status/#payment')
    self.end_headers()
    return
   if not post and path.rstrip('/')=='/gateway/admin':
    return self.reply(versioned(Path('gateway.html').read_text()),kind='text/html;charset=utf-8')
   # Bundled scripts, styles and fonts have no database overrides.
   if not post and re.fullmatch(r'/[a-zA-Z0-9-]+[.](js|css|ttf|txt)',path):
    self.static_file=True
    return super().do_HEAD() if self.command=='HEAD' else super().do_GET()
   if os.environ.get('VERCEL'):
    ip=self.headers.get('x-vercel-forwarded-for','').split(',')[0].strip()
    if ip:self.client_address=(ip,self.client_address[1])
   d={}
   if post:
    check(self.headers.get_content_type()=='application/json' and self.headers.get('Sec-Fetch-Site')!='cross-site')
    size=int(self.headers.get('Content-Length',0))
    limit=4400000 if path in ('/payment','/proof','/api/config','/api/merchant','/api/image','/api/result-file','/api/results','/api/attendance') else 500000
    if size>limit:return self.reply(dict(error='Request too large. Save fewer images or rows at once.'),413)
    check(size>0)
    d=json.loads(self.rfile.read(size))
    check(isinstance(d,dict))
   if isinstance(self,handler) and not database.dsn:
    raise database.SetupRequired(database.MISSING)
   ensure_ready()
   if path==phonepe.WEBHOOK:
    with closing(DB()) as db,db:
     phonepe.webhook(db,d)
     db.commit()
     return self.reply(dict(ok=True))
   if post and path in ('/phonepe/start','/phonepe/check'):
    with closing(DB()) as db,db:
     config=json.loads(db.execute('select config from settings').fetchone()['config'])
     return player_request(self,db,path,d,config)
   proof=re.fullmatch(r'/api/payment-proof/(TCTHP[A-F0-9]{20})',path)
   if proof or path in ('/api/live-payments','/api/phonepe/check'):
    jar=SimpleCookie(self.headers.get('Cookie',''))
    token=jar['tcth'].value if 'tcth' in jar else ''
    with closing(DB()) as db,db:
     if not authenticated(db,token):return self.reply(dict(error='Please sign in.'),401)
     if proof:
      check(not post)
      row=db.execute('select image from tcth_payment_proofs where payment_id=?',(proof[1],)).fetchone()
      if not row:return self.reply(dict(error='No payment screenshot.'),404)
      return self.reply(row['image'],kind='image/webp')
     if path=='/api/phonepe/check':
      check(post)
      state=phonepe.reconcile(db,d['id'])
      db.commit()
      return self.reply(dict(state=state))
     check(not post)
     config=json.loads(db.execute('select config from settings').fetchone()['config'])
     return self.reply(dict(live_payments.staff_view(db,config),phonepe=phonepe.setup(),connected=phonepe.connected(config)))
   # Static page and photo reads do not share mutable request state.
   with (lock if post else nullcontext()),closing(DB()) as db,db:
    # Guard read-modify-write operations across separate function instances.
    # Serialize submissions with manual receipts, decisions and config edits.
    write=post and (path in ('/register','/payment','/proof','/renew') or (path.startswith('/api/') and path!='/api/result-file'))
    row=db.execute('select * from settings'+(' for update' if write else '')).fetchone()
    c=json.loads(row['config'])
    c.setdefault('merchant',merchant.copy())
    prepare(c)
    if not post:
     if not path.startswith('/api/'):return self.public_page(path,c,db)
    if post and path in ('/payment-status','/trial-result'):return quick_status(self,db,d,path=='/trial-result')
    if post and path in ('/profile','/receipt','/payment','/proof','/renew'):return player_request(self,db,path,d,c)
    jar=SimpleCookie(self.headers.get('Cookie',''))
    token=jar['tcth'].value if 'tcth' in jar else ''
    if post and path in ('/register','/api/add-player'):
     manual=path=='/api/add-player'
     if manual and not authenticated(db,token):return self.reply(dict(error='Please sign in.'),401)
     if not manual and not c['info']['registration']:return self.reply(dict(error='Registrations are currently closed.'),409)
     request_key=d.get('request_key')
     if request_key is not None:
      check(isinstance(request_key,str) and re.fullmatch('[0-9a-f]{32}',request_key))
      fingerprint=hashlib.sha256((path+json.dumps(d,sort_keys=True)).encode()).hexdigest()
      receipt=db.execute('select player,payload_hash from tcth_submissions where request_key=?',(request_key,)).fetchone()
      if receipt:
       if not secrets.compare_digest(receipt['payload_hash'],fingerprint):
        return self.reply(dict(error='This form was already submitted. Check your existing registration.'),409)
       return self.reply(dict(player=receipt['player']))
     name,phone,email,state,role=[d[k].strip() for k in ('name','phone','email','state','role')]
     trials=d['trials']
     check(1<len(name)<=80 and state in states and re.fullmatch('[6-9][0-9]{9}',phone))
     check(not email or len(email)<=160 and re.fullmatch(r'[^@\s]+@[^@\s]+',email))
     check(type(trials)==list and 0<len(trials)==len(set(trials)) and all(t in c['trials'] for t in trials))
     check(type(d['fee'])==int)
     if role not in c['fees'] or d['fee']!=c['fees'][role]:return self.reply(dict(error='Fees changed. Reopen the form to review.'),409)
     plan=d.get('payment_plan','full')
     check(plan in ('full','partial') and (plan=='full' or d['fee']>0))
     token_fee=TOKEN if plan=='partial' else 0
     pid=uid(db.conn)
     reg=db.execute('insert into registrations(player,name,phone,email,state,trials,role,fee,token_fee,payment_plan,payment,status,source) values(?,?,?,?,?,?,?,?,?,?,?,?,?) returning *',
       (pid,name,phone,email,state,', '.join(trials),role,c['fees'][role],token_fee,plan,'Unpaid' if d['fee'] else 'Verified','New' if d['fee'] else 'Confirmed','Admin' if manual else 'Website')).fetchone()
     if request_key:
      db.execute('insert into tcth_submissions values(?,?,?)',(request_key,fingerprint,pid))
     audit(db,'Player added manually' if manual else 'Application created',pid,role+' · '+plan+' · ₹'+str(token_fee or d['fee']))
     if manual and d.get('paid') is True:
      record_payment(db,reg,{**d,'payment':'Verified'})
     db.commit()
     return self.reply(dict(player=pid))
    if post and path=='/api/login':
     key=session_hash(row['salt']+self.client_address[0])
     db.execute("delete from tcth_login_limits where expires_at<=now()")
     limit=db.execute('select failures from tcth_login_limits where client_key=?',(key,)).fetchone()
     if limit and limit['failures']>=8:return self.reply(dict(error='Try again in one minute.'),429)
     check(isinstance(d['password'],str) and len(d['password'])<=1024)
     matches=secrets.compare_digest(digest(d['password'],row['salt']),row['secret'])
     if d['user']!='admin123' or not matches:
      db.execute("""insert into tcth_login_limits values(?,1,now()+interval '60 seconds')
                    on conflict(client_key) do update set failures=tcth_login_limits.failures+1""",(key,))
      db.commit()
      return self.reply(dict(error='Incorrect login.'),401)
     db.execute("delete from tcth_login_limits where client_key=?",(key,))
     token=secrets.token_urlsafe(32)
     db.execute('delete from tcth_admin_sessions where expires_at<=now()')
     db.execute("insert into tcth_admin_sessions values(?,now()+interval '8 hours')",(session_hash(token),))
     db.commit()
     return self.reply({},cookie=token)
    if not authenticated(db,token):return self.reply(dict(error='Please sign in.'),401)
    if not post and path in ('/api/dashboard','/api/revision'):
     rev=db.execute('select coalesce(max(id),0) as rev from history').fetchone()['rev']
     if path=='/api/revision':return self.reply(dict(rev=rev,version=c['version']))
     pages=build.render({**c,'layouts':{}})
     return self.reply(dict(config=c,phonepe=phonepe.setup(),connected=phonepe.connected(c),token=TOKEN,pageImages={k:cms.page_images(v) for k,v in pages.items()},states=states,rev=rev,events=list(db.execute('select * from history order by id desc limit 250')),assets=assets(c),pages={k:fields(v) for k,v in pages.items()},players=[dict(r,**account(r)) for r in live_payments.dashboard_rows(db)]))
    if not post and path=='/api/result-template.xlsx':
     return self.reply(results.template(db),kind='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    check(post)
    if path=='/api/result-file':return self.reply(dict(rows=results.parse(d)))
    if path=='/api/logout':
     db.execute('delete from tcth_admin_sessions where token_hash=?',(session_hash(token),))
     db.commit()
     return self.reply({},cookie='')
    if path=='/api/password':
     check(10<=len(d['password'])<=1024 and secrets.compare_digest(digest(d['current'],row['salt']),row['secret']))
     salt=secrets.token_hex(16)
     db.execute('update settings set salt=?,secret=?',(salt,digest(d['password'],salt)))
     db.execute('delete from tcth_admin_sessions')
    elif path in ('/api/player','/api/verify','/api/archive','/api/edit','/api/manual-payment','/api/ground'):
     manage(db,path,d,c,check)
    elif path=='/api/delete':
     cms.require(isinstance(d.get('password'),str) and 0<len(d['password'])<=1024 and
                 secrets.compare_digest(digest(d['password'],row['salt']),row['secret']),'Incorrect admin password.')
     manage(db,path,d,c,check)
    elif path=='/api/grading':results.save_rules(db,c,d)
    elif path=='/api/results':results.save_results(db,c,d)
    elif path=='/api/attendance':results.attendance(db,d)
    elif path in ('/api/merchant','/api/provider','/api/bank'):
     cms.require(d['version']==c['version'],'Site changed. Refresh and try again.')
     cms.require(secrets.compare_digest(digest(d['password'],row['salt']),row['secret']),'Incorrect admin password.')
     if path=='/api/bank':
      live_payments.save_bank(c,d)
      audit(db,'Bank transfer settings changed','',('Enabled' if c.get('bank',{}).get('enabled') else 'Disabled'))
     elif path=='/api/provider':
      provider=d['provider']
      cms.require(provider in ('direct','youpi','phonepe') and type(d['enabled']) is bool,'Select a valid gateway.')
      if provider=='phonepe' and d['enabled']:phonepe.activate(c)
      cms.require(provider=='phonepe' or c['merchant'].get('upi') or not d['enabled'],'Save a receiving account first.')
      c['provider']=provider
      c['merchant']['enabled']=d['enabled']
     else:
      if c.get('provider')=='phonepe':d['enabled']=c['merchant']['enabled']
      cms.gateway(db,c,d)
     live_payments.validate_provider(db,c)
     c['version']+=1
     db.execute('update settings set config=?',(json.dumps(c),))
     audit(db,'Payment settings changed','',c.get('provider','direct')+' · '+('Enabled' if c['merchant']['enabled'] else 'Disabled')+('' if c.get('provider')=='phonepe' else ' · '+c['merchant']['upi']))
    elif path in ('/api/config','/api/image','/api/remove-photo'):
     if d['version']!=c['version']:return self.reply(dict(error='Site changed. Reload before saving.'),409)
     if path=='/api/config':
      for key in ('fees','trials','edits','slides','extra','info','questions','layouts'):c[key]=d.get(key,c[key])
      cms.validate(db,c)
      validate(c)
     elif path=='/api/remove-photo':
      name=d['name']
      check(name in c['gallery'] and len(c['gallery'])>1)
      c['gallery'].remove(name)
      if name.startswith('photo-'):db.execute('delete from media where name=?',(name,))
     else:
      name=d['name']
      if name=='new-gallery':
       check(len(c['gallery'])<48)
       name='photo-'+secrets.token_hex(8)+'.webp'
       c['gallery'].append(name)
      check(name in assets(c) or name in c['gallery'])
      image=cms.upload('data:,'+d['data'])
      output=io.BytesIO()
      image.save(output,format='WEBP',quality=92)
      db.execute('insert into media values(?,?,?) on conflict(name) do update set kind=excluded.kind,data=excluded.data',(name,'image/webp',output.getvalue()))
      c['images']=list(set(c['images']+[name.split('.')[0]]))
     c['version']+=1
     audit(db,'Site updated','',d.get('name',path) if path!='/api/config' else ', '.join(k for k in ('trials','edits','fees','slides','extra','info','questions','layouts') if c[k]!=json.loads(row['config']).get(k)))
     db.execute('update settings set config=?',(json.dumps(c),))
    else:return self.send_error(404)
    db.commit()
    self.reply(dict(ok=True))
  except (BrokenPipeError,ConnectionResetError):
   # The browser cancelled a request while navigating to a new page.
   self.close_connection=True
  except database.SetupRequired as error:
   return self.unavailable(post,path,str(error))
  except database.psycopg.errors.UniqueViolation:
   self.reply(dict(error='This record or reference already exists. Refresh and review the entry.'),409)
  except database.psycopg.errors.InsufficientPrivilege:
   return self.unavailable(post,path,'Check that the PostgreSQL role can create and update the site tables.')
  except database.psycopg.OperationalError:
   return self.unavailable(post,path,'Cannot connect to PostgreSQL. Check the Neon endpoint and credentials, then retry.')
  except database.psycopg.Error as error:
   # Log the class and SQLSTATE only. Driver messages can contain private data.
   print('Database error',type(error).__name__,error.sqlstate,flush=True)
   return self.unavailable(post,path,'Database request failed. Check the database schema and Vercel logs.')
  except phonepe.Unavailable:self.reply(dict(error=phonepe.UNAVAILABLE),503)
  except cms.Invalid as error:self.reply(dict(error=str(error)),400)
  except (ValueError,TypeError,KeyError,AttributeError,IndexError):self.reply(dict(error='Check your details and try again.'),400)

# Vercel discovers a class declaration and supplies its own handle_request().
class handler(Site):
 pass

if __name__=='__main__':
 ensure_ready()
 if not database.dsn:
  from database import periodic_backup
  threading.Thread(target=periodic_backup,daemon=True).start()
 ThreadingHTTPServer(('',int(os.getenv('PORT','3000'))),Site).serve_forever()
