"""Recomputes the fingerprints printed in the preview. Needs Python 3 only.
python verify_fingerprints.py index.html [city_scores.csv or city_scores_draft_correction_1.csv]"""
import csv, hashlib, io, json, re, sys
h = lambda b: hashlib.sha256(b).hexdigest(); page = open(sys.argv[1], "rb").read()
data = re.search(rb'<script type="application/json" id="data">(.*?)</script>', page, re.S)[1]
said = {k: re.search(rb'id="sha-' + k.encode() + rb'">([0-9a-f]{64})<', page)[1].decode() for k in ("data", "file", "public")}
bad = h(data) != said["data"]; print("Data inside the page:", len(data), "bytes", h(data), "DOES NOT MATCH" if bad else "matches")
if len(sys.argv) > 2:
    f = open(sys.argv[2], "rb").read(); names = {said["file"]: "matches the full file", said["public"]: "matches the download"}; k = names.get(h(f)) or (names.get(h(f + b"\r\n")) and names[h(f + b"\r\n")] + ", but its final line break is missing"); bad |= not k
    print("Source file:", len(f), "bytes", h(f), k or "DOES NOT MATCH")
    R = {r["geoid"]: r for r in csv.DictReader(io.StringIO(f.decode("utf-8")))}; d = json.loads(data)["rows"]
    F = ("rank", "places_sharing_rank", "six_measure_score", "score_low", "score_high", "rank_low", "rank_high", "places_ranked", "black_alone")
    w = [x[2] for x in d if [str(v) for v in x[3:12]] != [R[x[2]][k] for k in F]]; miss = {g for g in R if R[g].get("eligible", R[g].get("ranked")) == "yes"} ^ {x[2] for x in d}
    bad |= bool(w or miss); print("Ranked places:", len(d), "| differing from the source file:", len(w), "| missing or extra:", len(miss))
sys.exit(bool(bad))
