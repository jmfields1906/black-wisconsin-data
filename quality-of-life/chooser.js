/* Find the places that fit you. Uses places.json. Works in the page and in Node; keeps everything on the visitor's device.
   choose(places, weights): weights = {measure: 0..3} (0 = skip, 1 = a little, 2 = important, 3 = matters most).
   results     places with every measure the visitor picked, so they are compared on the same things
   topGroup    the results too close to the leader to separate
   incomplete  places missing something the visitor picked: shown separately, those missing a "matters most" measure last, never ranked
               missingTop lists any missing measure marked "matters most" */
function choose(places, weights) {
  const keys = Object.keys(weights).filter(k => weights[k] > 0);
  const total = keys.reduce((t, k) => t + weights[k], 0);
  if (!total) return { results: [], topGroup: [], incomplete: [] };
  const results = [], incomplete = [];
  for (const p of places) {
    const missing = keys.filter(k => !p.measures[k]);
    if (missing.length) {
      incomplete.push({ name: p.name, code: p.code, missing, missingTop: missing.filter(k => weights[k] === 3), note: p.note || "" });
      continue;
    }
    const fit = keys.reduce((t, k) => t + weights[k] * p.measures[k].points, 0) / total;
    const known = keys.every(k => p.measures[k].margin !== null);
    const margin = known ? Math.sqrt(keys.reduce((t, k) => t + (weights[k] * p.measures[k].margin) ** 2, 0)) / total : null;
    results.push({ name: p.name, code: p.code, fit, margin, note: p.note || "" });
  }
  results.sort((a, b) => b.fit - a.fit || a.name.localeCompare(b.name));
  incomplete.sort((a, b) => a.missingTop.length - b.missingTop.length || a.name.localeCompare(b.name));
  // World figures carry no margins, so a flat 5 points is used there and must be labelled as our choice.
  const top = results[0];
  const topGroup = top ? results.filter(r => top.fit - r.fit <= (top.margin === null || r.margin === null ? 5 : Math.hypot(top.margin, r.margin))) : [];
  return { results, topGroup, incomplete };
}
if (typeof module !== "undefined") module.exports = { choose };
