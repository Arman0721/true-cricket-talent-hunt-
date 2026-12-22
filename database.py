import fcntl,time,os,sys,subprocess,sqlite3,secrets
from pathlib import Path
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'vendor'))
import psycopg
from psycopg.rows import dict_row
folder=Path(os.getenv('PG_WORK',str(root/'.pg'))).resolve()
binpath=root/'vendor/pgserver/pginstall/bin'
from neon_config import connection_string,validated_dsn,SetupRequired,MISSING
dsn=connection_string(os.environ)

def start():
 if dsn:return
 if os.environ.get('VERCEL'):
  raise SetupRequired(MISSING)
 with open(str(folder)+'.startup.lock','a') as gate:
  fcntl.flock(gate,fcntl.LOCK_EX)
  _start()

def _start():
 folder.mkdir(mode=0o700,exist_ok=True)
 if not (folder/'PG_VERSION').exists():
  subprocess.run([binpath/'initdb','-D',folder,'-U','cricket','--auth-local=trust','--auth-host=reject','--encoding=UTF8','--locale=C'],check=True,stdout=subprocess.DEVNULL)
  with (folder/'postgresql.conf').open('a') as f:
   f.write(f"\nlisten_addresses = ''\nunix_socket_directories = '{folder}'\nunix_socket_permissions = 0700\ntimezone='UTC'\n")
 ctl=[binpath/'pg_ctl','-D',folder]
 # A preview restart can change PID namespaces. Probe the socket first.
 probe=[binpath/'pg_isready','-q','-h',folder,'-U','cricket','-d','postgres']
 for _ in range(30):
  state=subprocess.run(probe).returncode
  if state==0:return
  if state==2:
   subprocess.run(ctl+['-l',folder/'database.log','-w','start'],check=True)
   return
  time.sleep(.5)
 raise RuntimeError('PostgreSQL did not become ready')
def connect():
 if dsn:
  # Transaction poolers can switch connections between requests.
  return psycopg.connect(validated_dsn(dsn),row_factory=dict_row,connect_timeout=12,prepare_threshold=None)
 return psycopg.connect(host=str(folder),user='cricket',dbname='postgres',row_factory=dict_row,connect_timeout=4)
class DB:
 def __init__(self):
  try:self.conn=connect()
  except psycopg.OperationalError:
   if dsn:raise
   start()
   self.conn=connect()
 def __enter__(self):return self
 def __exit__(self,typ,*_):
  if not typ:self.conn.commit()
 def commit(self):self.conn.commit()
 def close(self):self.conn.close()
 def execute(self,q,args=()):
  return self.conn.execute(q.replace('?','%s'),args)
def uid(conn):
 for _ in range(100):
  candidate=f'TCTH{secrets.randbelow(1000000):06d}'
  if conn.execute("insert into issued_ids(player) values(%s) on conflict do nothing returning player",(candidate,)).fetchone():
   return candidate
 raise RuntimeError('Unable to reserve a registration ID')
def request_tables(db):
 # Keep retry receipts and login limits across separate Vercel workers.
 if db.execute("select to_regclass('tcth_refunds') is not null and to_regclass('tcth_phonepe_orders') is not null and to_regclass('tcth_live_payments') is not null and to_regclass('tcth_submissions') is not null and to_regclass('tcth_login_limits') is not null as done").fetchone()['done']:
  return
 db.execute("""create table if not exists tcth_submissions(
   request_key text primary key, payload_hash text not null,
   player text not null references registrations(player) on delete cascade);
  create table if not exists tcth_login_limits(
   client_key text primary key, failures integer not null, expires_at timestamptz not null);
  create table if not exists tcth_phonepe_orders(
   id text primary key,player text not null references registrations(player) on update cascade,
   merchant text not null,provider_id text unique not null,transaction_id text unique,method text,
   amount integer not null check(amount>0),url text,expire_at timestamptz not null,
   state text not null default 'Pending' check(state in ('Pending','Approved','Failed','Mismatch')),
   created timestamptz not null default now(),updated timestamptz not null default now(),checked timestamptz);
  create unique index if not exists tcth_one_phonepe on tcth_phonepe_orders(player) where state in ('Pending','Mismatch');
  alter table tcth_phonepe_orders enable row level security;
  create table if not exists tcth_live_payments(
   payment_id text primary key, player text not null references registrations(player) on update cascade on delete cascade,
   provider text not null check(provider in ('direct','youpi')),
   amount integer not null check(amount>0), upi text not null, payee text not null,
   state text not null check(state in ('Open','Under review','Verified','Rejected','Superseded')),
   utr text, uri text not null, snapshot jsonb, created timestamptz not null default now(),
   updated timestamptz not null default now());
  create index if not exists tcth_payment_player on tcth_live_payments(player,created desc);
  create unique index if not exists tcth_payment_open on tcth_live_payments(player,provider,upi,amount) where state='Open';
  alter table tcth_live_payments enable row level security;
  alter table tcth_submissions enable row level security;
  alter table tcth_login_limits enable row level security;""")
 if not db.execute("select to_regclass('tcth_refunds') as ready").fetchone()['ready']:
  db.execute("""alter table tcth_live_payments drop constraint if exists tcth_live_payments_provider_check;
   alter table tcth_live_payments add constraint tcth_live_payments_provider_check
       check(provider in ('direct','youpi','bank'));
   create table tcth_refunds(
    id bigserial primary key, player text not null references registrations(player) on update cascade on delete cascade,
    amount integer not null check(amount>0),reason text not null,source text not null,
    state text not null default 'Requested' check(state in ('Requested','Approved','Declined','Returned')),
    reference text unique,method text,created timestamptz not null default now(),
    approved_at timestamptz,updated timestamptz not null default now(),
    check((state='Returned')=(reference is not null)));
   create index tcth_refund_player on tcth_refunds(player);
   create unique index tcth_refund_active on tcth_refunds(player) where state in ('Requested','Approved');
   alter table tcth_refunds enable row level security;""")

