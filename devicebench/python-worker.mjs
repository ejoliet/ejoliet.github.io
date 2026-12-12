import { loadPyodide } from "./runtime/pyodide.mjs"
const output = (text) => self.postMessage({ type: "output", text: text.slice(0, 8192) })
let py,
  started,
  timer,
  n = 0
function fail(error) {
  clearInterval(timer)
  self.postMessage({ type: "error", text: String(error).slice(-4000) })
}
function event(name) {
  py.globals.set("_event_name", name)
  py.globals.set("_elapsed", Math.round(performance.now() - started))
  py.runPython("on_event(_event_name, _elapsed)")
}
self.onmessage = async ({ data }) => {
  try {
    if (data.key) {
      if (timer && ["tap", "double", "hold"].includes(data.key)) event(data.key)
      return
    }
    if (py) return
    const print = (s) => {
      if (n++ < 80) output(s)
    }
    py = await loadPyodide({
      indexURL: new URL("./runtime/", self.location.href).href,
      stdout: print,
      stderr: print,
    })
    setInterval(() => (n = 0), 1000)
    py.globals.set("_paint", (color, effect, brightness) =>
      self.postMessage({ type: "led", color, effect, brightness }),
    )
    py.runPython(data.api)
    py.runPython(data.source, { filename: "playground.py" })
    if (!py.runPython("callable(on_event)")) {
      self.postMessage({ type: "done" })
      return
    }
    started = performance.now()
    event("start")
    self.postMessage({ type: "ready" })
    timer = setInterval(() => {
      try {
        event("tick")
      } catch (e) {
        fail(e)
      }
    }, 100)
  } catch (e) {
    fail(e)
  }
}
