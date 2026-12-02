import json, os, sqlite3, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'app'))

class BroadcastTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(':memory:'); self.c.row_factory=sqlite3.Row
    def tearDown(self): self.c.close()
    def module(self):
        import broadcast
        return broadcast
    def data(self, **kw):
        return dict(dict(title='Hapur friendly',sport='S001',home='SH Sports',away='Visitors',
            playback_url='https://video.example.com/hapur/index.m3u8',source='SH ground camera',
            rights_confirmed=True), **kw)
    def test_public_reads_do_not_need_schema_writes(self):
        b=self.module();self.c.execute('PRAGMA query_only=ON')
        self.assertEqual(b.list_broadcasts(self.c),[])
        self.assertIsNone(b.read(self.c,'unknown'))
    def test_disk_full_returns_storage_error(self):
        b=self.module()
        class Handler:
            def admin_ok(self):return True
            def body(inner):return self.data()
            def sendj(inner,status,payload):inner.result=(status,payload)
        h=Handler()
        c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
        c.execute('PRAGMA max_page_count=1')
        b.route(h,'POST','/admin/broadcasts',lambda:c)
        self.assertEqual(h.result[0],503)
        self.assertIn('storage',h.result[1]['error'].lower())

    def test_unconfigured_empty_is_not_live(self):
        b=self.module(); self.assertEqual(b.list_broadcasts(self.c),[])
    def test_roundtrip_disabled_and_no_secrets(self):
        b=self.module(); r=b.save(self.c,self.data()); self.assertEqual(r['state'],'configured')
        self.assertEqual(len(b.list_broadcasts(self.c)),1)
        r=b.save(self.c,self.data(id=r['id'],enabled=False))
        self.assertEqual(r['state'],'disabled'); self.assertIsNone(r['playback_url'])
        self.assertEqual(b.list_broadcasts(self.c,admin=True)[0]['playback_url'],'https://video.example.com/hapur/index.m3u8')
        self.assertNotIn('publish_password',json.dumps(r))
    def test_url_and_rights_validation(self):
        b=self.module()
        for url in ['http://x.test/live.m3u8','javascript:alert(1)','https://user:secret@x.test/a.m3u8','https://x.test/a#key','https://127.0.0.1/a','https://x.test/a\n']:
            with self.subTest(url=url),self.assertRaises(ValueError):b.save(self.c,self.data(playback_url=url))
        for bad in [dict(rights_confirmed=False),dict(rights_confirmed='true'),dict(sport='S999'),dict(enabled='false'),dict(match_id='bad'),dict(match_id=10**100),dict(score_delay_seconds=121),dict(title={})]:
            with self.subTest(bad=bad),self.assertRaises(ValueError):b.save(self.c,self.data(**bad))
    def test_manual_scores_preserve_unknown(self):
        b=self.module();r=b.save(self.c,self.data(sport='S002'))
        self.assertIsNone(r['score'])
        r=b.save(self.c,self.data(id=r['id'],sport='S002',score={'home':'2','away':'1','period':'65 min'}))
        self.assertEqual(r['score']['source'],'manual');self.assertEqual(r['score']['home'],'2')
    def test_linked_cricket_score_is_actual_innings(self):
        b=self.module()
        self.c.executescript("CREATE TABLE matches(id INTEGER PRIMARY KEY,home_team_id,away_team_id,status); CREATE TABLE teams(id INTEGER PRIMARY KEY,name); CREATE TABLE innings(match_id,innings_no,batting_team_id,runs,wickets,legal_balls); INSERT INTO matches VALUES(9,1,2,'live'); INSERT INTO teams VALUES(1,'A'),(2,'B'); INSERT INTO innings VALUES(9,1,1,42,2,35);")
        with self.assertRaises(ValueError):b.save(self.c,self.data(match_id=10**100))
        r=b.save(self.c,self.data(match_id=9))
        self.assertEqual(r['score']['innings'][0]['overs'],'5.5');self.assertEqual(r['score']['innings'][0]['runs'],42)
        self.c.execute('UPDATE innings SET runs=48 WHERE match_id=9')
        self.assertEqual(b.read(self.c,r['id'])['score']['innings'][0]['runs'],48)
    def test_linked_animation_uses_received_ball_event(self):
        b=self.module()
        self.c.executescript("CREATE TABLE matches(id INTEGER PRIMARY KEY,home_team_id,away_team_id,status); CREATE TABLE teams(id INTEGER PRIMARY KEY,name); CREATE TABLE innings(match_id,innings_no,batting_team_id,runs,wickets,legal_balls); CREATE TABLE ball_events(id INTEGER PRIMARY KEY,match_id,runs_bat,extras,is_wicket); INSERT INTO matches VALUES(9,1,2,'live'); INSERT INTO teams VALUES(1,'A'),(2,'B'); INSERT INTO innings VALUES(9,1,1,6,0,1); INSERT INTO ball_events VALUES(1,9,6,0,0);")
        r=b.save(self.c,self.data(match_id=9))
        self.assertEqual(r['score']['event'],'SIX')
        self.assertEqual(r['score']['event_id'],'ball:1')

    def test_invalid_match_and_missing_broadcast(self):
        b=self.module()
        with self.assertRaises(ValueError):b.save(self.c,self.data(match_id=999))
        self.assertIsNone(b.read(self.c,'unknown'))
    def test_bad_score_and_long_strings_rejected(self):
        b=self.module()
        for value in [dict(score=[]),dict(score={'home':'x'*81}),dict(home='x'*121),dict(id='../a'),dict(id=25),dict(score_delay_seconds=True)]:
            with self.subTest(value=value),self.assertRaises(ValueError):b.save(self.c,self.data(**value))

