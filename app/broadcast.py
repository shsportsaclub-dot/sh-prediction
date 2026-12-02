"""Broadcast metadata only: the external media origin transports video, never this web process."""
import datetime
import ipaddress
import json
import re
import secrets
import sqlite3
from urllib.parse import urlsplit


def stamp():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def ensure(c):
    c.execute('''CREATE TABLE IF NOT EXISTS sh_broadcasts(
        id TEXT PRIMARY KEY, title TEXT NOT NULL, sport TEXT NOT NULL,
        home TEXT NOT NULL, away TEXT NOT NULL, match_id INTEGER,
        playback_url TEXT NOT NULL, source TEXT NOT NULL, enabled INTEGER NOT NULL,
        score_json TEXT, score_delay_seconds INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL, updated_at TEXT NOT NULL)''')


def text(d, key, limit, required=False):
    v = d.get(key, '')
    if not isinstance(v, str) or len(v) > limit or any(ord(ch) < 32 for ch in v):
        raise ValueError('invalid ' + key)
    v = v.strip()
    if required and not v:
        raise ValueError(key + ' required')
    return v


def validate_url(value):
    if not isinstance(value, str) or len(value) > 4096 or value != value.strip() or any(ord(ch) < 33 for ch in value):
        raise ValueError('HTTPS playback URL required')
    try:
        u = urlsplit(value)
        host = u.hostname
        port = u.port
        if u.scheme != 'https' or not host or u.username is not None or u.password is not None or u.fragment:
            raise ValueError()
        if host.lower() == 'localhost' or host.lower().endswith(('.local', '.localhost')):
            raise ValueError()
        try:
            addr = ipaddress.ip_address(host)
        except ValueError:
            if '.' not in host or not re.fullmatch(r'[A-Za-z0-9.-]+', host):
                raise ValueError()
        else:
            if not addr.is_global:
                raise ValueError()
    except (ValueError, TypeError):
        raise ValueError('public HTTPS playback URL without embedded credentials required') from None
    return value


def save(c, d):
    if not isinstance(d, dict):
        raise ValueError('object required')
    if d.get('rights_confirmed') is not True:
        raise ValueError('confirm permission to broadcast this video')
    bid = d.get('id') or secrets.token_hex(8)
    if not isinstance(bid, str) or not re.fullmatch(r'[a-z0-9-]{1,64}', bid):
        raise ValueError('invalid broadcast id')
    title = text(d, 'title', 160, True)
    home, away = text(d, 'home', 120, True), text(d, 'away', 120, True)
    source = text(d, 'source', 300, True)
    sport = d.get('sport')
    if not isinstance(sport, str) or not re.fullmatch(r'S\d{3}', sport) or not 1 <= int(sport[1:]) <= 45:
        raise ValueError('sport must be S001 through S045')
    url = validate_url(d.get('playback_url'))
    enabled = d.get('enabled', True)
    delay = d.get('score_delay_seconds', 0)
    if type(enabled) is not bool or type(delay) is not int or not 0 <= delay <= 120:
        raise ValueError('enabled must be boolean; score delay must be 0..120 seconds')
    mid = d.get('match_id')
    if mid is not None:
        if type(mid) is not int or not 1 <= mid <= 9223372036854775807 or sport != 'S001':
            raise ValueError('linked cricket match_id must be a positive integer')
        if not c.execute("SELECT 1 FROM sqlite_master WHERE name='matches'").fetchone() or not c.execute('SELECT 1 FROM matches WHERE id=?', (mid,)).fetchone():
            raise ValueError('linked match not found')
    score = d.get('score')
    if score is not None:
        if not isinstance(score, dict) or mid is not None:
            raise ValueError('manual score object only allowed without linked match')
        score = {key: text(score, key, 80) for key in ('home', 'away', 'period', 'event')}
        if score['event'] not in ('', 'FOUR', 'SIX', 'WICKET', 'GOAL', 'POINT'):
            raise ValueError('invalid score event')
        score.update(source='manual', updated_at=stamp())
    ensure(c)
    old = c.execute('SELECT created_at FROM sh_broadcasts WHERE id=?', (bid,)).fetchone()
    at = stamp()
    c.execute('''INSERT INTO sh_broadcasts VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(id) DO UPDATE SET title=excluded.title,sport=excluded.sport,
        home=excluded.home,away=excluded.away,match_id=excluded.match_id,
        playback_url=excluded.playback_url,source=excluded.source,enabled=excluded.enabled,
        score_json=excluded.score_json,score_delay_seconds=excluded.score_delay_seconds,
        updated_at=excluded.updated_at''',
        (bid,title,sport,home,away,mid,url,source,int(enabled),json.dumps(score) if score else None,delay,old[0] if old else at,at))
    return read(c, bid)


