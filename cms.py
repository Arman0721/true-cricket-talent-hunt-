"""Validated page content and payment configuration for the admin panel."""
import base64, io, re, secrets
from html import escape,unescape
from urllib.parse import parse_qsl,urlsplit
from PIL import Image, ImageOps
import zxingcpp

class Invalid(ValueError): pass

def require(ok,message):
 if not ok: raise Invalid(message)

def text(s,n,required=False):
 require(isinstance(s,str) and len(s)<=n and (not required or s.strip()),f'Check required fields and the {n}-character limit.')
 return s.strip()

def defaults(c):
 c.setdefault('layouts',{})
 c.setdefault('library',[])
 site=c.setdefault('info',{'email':'','phone':''})
 for k,v in dict(title='True Cricket Talent Hunt',tagline='Cricket trials across India',description='Explore cricket trials, player registration and selection guidance with True Cricket Talent Hunt.',notice='',address='',whatsapp='',instagram='',youtube='',registration=True,delay=6.5,autoplay=True).items():
  site.setdefault(k,v)
 m=c['merchant']
 c.setdefault('accounts',[dict(vendor=m['name'],name=m['name'],upi=m['upi'],qr='')])

def upload(value):
 require(isinstance(value,str) and len(value)<3500000,'Choose a PNG, JPEG or WebP under 2.5 MB.')
 try:
  raw=base64.b64decode(value.split(',',1)[1],validate=True)
  with Image.open(io.BytesIO(raw),formats=['JPEG','PNG','WEBP']) as img:
   require(len(raw)<=2500000 and img.width*img.height<=20000000,'Use a photo under 2.5 MB and 20 megapixels.')
   image=ImageOps.exif_transpose(img).convert('RGBA')
   image.thumbnail((2400,2400))
   return image
 except Invalid:raise
 except (OSError,ValueError,IndexError,Image.DecompressionBombError) as e:raise Invalid('The image could not be read.') from e

def store(db,img,qr=False):
 name=('qr-' if qr else 'asset-')+secrets.token_hex(14)+'.webp'
 out=io.BytesIO()
 img.save(out,format='WEBP',lossless=qr,quality=92)
 db.execute('insert into media(name,kind,data) values(?,?,?)',(name,'image/webp',out.getvalue()))
 return name

def qr_check(img,upi):
 try:codes=zxingcpp.read_barcodes(img.convert('RGB'),formats=zxingcpp.QRCode)
 except Exception as e:raise Invalid('Cannot scan this QR image.') from e
 require(len(codes)==1,'Upload one clear UPI QR code.')
 parsed=urlsplit(codes[0].text)
 require(parsed.scheme=='upi' and parsed.netloc.lower()=='pay','Only a UPI payment QR is supported.')
 fields=[(k.lower(),v) for k,v in parse_qsl(parsed.query,keep_blank_values=True)]
 require([v.lower() for k,v in fields if k=='pa']==[upi.lower()],'The QR recipient does not match this UPI ID.')
 require(all((k not in ('am','mam') or v in ('','0','0.00')) and (k!='cu' or v.upper()=='INR') for k,v in fields),'Use a static INR QR without a fixed amount.')

def gateway(db,c,d):
 rows=d['accounts']
 require(isinstance(rows,list) and 1<=len(rows)<=30,'Keep between 1 and 30 payment accounts.')
 require(type(d['active']) is int and 0<=d['active']<len(rows) and type(d['enabled']) is bool,'Select an active UPI ID.')
 old={r['upi'].lower():r.get('qr','') for r in c['accounts']}
 accounts=[];seen=set()
 for r in rows:
  vendor=text(r['vendor'],70,True)
  name=text(r['name'],80,True)
  upi=text(r['upi'],140,True)
  require(re.fullmatch(r'[a-zA-Z0-9._-]{2,100}@[a-zA-Z0-9]{2,40}',upi),'Enter a valid UPI ID.')
  require(upi.lower() not in seen,'UPI IDs must be unique.')
  seen.add(upi.lower())
  qr=r.get('qr','')
  if qr.startswith('data:'):
   image=upload(qr)
   qr_check(image,upi)
   qr=store(db,image,True)
  elif qr:require(qr==old.get(upi.lower()),'Remove or replace the old QR when changing the UPI ID.')
  accounts.append(dict(vendor=vendor,name=name,upi=upi,qr=qr))
 for key in set(old.values())-{item['qr'] for item in accounts}:
  if key:db.execute('delete from media where name=?',(key,))
 c['accounts']=accounts
 c['merchant']={**accounts[d['active']],'enabled':d['enabled']}

