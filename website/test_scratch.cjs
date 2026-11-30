const fs = require("node:fs"),
  vm = require("node:vm"),
  path = require("node:path"),
  assert = require("node:assert/strict");
const init = require("./vendor/sql-wasm.js");
let receive;
const context = {
  URL,
  Uint8Array,
  BigInt,
  Number,
  JSON,
  Error,
  console,
  self: { location: { href: "http://localhost/scratch-worker.js" } },
  importScripts() {},
  initSqlJs: () =>
    init({ locateFile: (f) => path.join(__dirname, "vendor", f) }),
  postMessage(value) {
    receive?.(value);
  },
};
vm.createContext(context);
vm.runInContext(
  fs.readFileSync(path.join(__dirname, "scratch-worker.js"), "utf8"),
  context,
);
const wait = () => new Promise((resolve) => (receive = resolve));
(async () => {
  await wait();
  const original = JSON.parse(
    fs.readFileSync(path.join(__dirname, "data/opening.json")),
  );
  async function run(queries, manifest = original) {
    const pending = wait();
    await context.onmessage({ data: { type: "run", manifest, queries } });
    return pending;
  }
  let value = await run(Object.values(original.queries));
  assert.equal(value.different, original.discovered);
  assert.equal(value.version, "3.54.1");
  assert(
    (await run(["SELECT 1; SELECT 2", "SELECT 1"])).error.includes(
      "one SELECT",
    ),
  );
  assert(
    (
      await run(["WITH x AS (SELECT 1) DELETE FROM businesses", "SELECT 1"])
    ).error.includes("readonly"),
  );
  assert(
    (await run(["SELECT * FROM no_such_table", "SELECT 1"])).error.includes(
      "no such table",
    ),
  );
  assert(
    (
      await run([
        "WITH RECURSIVE x(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM x WHERE n<2049) SELECT n FROM x",
        "SELECT 1",
      ])
    ).error.includes("2,048"),
  );
  const exact = {
    schema_sql: "CREATE TABLE t(x INTEGER)",
    tables: [
      {
        name: "t",
        columns: ["x"],
        rows: [[{ type: "integer", value: "1152921504606846977" }]],
      },
    ],
  };
  value = await run(["SELECT x FROM t", "SELECT 1152921504606846977"], exact);
  assert.equal(value.different, false);
  assert.equal(value.outputs[0].rows[0][0].value, "1152921504606846977");
  assert(
    (
      await run(["SELECT zeroblob(40000000)", "SELECT 1"], exact)
    ).error.includes("memory"),
  );
  console.log(
    JSON.stringify({
      passed: true,
      checks: [
        "saved witness",
        "SQLite version",
        "multiple statements",
        "read-only",
        "query errors",
        "row cap",
        "exact large integers",
        "32MiB heap cap",
      ],
      browser_deadline: "requires native browser QA",
    }),
  );
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
