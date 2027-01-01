import * as duckdb from "@duckdb/duckdb-wasm";
window.openDB = async () => {
  const worker = new Worker("duckdb-browser-mvp.worker.js");
  const db = new duckdb.AsyncDuckDB(new duckdb.VoidLogger(), worker);
  await db.instantiate("duckdb-mvp.wasm");
  const file = document.querySelector('input').files[0];
  await db.registerFileBuffer('sample.parquet',new Uint8Array(await file.arrayBuffer()));
  const conn = await db.connect();
  window.execute = async sql => {
    const t = performance.now();
    const result = await conn.query(sql);
    const arrays = result.schema.fields.map((_,i)=>result.getChildAt(i).toArray());
    const ms = performance.now()-t;
    return [ms, arrays.map(a=>{
      const bytes = new Uint8Array(a.buffer, a.byteOffset, a.byteLength);
      let text = "";
      for(let i=0;i<bytes.length;i+=8192) text+=String.fromCharCode(...bytes.subarray(i,i+8192));
      return btoa(text);
    })];
  };
  return [await db.getVersion(), (await conn.query("select current_setting('threads') as n")).getChildAt(0).get(0).toString()];
};
