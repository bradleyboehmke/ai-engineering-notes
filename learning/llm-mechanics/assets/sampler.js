// Shared temperature / top-p explorer. Takes real, recorded next-token logits
// and shows the distribution you'd actually sample from as the learner moves
// temperature and top-p. "Draw 20" samples from it, so the spread is visible.
//
// Markup:
//
// <div class="sampler">
//   <script type="application/json">
//   { "source": "SmolLM2-360M-Instruct, first output token, recorded 2026-11-29",
//     "vocab": 49152,                                       // optional: vocabulary size
//     "distributions": [
//       { "label": "Capital of Australia",
//         "prompt": "Name the capital city of Australia. ...",
//         "tokens": [["Can", 14.31], ["S", 14.19], ...],   // top-N [token, logit]
//         "restGrid": [0.1, 0.2, ..., 2.0],                  // temperatures
//         "rest": [0.0, 0.0, ..., 0.71],                     // exact mass of all other tokens at each T
//         "gloss": {"Can": "Can you please…", "S": "Sydney"} }  // optional: where each
//                                                      token leads, e.g. greedy from there
//     ] }
//   </script>
// </div>
//
// Produce the data with `experiments/sampling.py --dump file.json`. The top-N
// tokens' relative probabilities are exact at any temperature; the mass of the
// rest of the vocabulary comes from the recorded grid (temperature snaps to
// 0.1). When top-p reaches into that rest, it's shown as one bucket.
(function () {
  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }
  function pct(p) {
    if (p === 0) return "0%";
    if (p < 0.001) return "<0.1%";
    return (100 * p).toFixed(p < 0.1 ? 1 : 0) + "%";
  }
  const SHOW = 10;
  // Make leading spaces and newlines visible; leave everything else as is.
  function show(tok) {
    if (tok === "") return "␣";
    return tok.replace(/\n/g, "⏎").replace(/^ /, "␣");
  }

  // Distribution after temperature, over the top-N tokens plus one "rest" bucket.
  function shaped(d, t) {
    const n = d.tokens.length;
    if (t === 0) {
      const p = new Array(n).fill(0); p[0] = 1;
      return { p: p, rest: 0 };
    }
    const k = d.restGrid.reduce(function (best, g, i) {
      return Math.abs(g - t) < Math.abs(d.restGrid[best] - t) ? i : best;
    }, 0);
    const rest = d.rest[k];
    const max = d.tokens[0][1];
    const z = d.tokens.map(function (x) { return Math.exp((x[1] - max) / t); });
    const s = z.reduce(function (a, b) { return a + b; }, 0);
    return { p: z.map(function (x) { return (1 - rest) * x / s; }), rest: rest };
  }

  // Top-p: keep the smallest top set whose mass reaches p, then renormalise.
  function nucleus(sh, topP) {
    const keep = [], kept = { p: [], rest: 0 };
    let cum = 0, restIn = false;
    sh.p.forEach(function (x, i) {
      const inside = cum < topP;
      keep.push(inside); if (inside) cum += x;
    });
    // The rest of the vocabulary ranks below every top-N token, so the nucleus
    // takes only as much of it as it needs to reach p.
    let restKept = 0;
    if (cum < topP && sh.rest > 0) { restIn = true; restKept = Math.min(sh.rest, topP - cum); cum += restKept; }
    const total = cum || 1;
    kept.p = sh.p.map(function (x, i) { return keep[i] ? x / total : 0; });
    kept.rest = restKept / total;
    return { dist: kept, keep: keep, restIn: restIn, size: keep.filter(Boolean).length };
  }

  function draw(dist, n) {
    const counts = {};
    for (let j = 0; j < n; j++) {
      let r = Math.random(), hit = "(another token)";
      for (let i = 0; i < dist.labels.length; i++) {
        r -= dist.p[i];
        if (r < 0) { hit = dist.labels[i]; break; }
      }
      counts[hit] = (counts[hit] || 0) + 1;
    }
    return Object.keys(counts).sort(function (a, b) { return counts[b] - counts[a]; })
      .map(function (k) { return [k, counts[k]]; });
  }

  document.querySelectorAll(".sampler").forEach(function (box) {
    const data = JSON.parse(box.querySelector("script").textContent);
    let cur = 0, t = 1, topP = 1;

    const tabs = el("div", "sampler-tabs");
    const prompt = el("p", "sampler-prompt");
    const controls = el("div", "sampler-controls");
    function slider(label, min, max, step, value, onInput) {
      const wrap = el("label", "sampler-field");
      const head = el("span", null, label);
      const val = el("b", "sampler-val");
      const input = document.createElement("input");
      input.type = "range"; input.min = min; input.max = max; input.step = step; input.value = value;
      input.addEventListener("input", function () { onInput(Number(input.value)); render(); });
      head.appendChild(val); wrap.appendChild(head); wrap.appendChild(input);
      controls.appendChild(wrap);
      return val;
    }
    const tVal = slider("Temperature ", 0, 2, 0.1, t, function (v) { t = Math.round(v * 10) / 10; });
    const pVal = slider("Top-p ", 0.05, 1, 0.05, topP, function (v) { topP = Math.round(v * 100) / 100; });
    const bars = el("div", "dist");
    const stats = el("p", "sampler-stats");
    const drawBtn = el("button", "stepper-next", "Draw 20 first tokens");
    const drawn = el("div", "tokens sampler-drawn");
    const foot = el("p", "stepper-foot", data.source);

    data.distributions.forEach(function (d, i) {
      const b = el("button", "sampler-tab", d.label);
      b.addEventListener("click", function () { cur = i; drawn.textContent = ""; render(); });
      tabs.appendChild(b);
    });
    if (data.distributions.length > 1) box.appendChild(tabs);
    [prompt, controls, bars, stats, drawBtn, drawn, foot].forEach(function (x) { box.appendChild(x); });

    let last = null;
    function render() {
      const d = data.distributions[cur];
      Array.from(tabs.children).forEach(function (b, i) { b.classList.toggle("on", i === cur); });
      prompt.textContent = "Prompt: " + d.prompt;
      tVal.textContent = t === 0 ? "0 (greedy)" : t.toFixed(1);
      pVal.textContent = topP >= 1 ? "1 (off)" : topP.toFixed(2);

      const sh = shaped(d, t);
      const nu = nucleus(sh, topP);
      const gloss = d.gloss || {};
      bars.textContent = "";
      d.tokens.slice(0, SHOW).forEach(function (x, i) {
        const row = el("div", "dist-row" + (nu.keep[i] ? "" : " cut"));
        row.appendChild(el("span", "dist-tok", show(x[0])));
        if (gloss[x[0]]) row.appendChild(el("span", "dist-gloss", "→ " + gloss[x[0]]));
        const track = el("div", "dist-track"), bar = el("div", "dist-bar");
        bar.style.width = (100 * nu.dist.p[i]) + "%";
        track.appendChild(bar); row.appendChild(track);
        row.appendChild(el("span", "dist-p", nu.keep[i] ? pct(nu.dist.p[i]) : "cut"));
        bars.appendChild(row);
      });
      const hidden = nu.dist.p.slice(SHOW).reduce(function (a, b) { return a + b; }, 0) + nu.dist.rest;
      const hiddenKept = nu.keep.slice(SHOW).some(Boolean) || nu.restIn;
      const other = el("div", "dist-row other" + (hiddenKept ? "" : " cut"));
      other.appendChild(el("span", "dist-tok", "all others"));
      const track = el("div", "dist-track"), bar = el("div", "dist-bar");
      bar.style.width = (100 * hidden) + "%";
      track.appendChild(bar); other.appendChild(track);
      other.appendChild(el("span", "dist-p", hiddenKept ? pct(hidden) : "cut"));
      bars.appendChild(other);

      const vocab = data.vocab ? data.vocab.toLocaleString("en-US") : "all";
      const kept = topP >= 1 && t > 0 ? "the whole vocabulary (" + vocab + " tokens)"
        : nu.size + (nu.restIn ? " + the most likely of the other tokens" : "");
      stats.textContent = (t === 0 ? "Greedy: the top token every time. " :
        "Top token " + pct(nu.dist.p[0]) + ". ") +
        "Tokens left to sample from: " + kept + ".";
      last = { labels: d.tokens.map(function (x) { return x[0]; }), p: nu.dist.p };
    }
    drawBtn.addEventListener("click", function () {
      drawn.textContent = "";
      draw(last, 20).forEach(function (kv) {
        drawn.appendChild(el("span", null, show(kv[0]) + " ×" + kv[1]));
      });
    });
    render();
  });
})();