def linked_score(c, mid):
    # Missing score tables or a removed match means unknown, never 0/0.
    tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not {'innings','teams','matches'} <= tables or not c.execute('SELECT 1 FROM matches WHERE id=?',(mid,)).fetchone():
        return None
    inns = []
    for r in c.execute('''SELECT i.*, t.name team FROM innings i JOIN teams t ON t.id=i.batting_team_id
                          WHERE i.match_id=? ORDER BY i.innings_no''', (mid,)):
        inns.append(dict(team=r['team'],runs=r['runs'],wickets=r['wickets'],
                         overs='%d.%d' % divmod(r['legal_balls'],6),innings_no=r['innings_no']))
    if not inns:
        return None
    out = dict(source='SH innings', innings=inns)
    if 'ball_events' in tables:
        event = c.execute('SELECT id,runs_bat,is_wicket FROM ball_events WHERE match_id=? ORDER BY id DESC LIMIT 1',(mid,)).fetchone()
        if event:
            out['event'] = 'WICKET' if event['is_wicket'] else {4:'FOUR',6:'SIX'}.get(event['runs_bat'],'')
            out['event_id'] = 'ball:' + str(event['id'])
    return out


def present(c, r, admin=False):
    d = dict(r)
    d['enabled'] = bool(d['enabled'])
    d['state'] = 'configured' if d['enabled'] else 'disabled'
    d['score'] = linked_score(c, d['match_id']) if d['match_id'] else json.loads(d['score_json'] or 'null')
    del d['score_json']
    if not d['enabled'] and not admin:
        d['playback_url'] = None
    d['watch_url'] = '/watch?broadcast=' + d['id']
    d['overlay_url'] = '/broadcast-overlay?broadcast=' + d['id']
    return d


def read(c, bid):
    if not c.execute("SELECT 1 FROM sqlite_master WHERE name='sh_broadcasts'").fetchone():
        return None
    r = c.execute('SELECT * FROM sh_broadcasts WHERE id=?', (bid,)).fetchone()
    return present(c, r) if r else None


def list_broadcasts(c, admin=False):
    if not c.execute("SELECT 1 FROM sqlite_master WHERE name='sh_broadcasts'").fetchone():
        return []
    return [present(c, r, admin=admin) for r in c.execute('SELECT * FROM sh_broadcasts '+('' if admin else 'WHERE enabled=1 ')+'ORDER BY updated_at DESC, id LIMIT 200')]


def route(h, method, path, db_fn):
    """Return True once handled; existing admin token remains the authority."""
    public = re.fullmatch(r'/api/broadcasts(?:/([a-z0-9-]{1,64}))?', path)
    admin = path == '/admin/broadcasts'
    if not public and not admin:
        return False
    if admin and not h.admin_ok():
        h.sendj(403, {'error':'admin token required'}); return True
    if method not in (('GET','POST') if admin else ('GET',)):
        h.sendj(405, {'error':'method not allowed'}); return True
    c = None
    try:
        c = db_fn()
        if method == 'POST':
            out = save(c, h.body())
            c.execute('INSERT INTO audit_logs(action,payload,created_at) VALUES(?,?,?)',
                      ('broadcast.save',json.dumps({'id':out['id'],'source':out['source'],'enabled':out['enabled'],'rights_confirmed':True}),stamp()))
        elif admin or not public.group(1):
            from pathlib import Path
            out = {'items':list_broadcasts(c,admin=admin), 'sports':json.loads(Path(__file__).with_name('schedule_sports.json').read_text())}
        else:
            out = read(c,public.group(1))
            if out is None:
                h.sendj(404, {'error':'broadcast not found'}); return True
        c.commit()
        h.sendj(200, out)
    except (ValueError, TypeError) as exc:
        if c is not None: c.rollback()
        h.sendj(400, {'error':str(exc)})
    except sqlite3.Error as exc:
        if c is not None: c.rollback()
        full = getattr(exc, 'sqlite_errorcode', None) == sqlite3.SQLITE_FULL
        h.sendj(503, {'error': 'Server storage is full. Broadcast settings cannot be saved until capacity is restored.' if full else 'Broadcast storage is unavailable. Try again after the administrator restores database access.'})
    finally:
        if c is not None: c.close()
    return True
