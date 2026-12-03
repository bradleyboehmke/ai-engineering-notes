// Temperature / top-p explorer for dictionary pages. Takes recorded first-token
// logits and shows the distribution you'd actually draw from as you move
// temperature and top-p. "Draw 20" samples from it, so the spread is visible.
//
// Usage in a .qmd page (front matter: resources: [widgets/sampler.*]):
//
//   ```{=html}
//   <link rel="stylesheet" href="widgets/sampler.css">
//   <div class="sampler"></div>
//   <script src="widgets/sampler.js"></script>
//   ```
//
// Optional: put your own data in a <script type="application/json"> inside the
// div, in the same shape as DEFAULT_DATA below. Produce it with
// `experiments/sampling.py --dump file.json`.
//
// How it computes: the top 40 tokens' probabilities are exact at any
// temperature. The mass of the other ~49,100 tokens comes from a grid recorded
// at T = 0.1, 0.2, ... 2.0, which is why temperature moves in steps of 0.1.
// Top-p uses the "at least p" rule: it keeps the smallest top set that reaches p.
// When the nucleus reaches into the unrecorded tokens, they're shown as one bucket.
//
// Default data: sampling.py --dump on SmolLM2-360M-Instruct, recorded 2026-11-29.
(function () {
  var DEFAULT_DATA = {"vocab": 49152, "source": "SmolLM2-360M-Instruct, first output token through the chat template, recorded 2026-11-29 with sampling.py --dump. Arrows: where greedy decoding goes from that token. Draws use your browser's random numbers.", "distributions": [{"label": "Capital of Australia (one right answer)", "prompt": "Name the capital city of Australia. Reply with the city name only.", "tokens": [["Can", 18.0], ["S", 17.875], ["The", 16.875], ["B", 16.5], ["C", 16.25], ["To", 16.125], ["Mel", 15.938], ["Ad", 15.062], ["Que", 15.0], ["What", 14.875], ["Per", 14.625], ["Par", 14.375], ["W", 14.312], ["Ge", 14.0], ["O", 13.875], ["\"", 13.875], ["L", 13.875], ["Alex", 13.812], ["Bell", 13.625], [" Canberra", 13.562], ["H", 13.438], ["Ab", 13.312], ["[", 13.312], ["D", 13.125], ["An", 13.125], ["Cal", 13.125], ["K", 13.125], ["Victor", 13.062], ["SY", 13.062], ["No", 13.0], ["Bul", 13.0], ["Man", 12.938], ["Bro", 12.875], ["You", 12.875], ["Y", 12.875], ["Port", 12.812], ["V", 12.75], ["My", 12.688], ["Carl", 12.625], ["Cur", 12.625]], "restGrid": [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8, 1.9, 2.0], "rest": [0.0, 0.0, 0.0, 0.0, 0.0002, 0.0015, 0.0059, 0.0167, 0.0376, 0.0711, 0.1178, 0.1763, 0.2434, 0.3153, 0.3881, 0.4587, 0.5249, 0.5853, 0.6393, 0.6869], "gloss": {"Can": "Can you please provide the city name?", "S": "Sydney", "The": "The capital city of Australia is Canberra.", "B": "Brisbane", "C": "Cities of Australia", "To": "Tokyo", "Mel": "Melbourne", "Ad": "Adelaide", "Que": "Queensland", "What": "What city is the capital of Australia?"}}, {"label": "Name a churn dashboard (many good answers)", "prompt": "Suggest a name for a new internal dashboard that tracks customer churn. Reply with the name only.", "tokens": [["Ch", 12.688], ["\"", 12.062], ["Customer", 11.562], ["D", 11.312], ["G", 10.625], ["A", 10.562], ["K", 10.562], ["C", 10.5], ["The", 10.438], ["S", 10.375], ["Name", 10.375], ["H", 10.312], ["V", 10.188], ["Sh", 10.125], ["T", 10.062], ["We", 9.875], ["L", 9.688], ["M", 9.625], ["Custom", 9.562], ["Trans", 9.562], ["New", 9.562], ["R", 9.562], ["E", 9.5], ["Data", 9.5], ["Call", 9.438], ["B", 9.375], ["N", 9.375], ["-", 9.25], ["Hub", 9.188], ["My", 9.125], ["W", 9.125], ["U", 9.062], ["Suggest", 9.062], ["P", 9.0], ["Tra", 9.0], ["I", 9.0], ["Chat", 8.938], ["customer", 8.938], ["Internal", 8.938], ["J", 8.938]], "restGrid": [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8, 1.9, 2.0], "rest": [0.0, 0.0, 0.0, 0.0012, 0.009, 0.035, 0.0885, 0.1698, 0.2691, 0.3735, 0.4725, 0.5603, 0.635, 0.6969, 0.7477, 0.789, 0.8227, 0.85, 0.8724, 0.8907], "gloss": {"Ch": "Churn Dashboard", "\"": "\"Churn Dashboard\"", "Customer": "Customer Churn Dashboard", "D": "Dashboard for Customer Churn.", "G": "Glimmer.", "A": "A new internal dashboard for tracking…", "K": "Karma.", "C": "Cronometer.", "The": "The new internal dashboard … should be called", "S": "SalesChurnDashboard"}}]};
  var SHOW = 10;

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }
  function pct(p) {
    if (p === 0) return "0%";
    if (p < 0.001) return "<0.1%";
    return (100 * p).toFixed(1) + "%";
  }
  function show(tok) {              // make a leading space and newlines visible
    if (tok === "") return "␣";
    return tok.replace(/\n/g, "⏎").replace(/^ /, "␣");
  }

  // Distribution after temperature: the top-N tokens plus one bucket for the rest.
  function shaped(d, t) {
    var n = d.tokens.length;
    if (t === 0) {                  // greedy: all the probability on the top token
      var g = new Array(n).fill(0); g[0] = 1;
      return { p: g, rest: 0 };
    }
    var k = 0;
    d.restGrid.forEach(function (x, i) { if (Math.abs(x - t) < Math.abs(d.restGrid[k] - t)) k = i; });
    var rest = d.rest[k], max = d.tokens[0][1];
    var z = d.tokens.map(function (x) { return Math.exp((x[1] - max) / t); });
    var s = z.reduce(function (a, b) { return a + b; }, 0);
    return { p: z.map(function (x) { return (1 - rest) * x / s; }), rest: rest };
  }

  // Top-p: keep the smallest top set whose probability reaches p, then rescale.
  function nucleus(sh, topP) {
    var keep = [], cum = 0;
    sh.p.forEach(function (x) { var inside = cum < topP; keep.push(inside); if (inside) cum += x; });
    var restKept = 0;               // the unrecorded tokens rank below all of the top N
    if (cum < topP && sh.rest > 0) { restKept = Math.min(sh.rest, topP - cum); cum += restKept; }
    var total = cum || 1;
    return {
      p: sh.p.map(function (x, i) { return keep[i] ? x / total : 0; }),
      rest: restKept / total, keep: keep, restIn: restKept > 0,
      size: keep.filter(Boolean).length
    };
  }

  function draw(labels, p, n) {
    var counts = {};
    for (var j = 0; j < n; j++) {
      var r = Math.random(), hit = "(another token)";
      for (var i = 0; i < labels.length; i++) { r -= p[i]; if (r < 0) { hit = labels[i]; break; } }
      counts[hit] = (counts[hit] || 0) + 1;
    }
    return Object.keys(counts).sort(function (a, b) { return counts[b] - counts[a]; })
      .map(function (k) { return [k, counts[k]]; });
  }

  function build(box) {
    var own = box.querySelector('script[type="application/json"]');
    var data = DEFAULT_DATA;
    if (own) { try { data = JSON.parse(own.textContent); } catch (e) { /* keep the default */ } }
    var cur = 0, t = 1, topP = 1, last = null;

    var tabs = el("div", "sp-tabs");
    var prompt = el("p", "sp-prompt");
    var controls = el("div", "sp-controls");
    function slider(label, min, max, step, value, onInput) {
      var wrap = el("label", "sp-field");
      var head = el("span", null, label), val = el("span", "sp-val");
      var input = document.createElement("input");
      input.type = "range"; input.min = min; input.max = max; input.step = step; input.value = value;
      input.addEventListener("input", function () { onInput(Number(input.value)); render(); });
      head.append(val); wrap.append(head, input); controls.append(wrap);
      return val;
    }
    var tVal = slider("Temperature", 0, 2, 0.1, t, function (v) { t = Math.round(v * 10) / 10; });
    var pVal = slider("Top-p", 0.05, 1, 0.05, topP, function (v) { topP = Math.round(v * 100) / 100; });
    var bars = el("div", "sp-bars");
    var status = el("div", "sp-status"); status.setAttribute("role", "status"); status.setAttribute("aria-live", "polite");
    var drawBtn = el("button", "sp-draw", "Draw 20 first tokens"); drawBtn.type = "button";
    var drawn = el("div", "sp-drawn");
    var foot = el("div", "sp-foot", data.source);

    data.distributions.forEach(function (d, i) {
      var b = el("button", "sp-tab", d.label); b.type = "button";
      b.addEventListener("click", function () { cur = i; drawn.textContent = ""; render(); });
      tabs.append(b);
    });
    if (data.distributions.length > 1) box.append(tabs);
    box.append(prompt, controls, bars, status, drawBtn, drawn, foot);

    function row(cls, label, gloss, p, kept) {
      var r = el("div", "sp-row" + cls + (kept ? "" : " sp-cut"));
      var track = el("div", "sp-track"), bar = el("div", "sp-bar");
      bar.style.width = (kept ? 100 * p : 0) + "%";
      track.append(bar);
      r.append(el("span", "sp-tok", label), track, el("span", "sp-p", kept ? pct(p) : "cut"));
      if (gloss) r.append(el("span", "sp-gloss", "→ " + gloss));
      bars.append(r);
    }

    function render() {
      var d = data.distributions[cur], gloss = d.gloss || {};
      Array.prototype.forEach.call(tabs.children, function (b, i) { b.setAttribute("aria-pressed", i === cur); });
      prompt.textContent = "Prompt: " + d.prompt;
      tVal.textContent = t === 0 ? "0 (greedy)" : t.toFixed(1);
      pVal.textContent = topP >= 1 ? "1 (off)" : topP.toFixed(2);

      var nu = nucleus(shaped(d, t), topP);
      bars.textContent = "";
      d.tokens.slice(0, SHOW).forEach(function (x, i) {
        row("", show(x[0]), gloss[x[0]], nu.p[i], nu.keep[i]);
      });
      var hidden = nu.p.slice(SHOW).reduce(function (a, b) { return a + b; }, 0) + nu.rest;
      var hiddenKept = nu.keep.slice(SHOW).some(Boolean) || nu.restIn;
      row(" sp-other", "all others", null, hidden, hiddenKept);

      var vocab = data.vocab ? data.vocab.toLocaleString("en-US") : "all";
      var left = t === 0 ? "1 (greedy takes the top token every time)"
        : topP >= 1 ? "the whole vocabulary, " + vocab + " tokens"
        : nu.size + (nu.restIn ? " recorded, plus the most likely of the rest" : "");
      status.innerHTML = "";
      status.append(
        document.createTextNode("Top token: "), el("strong", null, pct(nu.p[0])),
        document.createTextNode(" · tokens you can still draw: "), el("strong", null, left));
      last = { labels: d.tokens.map(function (x) { return x[0]; }), p: nu.p };
    }

    drawBtn.addEventListener("click", function () {
      drawn.textContent = "";
      draw(last.labels, last.p, 20).forEach(function (kv) {
        drawn.append(el("span", null, show(kv[0]) + " ×" + kv[1]));
      });
    });
    render();
  }

  document.querySelectorAll(".sampler").forEach(build);
})();
