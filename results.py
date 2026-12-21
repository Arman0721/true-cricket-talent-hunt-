"""Trial results. Public mobile lookups return only published results."""
import base64,csv,io,math,re,zipfile,json
from cms import require,Invalid
from payments import audit

def mark(value):
 if value is None or value=='':return None
 try:n=float(value)
 except (TypeError,ValueError,OverflowError):raise Invalid('Enter a numeric score.')
 require(not isinstance(value,bool) and math.isfinite(n) and 0<=n<=100 and round(n,2)==n,'Use a score from 0 to 100 with up to two decimal places.')
 return n

def label(value):
 require(isinstance(value,str),'Enter a grade.')
 grade=value.strip()
 require(not grade or re.fullmatch(r'[\w][\w +.\-]{0,19}',grade),'Use up to 20 characters for a grade, starting with a letter or number.')
 return grade

def save_rules(db,c,d):
 require(d['version']==c['version'],'Site settings changed. Refresh first.')
 rules=d['rules']
 require(isinstance(rules,list) and 1<=len(rules)<=30,'Enter 1–30 grade boundaries.')
 rules=[dict(min=mark(x['min']),grade=label(x['grade'])) for x in rules]
 require(all(x['min'] is not None and x['grade'] for x in rules),'Enter each minimum score and grade.')
 require(len({x['min'] for x in rules})==len(rules) and any(x['min']==0 for x in rules),'Use distinct minimum scores and include a grade starting at 0.')
 c['grading']=sorted(rules,key=lambda x:-x['min'])
 c['version']+=1
 db.execute('update settings set config=?',(json.dumps(c),))
 audit(db,'Grading scale updated','',', '.join(f"{x['min']:g} → {x['grade']}" for x in c['grading']))

def locked_roster(db,rows):
 # One round trip to Neon per batch, regardless of the number of players.
 ids=[item['player'] for item in rows]
 require(all(isinstance(pid,str) for pid in ids) and len(set(ids))==len(ids),'Duplicate or missing registration ID.')
 return {r['player']:r for r in db.execute(
  """select player,xmin::text as revision,trials,attendance,trial_result from registrations
     where player=any(?::text[]) and not archived order by player for update""",(ids,))}

def apply_batch(db,column,changes):
 if not changes:return
 assert column in ('trial_result','attendance')
 db.execute(f"""with updates as (
    select * from jsonb_to_recordset(?::jsonb)
      as x(player text, value jsonb, action text, details text)
   ), saved as (
    update registrations r set {column}=u.value from updates u
    where r.player=u.player returning r.player
   )
   insert into history(action,player,details)
    select u.action,u.player,u.details from updates u join saved using(player)""",
   (json.dumps(changes),))

def save_results(db,c,d):
 rows=d['rows']
 require(d['version']==c['version'],'Settings changed. Refresh and review the grades again.')
 require(isinstance(rows,list) and 1<=len(rows)<=5000 and type(d['publish'])==bool,'Save 1–5,000 results per batch.')
 roster=locked_roster(db,rows)
 changes=[]
 for item in rows:
  pid=item['player']
  reg=roster.get(pid)
  require(reg and reg['revision']==item['revision'],f'{pid} changed. Refresh before saving.')
  score=mark(item['score'])
  manual=label(item.get('manual',''))
  auto=next((x['grade'] for x in c.get('grading',[]) if score is not None and score>=x['min']),'')
  grade=manual or auto
  require(score is not None or manual,'Enter a score or a manual grade.')
  require(not d['publish'] or grade,'Set the grade boundaries or enter a grade before publishing.')
  result=dict(score=score,grade=grade,manual=bool(manual),published=d['publish'])
  if result==reg['trial_result']:continue
  details=' · '.join([str(score) if score is not None else 'No score',grade or 'Ungraded','Manual' if manual else 'Automatic'])
  changes.append(dict(player=pid,value=result,action='Result published' if d['publish'] else 'Result saved as draft',details=details))
 apply_batch(db,'trial_result',changes)

