"""Offline checks of the saved files. Run after build_index.py: python -m unittest test_all"""
import csv, hashlib, json, math, os, shutil, subprocess, unittest
import build_index as b
H = b.HERE
rd = lambda n: list(csv.DictReader(open(os.path.join(H, n), encoding="utf-8")))


class T(unittest.TestCase):
    def test_rules_locked(self):
        for l in open(b.P("rules.sha256")):
            h, n = l.split(); self.assertEqual(h, hashlib.sha256(open(b.P(n), "rb").read()).hexdigest())

    def test_scores_rebuild_from_displayed_inputs(self):
        """Second route: recompute every published score from the printed points alone."""
        R, parts, prison = b.json.load(open(b.P("rules.json"))), {}, {}
        for x in rd("state_inputs.csv"):
            parts.setdefault((x["code"], x["index"][-1]), {}).setdefault(x["part"], []).append(None if x["points_0_to_100"] == "NOT SCORED" else float(x["points_0_to_100"]))
        for s in rd("state_scores.csv"):
            for ix, col in (("A", "index_a_material"), ("B", "index_b_safety_voice_ownership")):
                m = []
                for p in parts[s["code"], ix].values():
                    k = [v for v in p if v is not None]
                    m.append(sum(k) / len(k) if len(k) >= len(p) / 2 else None)
                if None in m: self.assertEqual(s[col], b.NA)
                else: self.assertAlmostEqual(float(s[col]), sum(m) / 3, delta=.11)
            if s["combined_50_50"] != b.NA:
                self.assertAlmostEqual(float(s["combined_50_50"]), math.sqrt(float(s["index_a_material"]) * float(s["index_b_safety_voice_ownership"])), delta=.11)

    def test_every_figure_has_source_period_population(self):
        for x in rd("state_inputs.csv"):
            self.assertTrue(x["link"].startswith("https://") and x["period"] and x["population"]); self.assertEqual(x["status"], "proposed")
        for x in rd("world_measures.csv"):
            self.assertTrue(x["link"].startswith("https://") and x["population"])
            self.assertTrue(x["year"] or x["value"] == b.NA)

    def test_all_states_present(self):
        self.assertEqual({x["code"] for x in rd("state_scores.csv")}, set(b.NAME))

    def test_national_average_never_called_black(self):
        for x in rd("world_measures.csv"):
            self.assertEqual("discriminated" in x["measure"], "African descent" in x["population"])

    def test_missing_is_not_zero(self):
        self.assertIsNone(b.index(b.json.load(open(b.P("rules.json"))), "B", {"homicide": 1, "prison": 1, "firms": 1}))

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_chooser(self):
        js = r"""const {choose}=require('./chooser.js'),a=require('assert'),D=require('./places.json');
const M=(p,m=1)=>({points:p,margin:m}),P=[{name:'X',code:'X',measures:{a:M(80),b:M(20)}},{name:'Y',code:'Y',measures:{a:M(40),b:M(90)}},{name:'Z',code:'Z',measures:{a:M(99)}}];
a.equal(choose(P,{a:3,b:0}).results[0].code,'Z');a.equal(choose(P,{a:1,b:3}).results[0].code,'Y');
a.deepEqual(choose(P,{a:1,b:3}).notEnough.map(x=>x.code),['Z']);a.equal(choose(P,{}).results.length,0);
a.deepEqual(choose(P,{a:3,b:1}).results.find(x=>x.code=='Z').missing,['b']);
const G=[{name:'X',code:'X',measures:{a:M(50),b:M(50),c:M(50)}},{name:'Z',code:'Z',measures:{a:M(99),b:M(99),c:M(99),e:M(99),f:M(99),g:M(99),h:M(99)}}],g=choose([G[0],{...G[1]}].map(p=>p.code=='X'?{...p,measures:{...p.measures,d:M(50),e:M(50),f:M(50),g:M(50),h:M(50)}}:p),{a:2,b:2,c:2,d:3,e:2,f:2,g:2,h:2});
a.deepEqual([g.results.map(x=>x.code),g.topGroup.map(x=>x.code),g.missingTop.map(x=>x.code),g.notEnough.length],[['X'],['X'],['Z'],0]);
a.equal(D.us.places.length,51);a.ok(D.world.places.length>200);
const w=choose(D.world.places,{w_discrimination:3});a.equal(w.results.length,13);
const u=choose(D.us.places,{homeowners:3,life:3,homicide:2});a.ok(u.results.length>40&&u.topGroup.length>=1);"""
        subprocess.run(["node", "-e", js], cwd=H, check=True)


if __name__ == "__main__":
    unittest.main()