def validate(db,c):
 info=c['info']
 number=re.sub(r'[\s()-]','',text(info.get('whatsapp',''),24))
 if re.fullmatch('[6-9][0-9]{9}',number):number='91'+number
 number=number.removeprefix('+')
 require(not number or re.fullmatch('[1-9][0-9]{7,14}',number) and
         (not number.startswith('91') or re.fullmatch('91[6-9][0-9]{9}',number)),
         'Enter a 10-digit Indian WhatsApp number or include the country code.')
 info['whatsapp']=number
 for k,limit in [('title',80),('tagline',120),('description',300),('notice',240),('address',200)]:
  info[k]=text(info[k],limit,k=='title')
 for k in ('instagram','youtube'):
  v=text(info[k],240)
  require(not v or (urlsplit(v).scheme=='https' and urlsplit(v).hostname),'Social links must start with https://')
 require(type(info['registration']) is bool and type(info['autoplay']) is bool and 3<=float(info['delay'])<=30,'Choose a slide delay between 3 and 30 seconds.')
 info['delay']=float(info['delay'])
 old=set(c['library']);used=set()
 def photo(v):
  if v.startswith('data:'):v=store(db,upload(v))
  else:require(v in old,'Unknown uploaded image. Choose the photo again.')
  used.add(v)
  return v
 for item in c['slides']:
  if item['pic'] not in ['hero','bowler','keeper']:
   item['pic']=photo(item['pic'])
 for page,layout in c['layouts'].items():
  require(page.startswith('/') and len(page)<180,'Unknown page.')
  for key,v in layout.get('overrides',{}).items():
   require(re.fullmatch(r'[a-zA-Z0-9-]+\.webp',key),'Unknown picture.')
   if v:layout['overrides'][key]=photo(v)
  sections=layout.get('sections',[])
  require(len(sections)<=40,'Each page can contain up to 40 added sections.')
  for item in sections:
   item['title']=text(item['title'],160)
   item['body']=text(item['body'],6000)
   item['alt']=text(item['alt'],200)
   item.setdefault('image','')
   require(item['title'] or item['body'] or item['image'],'Add a heading, text or image to each section.')
   if item['image']:item['image']=photo(item['image'])
   require(item['position'] in ('before','after'),'Choose a section position.')
 for key in old-used:db.execute('delete from media where name=?',(key,))
 c['library']=sorted(used)

def blocks(layout,pos):
 result=[]
 for b in layout.get('sections',[]):
  if b['position']!=pos:continue
  copy=('<h2>'+escape(b['title'])+'</h2>' if b['title'] else '')+''.join('<p>'+escape(x)+'</p>' for x in b['body'].splitlines() if x.strip())
  pic=f'<img src="/{b["image"]}" alt="{escape(b["alt"])}" loading="lazy">' if b['image'] else ''
  result.append('<section class="block added '+('split' if pic and copy else '')+'">'+pic+('<div>'+copy+'</div>' if copy else '')+'</section>')
 return ''.join(result)

def page_images(html):
 main=html.split('<main>',1)[1].split('</main>',1)[0]
 # Exclude shared brand, automatically generated content and added blocks.
 return list(dict.fromkeys(re.findall(r'(?:<img [^>]*?src="|--photo:url\()/([a-zA-Z0-9-]+\.webp)',main)))

def layout_html(content,layout):
 for src,path in layout.get('overrides',{}).items():
  pattern=r'<img [^>]*?src="/'+re.escape(src)+r'"[^>]*>'
  def replace(m):
   if not path:return ''
   return m.group().replace('/'+src,'/'+path)
  content=re.sub(pattern,replace,content)
  content=content.replace('--photo:url(/'+src+')','--photo:'+(f'url(/{path})' if path else 'none'))
  if not path:content=re.sub(r'<button type="button"><span>[^<]*(?:<small>.*?</small>)?</span></button>','',content)
 return blocks(layout,'before')+content+blocks(layout,'after')
