/* Saved study records stay separate from browser experiments. */
(() => {
  const $ = (id) => document.getElementById(id);
  let index = [],
    current = null,
    schema = null,
    arm = "scheduled",
    replicate = 0,
    attempt = 12;
  let loadId = 0,
    worker = null,
    workerTimer = null,
    jobId = 0,
    shown = 30,
    flowTimer = null,
    step = 0;
  const text = (tag, value, className) => {
    const node = document.createElement(tag);
    node.textContent = value;
    if (className) node.className = className;
    return node;
  };
  const fetchJSON = async (path) => {
    const response = await fetch(path);
    if (!response.ok)
      throw new Error(`Evidence request failed (${response.status}).`);
    if (path.endsWith(".gz")) {
      if (!("DecompressionStream" in window))
        throw new Error(
          "This browser cannot open compressed case records. Use a current browser or the repository records.",
        );
      return new Response(
        response.body.pipeThrough(new DecompressionStream("gzip")),
      ).json();
    }
    return response.json();
  };
  const valueText = (cell) =>
    cell.type === "null"
      ? "NULL"
      : cell.type === "blob"
        ? `X'${cell.value}'`
        : cell.value;
  function table(columns, rows, caption) {
    const region = document.createElement("div");
    region.className = "table-scroll";
    region.tabIndex = 0;
    region.setAttribute("role", "region");
    region.setAttribute("aria-label", caption);
    const node = document.createElement("table");
    node.append(text("caption", caption));
    const head = node.createTHead().insertRow();
    columns.forEach((name) => {
      const th = text("th", name);
      th.scope = "col";
      head.append(th);
    });
    const body = node.createTBody();
    rows.forEach((row) => {
      const tr = body.insertRow();
      row.forEach((cell) => {
        const td = text("td", valueText(cell));
        td.title = cell.type;
        if (cell.type === "null") td.className = "null";
        tr.append(td);
      });
    });
    region.append(node);
    if (!rows.length) region.append(text("p", "Empty result: zero rows."));
    return region;
  }
  function output(value, target, label) {
    target.replaceChildren();
    if (!value) {
      target.append(text("p", "No query result for this attempt."));
      return;
    }
    if (value.status !== "ok") {
      target.append(
        text(
          "p",
          `${value.status}: ${value.error || value.reason || "query did not complete"}`,
        ),
      );
      return;
    }
    target.append(
      table(
        Array.from({ length: value.columns }, (_, i) => `Column ${i + 1}`),
        value.rows,
        `${label} · ${value.rows.length} rows`,
      ),
    );
  }
  function selected() {
    return current?.arms[arm][replicate][attempt];
  }
  function manifest() {
    const item = selected(),
      pair = current.pair;
    if (item.status !== "executed")
      throw new Error("This attempt has no valid database to export.");
    return {
      schema: "sql-diff-bench-review-v1",
      provenance: current.context,
      case_id: pair.id,
      source_kind: pair.id.startsWith("control-")
        ? "equivalent_control"
        : "author_corrected_pair",
      schema_key: pair.schema,
      split: pair.split,
      question: pair.question ?? null,
      arm,
      replicate,
      attempt,
      seed: item.seed,
      shape: item.shape,
      schema_sql: schema.schema_sql,
      queries: { original: pair.original, corrected: pair.corrected },
      tables: current.pools.tables[item.tables_ref],
      observed: {
        original: current.pools.outcomes[item.original_ref],
        corrected: current.pools.outcomes[item.corrected_ref],
      },
      discovered: item.discovered,
      scope:
        "A saved comparison on synthetic tables under declared SQLite constraints. It does not establish the intended natural-language interpretation or universal equivalence.",
      data_license: "https://creativecommons.org/licenses/by-sa/4.0/",
    };
  }
  function cancelWorker(message = "Computation cancelled.") {
    jobId++;
    clearTimeout(workerTimer);
    worker?.terminate();
    worker = null;
    if ($("scratch-status")) $("scratch-status").textContent = message;
    if ($("run-scratch")) $("run-scratch").disabled = false;
  }
  function render() {
    const pair = current.pair,
      item = selected();
    $("question").textContent = pair.question || pair.id;
    $("case-meta").textContent =
      `${pair.id} · ${pair.schema} · ${pair.split} split${pair.id === "bird-8796" ? " · Opening example selected after the run" : ""}`;
    $("replicate").value = String(replicate);
    $("attempt").value = String(attempt);
    document
      .querySelectorAll("[data-arm]")
      .forEach((button) =>
        button.setAttribute("aria-pressed", String(button.dataset.arm === arm)),
      );
    $("original-sql").textContent = pair.original;
    $("corrected-sql").textContent = pair.corrected;
    $("attempt-status").className = "witness";
    $("attempt-status").textContent =
      item.status === "executed"
        ? `${item.discovered ? "Difference found" : "No difference on this database"} · ${item.row_count} rows · shape ${item.shape} · seed ${item.seed}`
        : `${item.status}: ${item.reason || item.error || "No valid database was executed"}. This still uses one attempt slot.`;
    $("tables").replaceChildren();
    if (item.tables_ref !== undefined)
      current.pools.tables[item.tables_ref].forEach((item) =>
        $("tables").append(
          table(
            item.columns,
            item.rows,
            `${item.name} · ${item.rows.length} rows`,
          ),
        ),
      );
    else
      $("tables").append(
        text(
          "p",
          "No integrity-valid input tables are available for this attempt.",
        ),
      );
    output(
      current.pools.outcomes[item.original_ref],
      $("original-output"),
      "Original output",
    );
    output(
      current.pools.outcomes[item.corrected_ref],
      $("corrected-output"),
      "Corrected output",
    );
    $("export").disabled = item.status !== "executed";
    $("start-scratch").disabled = item.status !== "executed";
    $("scratch-controls").hidden = true;
    $("start-scratch").hidden = false;
    cancelWorker("Saved selection changed; scratchpad reset.");
  }
  async function loadCase(id, initial = false) {
    const token = ++loadId;
    current = null;
    $("scratch-controls").hidden=true;
    $("start-scratch").hidden=false;
    cancelWorker();
    $("status").textContent = `Loading ${id}…`;
    $("retry").hidden = true;
    $("export").disabled = true;
    $("start-scratch").disabled = true;
    try {
      const next = await fetchJSON(
        `data/cases/${encodeURIComponent(id)}.json.gz`,
      );
      const nextSchema = await fetchJSON(
        `data/schemas/${next.pair.schema.replace("/", "--")}.json`,
      );
      if (token !== loadId) return;
      current = next;
      schema = nextSchema;
      if (!initial) {
        replicate = 0;
        attempt = 0;
      }
      render();
      $("status").textContent = "";
      const url = new URL(location.href);
      url.searchParams.set("case", id);
      history.replaceState(null, "", url);
    } catch (error) {
      if (token === loadId) {
        current = null;
        $("status").textContent = error.message;
        $("retry").hidden = false;
        $("start-scratch").disabled = true;
      }
    }
  }
  function cases() {
    const query = $("search").value.toLowerCase();
    const matches = index.filter(
      (row) =>
        !row.id.startsWith("control-") &&
        `${row.id} ${row.schema} ${row.question}`.toLowerCase().includes(query),
    );
    $("search-count").textContent =
      `${matches.length} matching cases · showing ${Math.min(shown, matches.length)}`;
    $("case-list").replaceChildren();
    matches.slice(0, shown).forEach((row) => {
      const button = document.createElement("button");
      button.append(
        text("small", `${row.id} · ${row.schema} · ${row.split}`),
        text("span", row.question || row.id),
      );
      button.onclick = async () => {
        await loadCase(row.id);
        $("bench-title").focus();
        $("bench").scrollIntoView();
      };
      $("case-list").append(button);
    });
    $("more-cases").hidden = shown >= matches.length;
  }
  function chart(summary) {
    const budgets = [1, 2, 4, 8, 16],
      test = Object.values(summary.schemas).filter(
        (row) => row.split === "test",
      );
    const values = ["uniform", "scheduled"].map((arm) =>
      budgets.map(
        (b) =>
          (test.reduce(
            (sum, row) => sum + row.arms[arm].budget_curve[String(b)],
            0,
          ) /
            test.length) *
          100,
      ),
    );
    const ns = "http://www.w3.org/2000/svg",
      svg = document.createElementNS(ns, "svg");
    svg.setAttribute("viewBox", "0 0 600 300");
    svg.setAttribute("role", "img");
    svg.setAttribute(
      "aria-label",
      "Discovery rate by attempt budget. Uniform wins at one and two attempts, scheduled wins at four, eight and sixteen. Exact values follow.",
    );
    function el(tag, attrs, content) {
      const node = document.createElementNS(ns, tag);
      Object.entries(attrs).forEach(([k, v]) => node.setAttribute(k, v));
      if (content !== undefined) node.textContent = content;
      svg.append(node);
      return node;
    }
    [0, 25, 50, 75].forEach((v) => {
      const y = 260 - v * 3;
      el("path", {
        d: `M55 ${y}H560`,
        stroke: "var(--line)",
        "stroke-width": 0.6,
        fill: "none",
      });
      el("text", { x: 5, y: y + 4 }, `${v}%`);
    });
    budgets.forEach((budget, i) =>
      el("text", { x: 55 + i * 125, y: 288, "text-anchor": "middle" }, budget),
    );
    values.forEach((series, j) => {
      el("path", {
        d: series
          .map((v, i) => `${i ? "L" : "M"}${55 + i * 125} ${260 - v * 3}`)
          .join(" "),
        fill: "none",
        stroke: j ? "var(--wine)" : "var(--muted)",
        "stroke-width": 3,
        "stroke-dasharray": j ? "" : "5 5",
      });
      series.forEach((v, i) =>
        el(
          j ? "rect" : "circle",
          j
            ? {
                x: 50 + i * 125,
                y: 255 - v * 3,
                width: 10,
                height: 10,
                fill: "var(--wine)",
                transform: `rotate(45 ${55 + i * 125} ${260 - v * 3})`,
              }
            : { cx: 55 + i * 125, cy: 260 - v * 3, r: 5, fill: "var(--muted)" },
        ),
      );
    });
    $("curve").replaceChildren(svg);
    const rows = budgets.map((b, i) => [
      { type: "integer", value: String(b) },
      ...values.map((v) => ({ type: "real", value: v[i].toFixed(4) + "%" })),
    ]);
    $("curve-table").replaceChildren(
      table(
        ["Attempts", "Uniform", "Schedule"],
        rows,
        "Held-out schema-macro discovery rate",
      ),
    );
  }
  function flowStop() {
    clearTimeout(flowTimer);
    flowTimer = null;
    document.querySelector(".opening-figure")?.classList.remove("playing");
    if ($("play")) $("play").textContent = "Play replay";
  }
  function flowStep() {
    step = (step + 1) % 3;
    $("flow-step").textContent = [
      "Saved inputs: six synthetic rows in three tables.",
      "Both saved queries run against the same generated database.",
      "Their result bags differ. Inspect the actual outputs below.",
    ][step];
  }
  function startScratch() {
    if (!current || selected().status !== "executed") return;
    $("scratch-controls").hidden = false;
    $("start-scratch").hidden = true;
    $("scratch-original").value = current.pair.original;
    $("scratch-corrected").value = current.pair.corrected;
    $("scratch-status").textContent =
      "Ready. Your queries are separate from the registered study.";
    $("scratch-results").replaceChildren();
    $("scratch-rows").replaceChildren();
    manifest().tables.forEach((table, t) => {
      const group = document.createElement("fieldset");
      group.append(text("legend", table.name));
      table.rows.forEach((row, r) => {
        const label = document.createElement("label"),
          input = document.createElement("input");
        input.type = "checkbox";
        input.checked = true;
        input.dataset.table = String(t);
        input.dataset.row = String(r);
        label.append(
          input,
          text(
            "span",
            `Row ${r + 1}: ${row.slice(0, 4).map(valueText).join(" · ")}${row.length > 4 ? " · more fields in saved table" : ""}`,
          ),
        );
        group.append(label);
      });
      if (!table.rows.length)
        group.append(text("p", "No rows in saved input."));
      $("scratch-rows").append(group);
    });
  }
  function scratchInput() {
    const saved = structuredClone(manifest());
    saved.tables.forEach((table, t) => {
      table.rows = table.rows.filter(
        (_, r) =>
          document.querySelector(
            `#scratch-rows input[data-table="${t}"][data-row="${r}"]`,
          )?.checked,
      );
    });
    return saved;
  }
  function runScratch() {
    cancelWorker("Loading local SQLite…");
    $("scratch-results").replaceChildren();
    const token = jobId;
    const saved = scratchInput();
    worker = new Worker("scratch-worker.js");
    $("run-scratch").disabled = true;
    workerTimer = setTimeout(() => {
      if (token === jobId)
        cancelWorker(
          "SQLite could not load within 30 seconds. Retry when the files are available.",
        );
    }, 30000);
    worker.onmessage = ({ data }) => {
      if (token !== jobId) return;
      if (data.type === "ready") {
        clearTimeout(workerTimer);
        workerTimer = setTimeout(
          () =>
            cancelWorker(
              "Query deadline reached. The worker was stopped; you can edit and retry.",
            ),
          3000,
        );
        worker.postMessage({
          type: "run",
          manifest: saved,
          queries: [$("scratch-original").value, $("scratch-corrected").value],
        });
        return;
      }
      clearTimeout(workerTimer);
      worker.terminate();
      worker = null;
      $("run-scratch").disabled = false;
      if (data.error) {
        $("scratch-status").textContent = data.error;
        return;
      }
      $("scratch-status").textContent =
        `Your scratchpad · SQLite ${data.version} · ${data.different ? "outputs differ" : "same output bags on this input"}. Excluded from study totals.`;
      $("scratch-results").replaceChildren();
      data.outputs.forEach((result, i) => {
        const lane = document.createElement("article");
        output(
          result,
          lane,
          i ? "Your corrected output" : "Your original output",
        );
        $("scratch-results").append(lane);
      });
    };
    worker.onerror = () =>
      cancelWorker(
        "The local SQLite worker failed to load or run. Saved study evidence is still available. Retry with Run both queries.",
      );
  }
  function bind() {
    $("replicate").replaceChildren(
      ...Array.from(
        { length: 8 },
        (_, i) => new Option(String(i + 1), String(i)),
      ),
    );
    $("attempt").replaceChildren(
      ...Array.from(
        { length: 16 },
        (_, i) => new Option(String(i + 1), String(i)),
      ),
    );
    $("replicate").onchange = () => {
      replicate = Number($("replicate").value);
      if (current) render();
    };
    $("attempt").onchange = () => {
      attempt = Number($("attempt").value);
      if (current) render();
    };
    document.querySelectorAll("[data-arm]").forEach(
      (button) =>
        (button.onclick = () => {
          arm = button.dataset.arm;
          if (current) render();
        }),
    );
    $("first").onclick = () => {
      if (!current) return;
      const found = current.arms[arm][replicate].findIndex(
        (row) => row.discovered,
      );
      if (found < 0) {
        $("attempt-status").textContent =
          "No difference found in these sixteen attempts. This is not an equivalence result.";
        return;
      }
      attempt = found;
      render();
    };
    $("retry-index").onclick = () => loadOverview();
    $("retry").onclick = () =>
      loadCase(
        new URL(location.href).searchParams.get("case") || "bird-8796",
        true,
      );
    $("export").onclick = () => {
      try {
        const value = manifest(),
          url = URL.createObjectURL(
            new Blob([JSON.stringify(value, null, 2) + "\n"], {
              type: "application/json",
            }),
          ),
          a = document.createElement("a");
        a.href = url;
        a.download = `${value.case_id}-${arm}-${replicate}-${attempt}.json`;
        a.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
      } catch (error) {
        $("status").textContent = error.message;
      }
    };
    document.querySelectorAll("[data-copy]").forEach(
      (button) =>
        (button.onclick = async () => {
          try {
            if (!current) throw new Error("No case loaded");
            await navigator.clipboard.writeText(
              current.pair[button.dataset.copy],
            );
            button.textContent = "Copied SQL";
          } catch {
            $("status").textContent =
              "Clipboard unavailable. Select and copy the SQL text directly.";
          }
        }),
    );
    $("search").oninput = () => {
      shown = 30;
      cases();
    };
    $("more-cases").onclick = () => {
      shown += 30;
      cases();
    };
    $("theme").onclick = () => {
      document.body.classList.toggle("dark");
      $("theme").textContent = document.body.classList.contains("dark")
        ? "Light theme"
        : "Dark theme";
    };
    $("text-size").onclick = () => {
      const now = Number(
        getComputedStyle(document.documentElement).getPropertyValue(
          "--font-scale",
        ),
      );
      const next = now >= 2.5 ? 1 : Math.min(2.5, now + 0.5);
      if (window.adjSize) window.adjSize(next - now);
      else
        document.documentElement.style.setProperty(
          "--font-scale",
          String(next),
        );
      $("text-size").textContent = `Text ${Math.round(next * 100)}%`;
    };
    $("edit-open").onclick = () => window.openEditor?.();
    $("source-open").onclick = () => window.openSourceEditor?.();
    $("play").onclick = () => {
      if (flowTimer) {
        flowStop();
        return;
      }
      if (matchMedia("(prefers-reduced-motion: reduce)").matches) {
        flowStep();
        return;
      }
      document.querySelector(".opening-figure").classList.add("playing");
      $("play").textContent = "Pause replay";
      flowStep();
      flowTimer = setTimeout(flowStop, 6000);
    };
    $("next-step").onclick = () => {
      flowStop();
      flowStep();
    };
    $("reset-flow").onclick = () => {
      flowStop();
      step = 2;
      flowStep();
    };
    $("try-sql").onclick = () => {
      $("scratch").open = true;
      $("scratch").scrollIntoView();
      $("start-scratch").focus();
    };
    $("scratch-export").onclick = () => {
      const saved = scratchInput(),
        snapshot = {
          schema: "sql-diff-bench-scratchpad-v1",
          source_case: saved.case_id,
          runtime: "sql.js 1.17.0 / SQLite 3.54.1",
          schema_sql: saved.schema_sql,
          tables: saved.tables,
          queries: [$("scratch-original").value, $("scratch-corrected").value],
          scope: "User experiment, excluded from registered results.",
        };
      const url = URL.createObjectURL(
          new Blob([JSON.stringify(snapshot, null, 2) + "\n"], {
            type: "application/json",
          }),
        ),
        a = document.createElement("a");
      a.href = url;
      a.download = "sql-scratchpad.json";
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    };
    $("start-scratch").onclick = startScratch;
    $("reset-scratch").onclick = () => {
      cancelWorker();
      startScratch();
    };
    $("cancel-scratch").onclick = () => cancelWorker();
    $("run-scratch").onclick = runScratch;
    new IntersectionObserver((entries) => {
      if (!entries[0].isIntersecting) flowStop();
    }).observe(document.querySelector(".opening-figure"));
  }
  async function loadOverview() {
    $("retry-index").hidden = true;
    try {
      const [rows, summary] = await Promise.all([
        fetchJSON("data/index.json"),
        fetchJSON("data/summary.json"),
      ]);
      index = rows;
      cases();
      chart(summary);
    } catch (error) {
      $("search-count").textContent = error.message;
      $("retry-index").hidden = false;
    }
  }
  async function init() {
    bind();
    await loadOverview();
    const id = new URL(location.href).searchParams.get("case") || "bird-8796";
    await loadCase(id, true);
  }
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) flowStop();
  });
  document.addEventListener("ui-content-restored", () => {
    cancelWorker();
    flowStop();
    init();
  });
  init();
})();
