// Cost-per-correct-answer calculator for dictionary pages. Loads a recorded
// run of tiers_api.py, prices each config per call and per correct answer
// (cost per call / pass rate), scales it to a volume of correct answers, and
// checks each cell against the cost the script printed.
//
// Usage in a .qmd page (front matter: resources: [widgets/tier-cost.*]):
//
//   ```{=html}
//   <link rel="stylesheet" href="widgets/tier-cost.css">
//   <div class="tier-cost"></div>
//   <script src="widgets/tier-cost.js"></script>
//   ```
//
// Optional attributes on the div:
//   data-tasks='{"key": {"label": "...", "inTok": 182, "note": "...",
//                "rows": [["Config", [in $/MTok, out $/MTok], passes, outTok, printed $/call], ...]}}'
//   data-repeats="3" data-volume="100000"
//
// Default data: tiers_api.py, 5 tasks x 4 configs x 3 repeats, recorded
// 2026-11-28. Prices: Anthropic pricing page, read 2026-11-28, for prompts up
// to 100K tokens. Input tokens aren't printed by the script; they were backed
// out of Opus 5.5's printed $/call and are applied to both models.
(function () {
  var H = [0.10, 0.50], O = [4, 20];
  var DEFAULT_TASKS = {
    tickets: { label: "tickets (easy)", inTok: 182, rows: [
      ["Haiku 5.5 low", H, 3, 64, 0.00005], ["Haiku 5.5 high", H, 3, 203, 0.00012],
      ["Opus 5.5 low", O, 3, 183, 0.00439], ["Opus 5.5 medium", O, 3, 208, 0.00489]],
      note: "All four configs passed, so this task can’t tell them apart on quality. Cost differs because the rungs price tokens differently and wrote different amounts." },
    churn: { label: "churn (medium)", inTok: 171, rows: [
      ["Haiku 5.5 low", H, 3, 539, 0.00029], ["Haiku 5.5 high", H, 3, 492, 0.00026],
      ["Opus 5.5 low", O, 3, 439, 0.00946], ["Opus 5.5 medium", O, 3, 437, 0.00943]],
      note: "All four passed. The two small-rung configs are $0.00029 and $0.00026 a call, too close for three samples to rank." },
    codes: { label: "codes (hard)", inTok: 85, rows: [
      ["Haiku 5.5 low", H, 3, 2286, 0.00115], ["Haiku 5.5 high", H, 3, 1861, 0.00094],
      ["Opus 5.5 low", O, 3, 1286, 0.02606], ["Opus 5.5 medium", O, 3, 1265, 0.02564]],
      note: "All four passed. The small rung wrote more tokens than the bigger one here, which shrinks the 40× price gap to about 27×." },
    orders: { label: "orders (harder)", inTok: 1314, rows: [
      ["Haiku 5.5 low", H, 3, 1916, 0.00109], ["Haiku 5.5 high", H, 1, 2166, 0.00121],
      ["Opus 5.5 low", O, 3, 1534, 0.03594], ["Opus 5.5 medium", O, 3, 1873, 0.04271]],
      note: "The small rung at high effort passed 1 of 3. Both misses gave the same wrong gap, 180.22." },
    schedule: { label: "schedule (hardest)", inTok: 478, rows: [
      ["Haiku 5.5 low", H, 0, 16000, 0.00805], ["Haiku 5.5 high", H, 0, 16000, 0.00805],
      ["Opus 5.5 low", O, 3, 3829, 0.07849], ["Opus 5.5 medium", O, 3, 5259, 0.10709]],
      note: "Both small-rung configs ran to the 16,000-token cap on every call and returned no JSON. Each failed call still billed the whole cap." }
  };

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }
  function num(v) { var n = Number(v); return isFinite(n) && n > 0 ? n : 0; }
  function d5(x) { return "$" + x.toFixed(5); }
  function money(x) {
    if (!isFinite(x)) return "never passes";
    if (x < 1) return "$" + x.toFixed(4);
    return "$" + x.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }
  function numInput(val, min, max, step) {
    var i = el("input");
    i.type = "number"; i.min = min; if (max !== undefined) i.max = max;
    i.step = step || 1; i.value = val; i.setAttribute("inputmode", "numeric");
    return i;
  }
  function field(label, control) {
    var f = el("label", "tr-field");
    f.append(el("span", null, label), control);
    return f;
  }

  document.querySelectorAll(".tier-cost").forEach(function (root) {
    var d = root.dataset;
    var TASKS = d.tasks ? JSON.parse(d.tasks) : DEFAULT_TASKS;
    var REPEATS = Number(d.repeats || 3);
    var cur = null, cells = [];

    var elTask = el("select");
    Object.keys(TASKS).forEach(function (k) {
      var o = el("option", null, TASKS[k].label); o.value = k; elTask.append(o);
    });
    var elIn = numInput(0, 0);
    var elVol = numInput(Number(d.volume || 100000), 0, undefined, 1000);
    var grid = el("div", "tr-grid");
    grid.append(field("Task (recorded run)", elTask), field("Input tokens per call", elIn),
                field("Correct answers needed", elVol));

    var table = el("table");
    table.innerHTML = "<thead><tr><th>Config</th><th class='tr-num'>Passes of " + REPEATS +
      "</th><th class='tr-num'>Output tokens</th><th class='tr-num'>$ / call</th>" +
      "<th class='tr-num'>Script printed</th><th class='tr-num'>$ / correct</th>" +
      "<th class='tr-num'>Cost for the volume</th></tr></thead>";
    var body = el("tbody");
    table.append(body);
    var scroll = el("div", "tr-scroll");
    scroll.append(table);
    var foot = el("div", "tr-status");
    foot.setAttribute("role", "status");
    var note = el("div", "tr-extra");
    root.append(grid, scroll, foot, note);

    function load() {
      cur = TASKS[elTask.value];
      elIn.value = cur.inTok;
      body.innerHTML = "";
      cells = cur.rows.map(function (r) {
        var tr = el("tr");
        var cfg = el("td", "tr-cfg");
        cfg.append(el("strong", null, r[0]),
                   el("small", null, "$" + r[1][0].toFixed(2) + " in / $" + r[1][1].toFixed(2) + " out per MTok"));
        var tdP = el("td", "tr-num"), inP = numInput(r[2], 0, REPEATS); tdP.append(inP);
        var tdO = el("td", "tr-num"), inO = numInput(r[3], 0); tdO.append(inO);
        var call = el("td", "tr-num"), prt = el("td", "tr-num tr-printed"),
            per = el("td", "tr-num"), vol = el("td", "tr-num");
        tr.append(cfg, tdP, tdO, call, prt, per, vol);
        body.append(tr);
        inP.addEventListener("input", draw); inO.addEventListener("input", draw);
        return { tr: tr, inP: inP, inO: inO, call: call, prt: prt, per: per, vol: vol, row: r };
      });
      draw();
    }

    function draw() {
      var tin = num(elIn.value), volume = num(elVol.value);
      var perAll = cells.map(function (c) {
        var r = c.row, out = num(c.inO.value);
        var pass = Math.min(REPEATS, Math.max(0, Math.round(num(c.inP.value))));
        var call = (tin * r[1][0] + out * r[1][1]) / 1e6;
        var correct = pass > 0 ? call / (pass / REPEATS) : Infinity;
        var same = tin === cur.inTok && out === r[3] && pass === r[2];
        c.call.textContent = d5(call);
        c.prt.textContent = same ? d5(r[4]) : "—";
        c.per.textContent = isFinite(correct) ? d5(correct) : "never passes";
        c.vol.textContent = money(correct * volume);
        return correct;
      });
      var fin = perAll.filter(isFinite);
      var best = fin.length ? Math.min.apply(null, fin) : null;
      cells.forEach(function (c, i) { c.tr.classList.toggle("tr-best", best !== null && perAll[i] === best); });
      if (fin.length > 1) {
        var worst = Math.max.apply(null, fin);
        foot.textContent = "";
        foot.append("The most expensive config that passes is ",
                    el("strong", null, (worst / best).toFixed(1) + "×"),
                    " the cheapest per correct answer. The highlighted row is the cheapest.");
      } else if (fin.length === 1) {
        foot.textContent = "Only one config passes. It’s the cheapest by default.";
      } else {
        foot.textContent = "No config passes, so there’s no cost per correct answer.";
      }
      note.textContent = cur.note || "";
    }

    elTask.addEventListener("change", load);
    elIn.addEventListener("input", draw);
    elVol.addEventListener("input", draw);
    load();
  });
})();