def init(initial_settings):
 start()
 with DB().conn as db:
  if dsn:
   # Serialize first setup across cold starts and skip repeated DDL on warm schemas.
   db.execute("select pg_advisory_xact_lock(736901126)")
   tables=('tcth_admin_sessions','registrations','issued_ids','media','settings','history')
   if db.execute('select bool_and(to_regclass(name) is not null) as ready from unnest(%s::text[]) t(name)',(list(tables),)).fetchone()['ready']:
    if db.execute('select 1 from settings limit 1').fetchone():
     request_tables(db)
     return
  db.execute("""create table if not exists tcth_admin_sessions(
   token_hash text primary key, expires_at timestamptz not null);
  create table if not exists settings(id integer primary key,config text,salt text,secret text);
  create table if not exists media(name text primary key,kind text,data bytea);
  create table if not exists registrations(id bigserial primary key,player text unique not null,name text,phone text,email text,state text,trials text,role text,fee integer,status text default 'New',created timestamp default current_timestamp,payment text default 'Unpaid',utr text,note text default '',verified timestamp,archived boolean default false,payee text default '');
  alter table registrations add column if not exists source text default 'Website';
  alter table registrations add column if not exists payment_method text default '';
  alter table registrations add column if not exists receipt text default '';
  alter table registrations add column if not exists trial_result jsonb;
  alter table registrations add column if not exists attendance jsonb not null default '{}';
  alter table registrations add column if not exists payment_plan text not null default 'legacy';
  alter table registrations add column if not exists token_fee integer not null default 0;
  alter table registrations add column if not exists ground_paid_at timestamp;
  alter table registrations add column if not exists ground_method text default '';
  alter table registrations add column if not exists ground_ref text default '';
  alter table registrations add column if not exists shirt_at timestamp;
  create unique index if not exists unique_ground_upi on registrations(ground_ref) where ground_method='UPI';
  create index if not exists active_player_phone on registrations(phone) where not archived;
  create table if not exists issued_ids(player text primary key);
  insert into issued_ids select player from registrations on conflict do nothing;
  create unique index if not exists unique_paid on registrations(utr) where payment='Verified';
  create table if not exists history(id bigserial primary key,created timestamp default current_timestamp,action text,player text,details text);
  """)
  request_tables(db)
  for table in ('registrations','issued_ids','history','settings','media','tcth_admin_sessions'):
   db.execute('alter table '+table+' enable row level security')
  if not db.execute('select 1 from settings').fetchone():
   source=os.getenv('DB_FILE')
   if source:
    if not Path(source).is_file():
     raise RuntimeError('DB_FILE must point to an existing legacy SQLite database.')
    from contextlib import closing
    with closing(sqlite3.connect(Path(source).resolve().as_uri()+'?mode=ro',uri=True)) as old:
     old.row_factory=sqlite3.Row
     for r in old.execute('select * from settings'):db.execute('insert into settings values(%s,%s,%s,%s)',tuple(r))
     for r in old.execute('select * from media'):db.execute('insert into media values(%s,%s,%s)',tuple(r))
     for r in old.execute('select name,phone,email,state,trials,role,fee,status,created from registrations'):
      db.execute('insert into registrations(player,name,phone,email,state,trials,role,fee,status,created) values(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',(uid(db),*r))
   else:
    db.execute('insert into settings values(1,%s,%s,%s)',initial_settings())

def backup():
 from datetime import datetime,timezone
 directory=folder.parent/(folder.name+'-backups')
 directory.mkdir(mode=0o700,exist_ok=True)
 dest=directory/(datetime.now(timezone.utc).strftime('%Y-%m-%d')+'.dump')
 if dest.exists():return
 tmp=dest.with_suffix('.tmp')
 subprocess.run([binpath/'pg_dump','-h',folder,'-U','cricket','-Fc','-f',tmp,'postgres'],check=True,timeout=120)
 tmp.chmod(0o600)
 tmp.replace(dest)
 for old in sorted(directory.glob('????-??-??.dump'))[:-14]:old.unlink()
def periodic_backup():
 import time,traceback
 while True:
  try:backup()
  except Exception:traceback.print_exc()
  time.sleep(3600)
