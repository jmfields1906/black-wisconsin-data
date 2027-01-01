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

    def test_same_measure_score(self):
        """All 51 use the identical measures, rebuilt here from printed points."""
        R, pt = json.load(open(b.P("rules.json")))["inputs"], {}
        for x in rd("state_inputs.csv"): pt[x["code"], x["measure"]] = x["points_0_to_100"]
        S = rd("state_scores.csv"); self.assertEqual(len({s["same_measures_used"] for s in S}), 1)
        for s in S:
            parts = {}
            for k in s["same_measures_used"].split("; "): parts.setdefault(R[k]["part"], []).append(float(pt[s["code"], R[k]["name"]]))
            self.assertAlmostEqual(float(s["same_measures_score"]), sum(sum(v) / len(v) for v in parts.values()) / len(parts), delta=.11)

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
let r=choose(P,{a:3,b:0});a.equal(r.results[0].code,'Z');
r=choose(P,{a:1,b:3});a.equal(r.results[0].code,'Y');a.deepEqual(r.incomplete.map(x=>[x.code,x.missingTop[0]]),[['Z','b']]);
r=choose(P,{a:3,b:1});a.ok(!r.results.some(x=>x.code=='Z')&&!r.topGroup.some(x=>x.code=='Z'));a.deepEqual(r.incomplete[0].missing,['b']);a.equal(r.incomplete[0].missingTop.length,0);
a.equal(choose(P,{}).results.length,0);a.equal(D.us.places.length,51);a.ok(D.world.places.length>200);
for(const k of Object.keys(D.us.measures)){const w=Object.fromEntries(Object.keys(D.us.measures).map(m=>[m,1]));w[k]=3;const q=choose(D.us.places,w);
 a.equal(q.results.length+q.incomplete.length,51);for(const x of q.results)a.ok(D.us.places.find(p=>p.code==x.code).measures[k])}
a.equal(choose(D.world.places,{w_discrimination:3}).results.length,13);"""
        subprocess.run(["node", "-e", js], cwd=H, check=True)


if __name__ == "__main__":
    unittest.main()
