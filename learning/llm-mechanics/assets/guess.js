// Shared "which model wins under this scoring rule?" explorer. Each model has
// a share of correct, wrong and abstained answers. The learner sets what a
// wrong answer costs; correct = 1 and abstain = 0. It shows each model's score
// and the confidence above which guessing beats "I don't know":
//   guess when p - (1 - p) * penalty > 0, i.e. p > penalty / (1 + penalty).
//
// Markup:
//   <div class="guess" data-penalty="0"
//        data-models='[["Model A", 24, 75], ["Model B", 22, 26]]'></div>
// data-models: [name, correct %, wrong %]; the rest abstained. Cite the source
// next to every use. Uses the .budget-* styles from lesson.css.
(function () {
  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }

  document.querySelectorAll(".guess").forEach(function (box, n) {
    const models = JSON.parse(box.dataset.models);
    box.classList.add("budget");
    const controls = el("div", "budget-controls");
    const wrap = el("label", "budget-field", "Points lost for a wrong answer");
    const input = el("input");
    input.type = "number"; input.min = 0; input.max = 99; input.step = 0.01;
    input.id = "guess-penalty-" + n;
    input.value = box.dataset.penalty || 0;
    wrap.appendChild(input);
    controls.appendChild(wrap);
    const table = el("table");
    const verdict = el("p", "budget-verdict");
    verdict.setAttribute("aria-live", "polite");
    const scroll = el("div", "table-wrap");
    scroll.appendChild(table);
    box.append(controls, scroll, verdict);

    function render() {
      const pen = Math.min(99, Math.max(0, parseFloat(input.value) || 0));
      const rows = models.map(function (m) {
        return { name: m[0], c: m[1], w: m[2], score: m[1] - pen * m[2] };
      });
      const top = Math.max.apply(null, rows.map(function (r) { return r.score; }));
      const best = rows.filter(function (r) { return Math.abs(r.score - top) < 1e-9; });
      table.textContent = "";
      const head = el("tr");
      ["Model", "Score per 100", "Correct", "Wrong", "Abstained"].forEach(function (h) {
        head.appendChild(el("th", null, h));
      });
      table.appendChild(head);
      rows.forEach(function (r) {
        const tr = el("tr");
        tr.appendChild(el("th", null, r.name));
        [r.score.toFixed(1), r.c + "%", r.w + "%", (100 - r.c - r.w) + "%"].forEach(function (v) {
          tr.appendChild(el("td", null, v));
        });
        table.appendChild(tr);
      });
      const t = pen / (1 + pen);
      verdict.textContent = (best.length > 1 ? "The models tie. " : best[0].name + " ranks first. ") +
        (pen === 0
          ? "With no penalty, guessing is never worse than abstaining, however unsure the model is."
          : "Guessing beats \"I don't know\" only above " + (100 * t).toFixed(t < 0.1 ? 1 : 0) + "% confidence.");
    }
    input.addEventListener("input", render);
    render();
  });
})();
