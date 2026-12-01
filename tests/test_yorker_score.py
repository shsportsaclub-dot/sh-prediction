import os,sys,unittest
sys.path.insert(0,os.path.join(os.path.dirname(__file__),"..","app"))
import yorker_score as y
RAW={"data":{"match_id":"1","state":"live","title":"^m Match","teams":[{"name":"A","short":"A","batting":True,"innings":[{"score":"1/0","overs":"0.1","runs":1}]}],"now":{"runs":1},"batters":[],"bowler":{},"this_over":["1"],"last_overs":[],"last_ball":{"id":"1.1.1"}},"quota":{"remaining":9}}
class T(unittest.TestCase):
 def setUp(self):y._cache.clear();os.environ["YORKER_API_KEY"]="k";os.environ["YORKER_MATCH_IDS"]="1";self.n=0
 def test_cache_and_shape(self):
  def f(m,k):self.n+=1;return 200,RAW
  y._fetch=f;s1,b=y.score("1");s2,_=y.score("1")
  self.assertEqual((s1,s2,self.n),(200,200,1));self.assertNotIn("title",b);self.assertEqual(b["quota"]["remaining"],9)
 def test_guards(self):
  y._fetch=lambda m,k:self.fail("must not call upstream")
  self.assertEqual(y.score("abc")[0],400);self.assertEqual(y.score("2")[0],403)
  os.environ["YORKER_API_KEY"]="";self.assertEqual(y.score("1")[0],503)
class C(unittest.TestCase):
 def setUp(self):y._ccache.clear();os.environ["YORKER_API_KEY"]="k";os.environ["YORKER_MATCH_IDS"]="1"
 def test_commentary_shape_and_guards(self):
  calls=[]
  def f(m,k,part="score"):calls.append(part);return 200,{"data":{"match_id":"1","total":2,"commentary":[{"id":"1.1.1","type":"ball","text":"t","wicket":True,"dismissal":{"how":"caught","fielder":"F","scorecard":None}},{"id":"1.1.0","type":"over","text":"End","bowler_figures":{"overs":"1.0"}}]}}
  y._fetch=f;s1,b=y.commentary("1");y.commentary("1")
  self.assertEqual((s1,calls),(200,["commentary"]));self.assertEqual(b["lines"][0]["dismissal"]["fielder"],"F");self.assertNotIn("scorecard",b["lines"][0]["dismissal"])
  y._fetch=lambda *a,**k:self.fail("no upstream");self.assertEqual(y.commentary("2")[0],403);self.assertEqual(y.commentary("x")[0],400)
if __name__=="__main__":unittest.main()