def template(db):
 from openpyxl import Workbook
 sheet=(book:=Workbook()).active
 sheet.title='Trial results'
 sheet.append(['Player ID','Name','Playing role','Trial cities','Score','Grade'])
 for col,width in zip('ABCDEF',[22,34,28,34,16,16]):sheet.column_dimensions[col].width=width
 sheet.freeze_panes='B2'
 for i,row in enumerate(db.execute('select player,name,role,trials from registrations where not archived order by id desc'),2):
  for j,key in enumerate(('player','name','role','trials'),1):
   cell=sheet.cell(i,j,row[key])
   cell.data_type='s'
 sheet.auto_filter.ref=sheet.dimensions
 out=io.BytesIO()
 book.save(out)
 return out.getvalue()

def read_file(d):
 raw=base64.b64decode(d['data'],validate=True)
 require(0<len(raw)<=3000000,'Choose a file up to 3 MB.')
 if d['format']=='csv':
  try:
   source=io.StringIO(raw.decode('utf-8-sig'),newline='')
   for row in csv.reader(source,strict=True):yield row
  except (UnicodeError,csv.Error):raise Invalid('Save as UTF-8 CSV and try again.')
 else:
  require(d['format']=='xlsx','Use .xlsx or UTF-8 .csv.')
  from openpyxl import load_workbook
  try:
   with zipfile.ZipFile(io.BytesIO(raw)) as archive:
    require(len(archive.infolist())<=250 and sum(x.file_size for x in archive.infolist())<=18000000,'Workbook too large. Split the file.')
    for item in archive.infolist():
     if item.filename.endswith(('.xml','.rels')):
      require(b'<!DOCTYPE' not in archive.read(item).replace(b'\x00',b''),'Unsupported workbook markup.')
   book=load_workbook(io.BytesIO(raw),read_only=True,keep_links=False)
   try:
    sheet=book.worksheets[0]
    sheet.reset_dimensions()
    for row in sheet.iter_rows(max_col=50,values_only=True):yield row
   finally:book.close()
  except Invalid:raise
  except Exception:raise Invalid('Use a valid .xlsx workbook without a password.')

def parse(d):
 def clean(v):
  return '' if v is None else str(v).strip()
 rows=read_file(d)
 header=[re.sub(r'[^a-z0-9]','',clean(v).lower()) for v in next(rows,[])]
 def col(*keys):
  found=[i for i,k in enumerate(header) if k in keys]
  require(len(found)<2,'Use only one column for each field.')
  return found[0] if found else None
 key=col('playerid','registrationid','regid','code','playercode','id','uniquenumber','uniqueid','registrationcode')
 score=col('score','marks','totalmarks','score100','marks100','scoreoutof100')
 grade=col('grade','manualgrade')
 require(key is not None and (score is not None or grade is not None),'First row must contain Player ID and Score or Grade.')
 result=[]
 seen=set()
 for i,row in enumerate(rows,2):
  require(i<=5001,'Split the file into batches of 5,000 rows.')
  def cell(j):return clean(row[j]) if j is not None and j<len(row) else ''
  if not cell(score) and not cell(grade):continue
  pid=cell(key).upper()
  if re.fullmatch('[0-9]{1,6}',pid):pid='TCTH'+pid.zfill(6)
  require(pid and pid not in seen,f'Row {i} has a missing or duplicate player ID.')
  seen.add(pid)
  try:result.append(dict(player=pid,score=mark(cell(score)),manual=label(cell(grade)),row=i))
  except Invalid as e:raise Invalid(f'Row {i} — {e}')
 require(result,'Fill in Score or Grade for at least one player.')
 return result

def attendance(db,d):
 """Mark one city per batch. Any stale entry cancels the entire transaction."""
 city=d['city']
 updates=d['rows']
 require(isinstance(updates,list) and 0<len(updates)<=5000,'Select 1–5,000 players.')
 roster=locked_roster(db,updates)
 changes=[]
 for item in updates:
  pid=item['player']
  state=item['state']
  require(state in ('Present','Absent','Unmarked'),'Check the selected players and attendance.')
  r=roster.get(pid)
  require(r and r['revision']==item['revision'] and city in r['trials'].split(', '),'Roster changed. Refresh before marking attendance.')
  marks=r['attendance']
  previous=marks.get(city,'Unmarked')
  if previous==state:continue
  if state=='Unmarked':marks.pop(city,None)
  else:marks[city]=state
  changes.append(dict(player=pid,value=marks,action='Trial attendance',details=f'{city} · {previous} → {state}'))
 apply_batch(db,'attendance',changes)
