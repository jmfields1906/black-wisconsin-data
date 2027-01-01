/* Find the place that fits you. Uses places.json. Works in the page and in Node; keeps everything on the visitor's device.
   choose(places, weights): weights = {measure: 0..3} (0 = skip, 3 = matters most).
   A place needs data for at least 75% of what the visitor picked. What is missing is always listed.
   A place with no figure for something marked "matters most" is never a match. It is listed apart, in missingTop. */
function choose(places, weights) {
  const keys = Object.keys(weights).filter(k => weights[k] > 0);
  const total = keys.reduce((t, k) => t + weights[k], 0);
  if (!total) return { results: [], missingTop: [], notEnough: [], topGroup: [] };
  const results = [], missingTop = [], notEnough = [];
  for (const p of places) {
    const have = keys.filter(k => p.measures[k]), w = have.reduce((t, k) => t + weights[k], 0);
    const missing = keys.filter(k => !p.measures[k]);
    if (w / total < 0.75) { notEnough.push({ name: p.name, code: p.code, missing }); continue; }
    const fit = have.reduce((t, k) => t + weights[k] * p.measures[k].points, 0) / w;
    const known = have.every(k => p.measures[k].margin !== null);
    const margin = known ? Math.sqrt(have.reduce((t, k) => t + (weights[k] * p.measures[k].margin) ** 2, 0)) / w : null;
    (missing.some(k => weights[k] >= 3) ? missingTop : results).push({ name: p.name, code: p.code, fit, margin, missing, note: p.note || "" });
  }
  for (const list of [results, missingTop]) list.sort((a, b) => b.fit - a.fit || a.name.localeCompare(b.name));
  // Places too close to the leader to separate. World figures carry no margins, so a flat 5 points is used and must be labelled as our choice.
  const top = results[0];
  const topGroup = top ? results.filter(r => top.fit - r.fit <= (top.margin === null || r.margin === null ? 5 : Math.hypot(top.margin, r.margin))) : [];
  return { results, missingTop, notEnough, topGroup };
}
if (typeof module !== "undefined") module.exports = { choose };
