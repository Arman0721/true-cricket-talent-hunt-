"""Resolve server-side PostgreSQL settings without exposing credentials."""
from psycopg.conninfo import make_conninfo, conninfo_to_dict
from psycopg import ProgrammingError

class SetupRequired(Exception):
    pass

URL_KEYS = ('DATABASE_URL', 'POSTGRES_URL', 'DATABASE_URL_UNPOOLED',
            'POSTGRES_URL_NON_POOLING', 'NEON_DATABASE_URL', 'NEON_POSTGRES_URL',
            'NEON_DATABASE_URL_UNPOOLED', 'NEON_POSTGRES_URL_NON_POOLING',
            'STORAGE_DATABASE_URL', 'STORAGE_POSTGRES_URL', 'NEON_URL')
FIELDS = {
    'PG': ('PGHOST', 'PGDATABASE', 'PGUSER', 'PGPASSWORD', 'PGPORT'),
    'POSTGRES': ('POSTGRES_HOST', 'POSTGRES_DATABASE', 'POSTGRES_USER',
                 'POSTGRES_PASSWORD', 'POSTGRES_PORT'),
}
MISSING = 'Connect Neon PostgreSQL in Vercel Storage, enable Production and redeploy.'
INVALID = 'Check the PostgreSQL connection string in Vercel Environment Variables and redeploy.'


def connection_string(env):
    """Prefer an explicitly supplied URL. Do not try a different DB on auth failure."""
    for key in URL_KEYS:
        value = env.get(key, '').strip()
        if value:
            if value[0] in ("'", '"') and value[-1] == value[0]:
                value = value[1:-1].strip()
            return value
    for host, db, user, password, port in FIELDS.values():
        if all(env.get(key) for key in (host, db, user, password)):
            return make_conninfo(host=env[host], dbname=env[db], user=env[user],
                                 password=env[password], port=env.get(port) or '5432',
                                 sslmode=env.get('PGSSLMODE') or 'require')
    return None


def validated_dsn(value):
    try:
        params = conninfo_to_dict(value)
        if not params.get('host') or not params.get('dbname'):
            raise SetupRequired(INVALID)
        if params['host'].lower().endswith('.neon.tech'):
            if params.get('sslmode') not in ('require', 'verify-ca', 'verify-full'):
                return make_conninfo(value, sslmode='require')
        return value
    except (ProgrammingError, ValueError):
        raise SetupRequired(INVALID) from None
