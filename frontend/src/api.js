const root = (import.meta.env.VITE_API_BASE_URL || (import.meta.env.PROD ? window.location.origin : "http://127.0.0.1:8000")).replace(/\/$/, "")

export async function request(path, token, data, method, signal) {
  const res = await fetch(root + path, {
    signal, method: method || (data ? "POST" : "GET"),
    headers: {
      ...(token ? {Authorization: "Bearer " + token} : {}),
      ...(data ? {"Content-Type": "application/json"} : {})
    },
    body: data ? JSON.stringify(data) : undefined
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    const error = new Error(err.message || "Server returned " + res.status)
    error.status = res.status
    throw error
  }
  return res
}

export async function api(...args) {
  return (await request(...args)).json()
}

export async function stream(path, token, data, signal, onEvent) {
  const response = await request(path, token, data, undefined, signal)
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  let buffer = ""
  let complete = false
  try {
    while (true) {
      const {value, done} = await reader.read()
      if (done) break
      buffer += value
      const chunks = buffer.replaceAll("\r\n", "\n").split("\n\n")
      buffer = chunks.pop()
      for (const block of chunks) {
        if (block.startsWith(":") || !block.trim()) continue
        const kind = block.match(/^event: (.+)$/m)?.[1]
        const content = block.match(/^data: (.+)$/m)?.[1]
        if (!kind || !content) continue
        const parsed = JSON.parse(content)
        if (kind === "error") throw new Error(parsed.message)
        if (kind === "done") complete = true
        onEvent(kind, parsed)
      }
    }
    if (path === "/api/chat" && !complete) throw new Error("Connection interrupted. Check orders before retrying.")
  } finally {
    await reader.cancel().catch(() => {})
  }
}

export const defaultProfile = {
  city:"Bengaluru", diet:"veg", allergens:[], budget:500, address:"City centre (simulated)",
  lat:null, lng:null, remember:false
}
export const diets = {veg:"Vegetarian", jain:"Jain", eggetarian:"Eggetarian", nonveg:"Non-veg / all"}
export const cities = ["Bengaluru","Chennai","Delhi","Hyderabad","Mumbai","Pune"]
export const allergens = ["dairy","egg","gluten","peanut","shellfish","soy","tree_nut"]
export const pretty = text => text.replaceAll("_", " ")
