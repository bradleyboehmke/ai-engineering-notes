// Shared "cost per correct answer" comparer. Each row is one config (a model
// tier at an effort). The learner edits tokens and pass rate; the table shows
// cost per call, cost per correct answer (cost / pass rate), and the cost of a
// volume of correct answers. The cheapest per correct answer is highlighted.
//
// Markup:
//   <div class="tiers" data-volume="100000"
//        data-configs='[["Haiku 5.5 · low", 0.10, 0.50, 300, 400, 60],
//                       ["Opus 5.5 · low",  4,    20,   300, 250, 95]]'></div>
//
// data-configs: [name, input $/MTok, output $/MTok, input tokens,
// output tokens, pass rate %]. Cite the pricing page and its read date next to
// every use: prices change. Mark illustrative numbers as illustrative.
(function () {
  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }
  function money(x) {
    if (!isFinite(x)) return "never passes";
    if (x === 0) return "$0";
    if (x < 0.01) return "$" + x.toPrecision(2);
    return "$" + x.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }
  function num(value, onChange) {
    const i = document.createElement("input");
    i.type = "number"; i.min = "0"; i.step = "any"; i.value = value;
    i.addEventListener("input", function () { onChange(Number(i.value) || 0); });
    return i;
  }

  document.querySelectorAll(".tiers").forEach(function (root) {
    const rows = JSON.parse(root.dataset.configs).map(function (c) {
      return { name: c[0], pin: c[1], pout: c[2], tin: c[3], tout: c[4], pass: c[5] };
    });
    let volume = Number(root.dataset.volume || 100000);

    const table = el("table");
    const head = el("thead");
    head.innerHTML = "<tr><th>Config</th><th class='num'>In tok</th><th class='num'>Out tok</th>" +
      "<th class='num'>Pass %</th><th class='num'>$ / call</th><th class='num'>$ / correct</th>" +
      "<th class='num'>Correct answers × volume</th></tr>";
    const body = el("tbody");
    table.append(head, body);

    const outCells = rows.map(function (r) {
      const tr = el("tr");
      const name = el("th", null, r.name);
      name.append(el("div", "tiers-price", "$" + r.pin + " / $" + r.pout + " per MTok"));
      tr.append(name);
      [["tin"], ["tout"], ["pass"]].forEach(function (k) {
        const td = el("td", "num");
        td.append(num(r[k[0]], function (v) { r[k[0]] = v; draw(); }));
        tr.append(td);
      });
      const call = el("td", "num"), per = el("td", "num"), vol = el("td", "num");
      tr.append(call, per, vol);
      body.append(tr);
      return { tr: tr, call: call, per: per, vol: vol };
    });

    const foot = el("p", "tiers-foot");
    const volWrap = el("label", "budget-field");
    volWrap.append(el("span", null, "Correct answers needed"));
    volWrap.append(num(volume, function (v) { volume = v; draw(); }));

    function draw() {
      const per = rows.map(function (r) {
        const call = (r.tin * r.pin + r.tout * r.pout) / 1e6;
        return { call: call, correct: r.pass > 0 ? call / (r.pass / 100) : Infinity };
      });
      const best = Math.min.apply(null, per.map(function (p) { return p.correct; }));
      per.forEach(function (p, k) {
        const c = outCells[k];
        c.call.textContent = money(p.call);
        c.per.textContent = money(p.correct);
        c.vol.textContent = money(p.correct * volume);
        c.tr.classList.toggle("tiers-best", isFinite(best) && p.correct === best);
      });
      const fin = per.filter(function (p) { return isFinite(p.correct); });
      if (fin.length > 1) {
        const worst = Math.max.apply(null, fin.map(function (p) { return p.correct; }));
        foot.innerHTML = "Most expensive per correct answer is <strong>" +
          (worst / best).toFixed(1) + "×</strong> the cheapest. Assumes you retry until a call " +
          "passes <em>and can tell when it has</em>; a wrong answer that ships costs more than tokens.";
      } else {
        foot.textContent = "";
      }
    }

    const wrap = el("div", "table-wrap");
    wrap.append(table);
    root.append(wrap, volWrap, foot);
    draw();
  });
})();
