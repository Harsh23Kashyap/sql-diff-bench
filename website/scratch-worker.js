/* A disposable SQLite worker; it never writes back to saved evidence. */
importScripts("vendor/sql-wasm.js");
let SQL;
const ready = initSqlJs({
  locateFile: (file) => new URL(`vendor/${file}`, self.location.href).href,
}).then((value) => {
  SQL = value;
  postMessage({ type: "ready" });
});
function decode(cell) {
  switch (cell.type) {
    case "null":
      return null;
    case "integer":
      return BigInt(cell.value);
    case "real":
      return Number(cell.value);
    case "text":
      return cell.value;
    case "blob":
      return Uint8Array.from(cell.value.match(/../g) || [], (v) =>
        parseInt(v, 16),
      );
    default:
      throw Error("Unknown input cell type");
  }
}
function encode(value) {
  if (value === null) return { type: "null" };
  if (typeof value === "bigint")
    return { type: "integer", value: String(value) };
  if (typeof value === "number") return { type: "real", value: String(value) };
  if (value instanceof Uint8Array)
    return {
      type: "blob",
      value: Array.from(value, (v) => v.toString(16).padStart(2, "0")).join(""),
    };
  return { type: "text", value: String(value) };
}
const quote = (name) => '"' + name.replaceAll('"', '""') + '"';
function execute(manifest, sql) {
  if (sql.length > 65536)
    throw Error("Keep each query below 65,536 characters.");
  const db = new SQL.Database();
  try {
    db.exec("PRAGMA hard_heap_limit=33554432; PRAGMA foreign_keys=ON;");
    db.exec(manifest.schema_sql);
    db.exec("BEGIN");
    for (const table of manifest.tables) {
      if (!table.rows.length) continue;
      const statement = db.prepare(
        `INSERT INTO ${quote(table.name)} (${table.columns.map(quote).join(",")}) VALUES (${table.columns.map(() => "?").join(",")})`,
      );
      try {
        for (const row of table.rows) {
          statement.run(row.map(decode));
        }
      } finally {
        statement.free();
      }
    }
    db.exec("COMMIT");
    if (db.exec("PRAGMA foreign_key_check").length)
      throw Error("Input violates a foreign-key constraint.");
    const statements = [];
    for (const statement of db.iterateStatements(sql))
      statements.push(statement.getSQL());
    if (
      statements.length !== 1 ||
      !/^\s*(?:SELECT|WITH)\b/i.test(statements[0])
    )
      throw Error("Use one SELECT or WITH statement.");
    db.exec("PRAGMA query_only=ON");
    const statement = db.prepare(statements[0]);
    const rows = [];
    let columns;
    try {
      columns = statement.getColumnNames().length;
      while (statement.step()) {
        if (rows.length >= 2048)
          throw Error("Result exceeded the 2,048-row limit.");
        rows.push(statement.get(null, { useBigInt: true }).map(encode));
      }
    } finally {
      statement.free();
    }
    return { status: "ok", columns, rows };
  } finally {
    db.close();
  }
}
function bag(output) {
  return JSON.stringify([
    output.columns,
    output.rows
      .map((row) =>
        JSON.stringify(
          row.map((cell) =>
            cell.type === "integer" || cell.type === "real"
              ? {
                  type: "number",
                  value:
                    cell.type === "real" && Number.isInteger(Number(cell.value))
                      ? String(BigInt(Number(cell.value)))
                      : cell.value,
                }
              : cell,
          ),
        ),
      )
      .sort(),
  ]);
}
onmessage = async ({ data }) => {
  if (data.type !== "run") return;
  try {
    await ready;
    const outputs = data.queries.map((sql) => execute(data.manifest, sql));
    const db = new SQL.Database();
    let version;
    try {
      version = db.exec("select sqlite_version()")[0].values[0][0];
    } finally {
      db.close();
    }
    postMessage({
      outputs,
      version,
      different: bag(outputs[0]) !== bag(outputs[1]),
    });
  } catch (error) {
    postMessage({ error: error.message });
  }
};
