import React, {useState} from "react"
import {api, defaultProfile, cities, allergens, diets, pretty} from "./api"

export function ProfileFields({profile:p, setProfile}) {
  function update(values) { setProfile({...p, ...values}) }
  return <>
    <div className="pair">
      <label>City<select value={p.city} onChange={e=>update({city:e.target.value, lat:null, lng:null})}>
        {cities.map(city=><option key={city}>{city}</option>)}
      </select></label>
      <label>Diet<select value={p.diet} onChange={e=>update({diet:e.target.value})}>
        {Object.entries(diets).map(([id,name])=><option key={id} value={id}>{name}</option>)}
      </select></label>
    </div>
    <label>Budget per cart (₹)<input type="number" min="1" max="100000" required value={p.budget || ""}
      onChange={e=>update({budget:Number(e.target.value)})}/></label>
    <label>Delivery address<input value={p.address} minLength="2" maxLength="220" required
      onChange={e=>update({address:e.target.value})}/></label>
    <details><summary>Delivery coordinates</summary>
      <p className="muted">Optional. Without a pin, ETA uses the city centre.</p>
      <div className="pair">{["lat","lng"].map(k=><label key={k}>{k==="lat"?"Latitude":"Longitude"}
        <input type="number" step="any" min={k==="lat"?-90:-180} max={k==="lat"?90:180}
          value={p[k]??""} onChange={e=>update({[k]:e.target.value===""?null:Number(e.target.value)})}/>
      </label>)}</div>
    </details>
    <fieldset><legend>Allergens to exclude</legend>
      <div className="flex flex-wrap gap-2 mt-2">{allergens.map(a=><label key={a} className="chip">
        <input type="checkbox" checked={p.allergens.includes(a)}
          onChange={e=>update({allergens:e.target.checked?[...p.allergens,a]:p.allergens.filter(x=>x!==a)})}/>
        {pretty(a)}
      </label>)}</div>
    </fieldset>
    <label className="check"><input type="checkbox" checked={p.remember}
      onChange={e=>update({remember:e.target.checked})}/>Suggest my last delivered dish when I ask</label>
  </>
}

export function Account({onLogin, invite}) {
  const [mode, setMode] = useState("Demo")
  const [p,setP] = useState(defaultProfile)
  const [error,setError] = useState("")
  const [busy,setBusy] = useState(false)
  async function submit(event) {
    event.preventDefault()
    const data = Object.fromEntries(new FormData(event.target))
    setBusy(true); setError("")
    try {
      const result = mode==="Demo" ? await api("/api/eval/token", null, p) :
        await api("/api/auth/"+(mode==="Sign up"?"signup":"login"), null,
          mode==="Sign up"?{...data,profile:p}:data)
      onLogin(result.token)
    } catch(err) {setError(err.message)} finally {setBusy(false)}
  }
  return <main className="login">
    <div className="brand">Twiggy <span>Genie</span></div>
    <h1>{invite?"Join a group order":"What are you craving?"}</h1>
    <p className="muted">Simulated orders only. No payment or real delivery.</p>
    <div className="tabs">{["Demo","Log in","Sign up"].map(m=>
      <button key={m} aria-pressed={mode===m} onClick={()=>{setMode(m);setError("")}}>{m}</button>)}</div>
    <form onSubmit={submit} className="form">
      {mode!=="Demo" && <>
        <label>Email<input type="email" name="email" required autoComplete="email"/></label>
        <label>Password<input type="password" name="password" minLength="10" maxLength="128" required
          autoComplete={mode==="Sign up"?"new-password":"current-password"} placeholder="At least 10 characters"/></label>
      </>}
      {mode!=="Log in" && <ProfileFields profile={p} setProfile={setP}/>}
      {error && <p role="alert">{error}</p>}
      <button disabled={busy} className="primary">{busy?"Connecting…":mode==="Demo"?"Start demo":mode}</button>
    </form>
    <p className="muted mt-3">Demo data expires in four hours. Use a fictional address. Chat requests can be processed by Groq.</p>
  </main>
}