if __name__=='__main__':unittest.main()

class BroadcastHTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import main, threading
        from http.server import ThreadingHTTPServer
        cls.main=main; cls.old_db=main.DB;cls.old_token=main.TOKEN
        cls.tmp=tempfile.TemporaryDirectory();main.DB=cls.tmp.name+'/broadcast.db';main.TOKEN='broadcast-test-admin'
        cls.srv=ThreadingHTTPServer(('127.0.0.1',0),main.H)
        threading.Thread(target=cls.srv.serve_forever,daemon=True).start()
        cls.base='http://127.0.0.1:%d'%cls.srv.server_port
    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown();cls.srv.server_close();cls.main.DB=cls.old_db;cls.main.TOKEN=cls.old_token;cls.tmp.cleanup()
    def request(self,path,payload=None,token=None):
        import urllib.request, urllib.error
        headers={'Content-Type':'application/json'}
        if token:headers['X-Admin-Token']=token
        req=urllib.request.Request(self.base+path,data=json.dumps(payload).encode() if payload is not None else None,headers=headers)
        try:
            with urllib.request.urlopen(req) as r:return r.status,json.loads(r.read())
        except urllib.error.HTTPError as r:return r.code,json.loads(r.read())
    def test_write_requires_admin_and_persists(self):
        d=dict(title='Football',home='A',away='B',sport='S002',source='Own camera',rights_confirmed=True,playback_url='https://media.example.com/live/index.m3u8')
        self.assertEqual(self.request('/admin/broadcasts',d)[0],403)
        self.assertEqual(self.request('/admin/broadcasts',d,'wrong')[0],403)
        status,r=self.request('/admin/broadcasts',d,'broadcast-test-admin');self.assertEqual(status,200,r)
        self.assertEqual(self.request('/api/broadcasts/'+r['id'])[1]['title'],'Football')
        self.assertEqual(self.request('/admin/broadcasts')[0],403)
        self.assertEqual(self.request('/api/broadcasts',d)[0],405)
        self.assertEqual(self.request('/api/broadcasts/missing')[0],404)
        self.assertEqual(self.request('/admin/broadcasts',[],'broadcast-test-admin')[0],400)
        self.assertEqual(self.request('/admin/broadcasts',dict(d,match_id=10**100,sport='S001'),'broadcast-test-admin')[0],400)
    def test_empty_token_does_not_authorize(self):
        old=self.main.TOKEN;self.main.TOKEN=''
        try:self.assertEqual(self.request('/admin/broadcasts')[0],403)
        finally:self.main.TOKEN=old
