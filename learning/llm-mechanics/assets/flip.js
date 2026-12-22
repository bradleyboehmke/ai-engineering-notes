// Shared "how often does a tiny numeric change flip the output?" calculator.
// A toy model for lesson 8: greedy decoding, where a run differs from a
// reference run as soon as one step's argmax flips. A step can only flip if
// its top-2 margin is a near tie, and then only if the numeric change in this
// run (a different batch, kernel or precision) happens to land on the other
// side of it.
//
//   P(run matches reference) = (1 - q * f) ^ L
//
// q: share of steps that are near ties; f: chance a near tie flips in a run;
// L: output length in tokens. It assumes steps are independent, which they
// aren't (after a flip everything changes), so read it for the shape, not
// the numbers.
//
// Markup:
//   <div class="flip" data-presets='[["One-word answer", 3], ["Paragraph", 350]]'
//        data-q="0.02" data-f="0.1" data-n="20"></div>
// Each preset is [label, L]. Uses the .budget-* styles from lesson.css.
(function () {
  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }
  function pct(x) {
    if (x > 0.999) return ">99.9%";
    if (x < 0.001) return "<0.1%";
    return (100 * x).toFixed(x < 0.1 ? 1 : 0) + "%";
  }

  document.querySelectorAll(".flip").forEach(function (box) {
    const d = box.dataset;
    const presets = JSON.parse(d.presets || '[["Paragraph", 350]]');
    box.classList.add("budget");
    const controls = el("div", "budget-controls");
    const out = el("p", "budget-verdict");
    const s = { L: presets[0][1], q: +(d.q || 0.02), f: +(d.f || 0.1), n: +(d.n || 20) };

    function field(label, key, step, min, max) {
      const wrap = el("label", "budget-field", label);
      const input = el("input");
      input.type = "number"; input.step = step; input.min = min; input.max = max;
      input.value = s[key];
      input.addEventListener("input", function () {
        const v = parseFloat(input.value);
        if (!isNaN(v)) { s[key] = Math.min(max, Math.max(min, v)); render(); }
      });
      wrap.appendChild(input);
      controls.appendChild(wrap);
      return input;
    }

    const pick = el("label", "budget-field", "Output");
    const sel = el("select");
    presets.forEach(function (p, i) {
      const o = el("option", null, p[0] + " (" + p[1].toLocaleString("en-US") + " tokens)");
      o.value = i; sel.appendChild(o);
    });
    pick.appendChild(sel);
    controls.appendChild(pick);
    const lenInput = field("Output tokens L", "L", 1, 1, 1000000);
    field("Near-tie share of steps q", "q", 0.005, 0, 1);
    field("Chance a near tie flips f", "f", 0.01, 0, 1);
    field("Runs n", "n", 1, 1, 1000);
    sel.addEventListener("change", function () {
      s.L = presets[+sel.value][1]; lenInput.value = s.L; render();
    });

    function render() {
      const match = Math.pow(1 - s.q * s.f, s.L);
      const all = Math.pow(match, s.n - 1);
      const flipsPerRun = s.q * s.f * s.L;
      out.className = "budget-verdict " + (match > 0.95 ? "ok" : match > 0.5 ? "warn" : "bad");
      out.textContent = "One rerun matches the reference: " + pct(match) +
        ". All " + s.n + " runs identical: " + pct(all) +
        ". Expected flip points per run: " + flipsPerRun.toFixed(flipsPerRun < 1 ? 2 : 1) +
        (match > 0.95 ? ". At this length, repeats look deterministic." :
         match > 0.5 ? ". Some reruns will split, usually late." :
         ". Most reruns split somewhere; identical runs would be the surprise.");
    }

    box.appendChild(controls);
    box.appendChild(out);
    render();
  });
})();
