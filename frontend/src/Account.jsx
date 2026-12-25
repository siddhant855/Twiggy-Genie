import React, {useState} from "react"
import {api, defaultProfile, cities, allergens, diets, pretty} from "./api"

import {ArrowRight, CircleHelp, MapPin, Leaf, ShieldCheck, X, Soup, Check, Mic, ShoppingBag} from "lucide-react"

export function Mark(){
  return <svg aria-hidden="true" viewBox="0 0 50 50" width="42" height="42" className="mark">
    <path fill="#f86324" d="M2 19H46Q45 37 30 40L23 46L22 41Q5 40 2 19Z"/>
    <path stroke="#fff" strokeWidth="3" fill="none" strokeLinecap="round" d="M15 26v2m17-2v2m-12 3q4 5 8 0"/>
    <path fill="currentColor" d="M24 17Q24 4 40 5Q39 16 24 17M21 17Q10 17 9 7Q20 7 21 17"/>
    <path fill="#f86324" d="M44 0Q45 6 50 6Q45 7 44 12Q43 7 38 6Q43 5 44 0"/>
  </svg>
}
export function Brand(){return <div className="brand"><Mark/>Twiggy<span>Genie</span></div>}

export function Help(){
  const modal=React.useRef(null)
  return <>
    <button type="button" className="quiet" onClick={()=>modal.current.showModal()}><CircleHelp/>How it works</button>
    <dialog className="guide" ref={modal} aria-labelledby="help-title">
      <div className="between"><h2 id="help-title">How it works</h2><button className="icon" onClick={()=>modal.current.close()} aria-label="Close help"><X/></button></div>
      <div><Leaf/><p><b>Set your preferences</b>Choose your diet, budget and exclusions. Use a fictional address for this demo.</p></div>
      <div><Mic/><p><b>Tell Genie what sounds good</b>Type in English or Hinglish, or use your mic. Try “Spicy veg food under ₹300.”</p></div>
      <div><ShoppingBag/><p><b>Review your cart</b>Change items or invite friends. Each cart stays with one restaurant.</p></div>
      <div><ShieldCheck/><p><b>Confirm before ordering</b>Approve the preview by hand. Orders above ₹2,000 need two approvals. All deliveries are simulated.</p></div>
      <small>Menu labels can be incomplete. This demo cannot guarantee allergy safety. Groq may process messages. Voice features depend on your browser.</small>
    </dialog>
  </>
}

export function Mascot(){
  return <svg className="mascot" viewBox="0 0 490 324" aria-hidden="true" fill="none">
    <ellipse fill="#eadbc1" cx="243" cy="301" rx="163" ry="9"/>
    <g stroke="#153f34" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round">
      <g className="twinkles" fill="#ffbd37">
        <path d="M78 54q4 22 19 23-17 5-19 23-4-19-20-23 16-3 20-23Z"/>
        <path d="M377 218q3 18 17 21-15 4-17 21-4-18-17-21 14-3 17-21Z"/>
        <path d="M412 46q2 12 13 15-11 3-13 15-2-12-13-15 11-3 13-15Z"/>
      </g>
      <path d="M121 222q-23-6-43 11 31 18 43-11Z" fill="#8bc874"/>
      <path d="M118 224l-23 7m-49-84 10 2m-9 16 9-5m307-92 8-10m1 20 13-6"/>
      <g strokeWidth="13"><path d="M216 205q-3 40-49 53m85-47q0 21 37 48"/></g>
      <path d="M188 248l-20-12-17 18 22 17Z" fill="#fff9ea"/>
      <path d="M184 254l-19-13m115 22 14-11" stroke="#fe652c"/>
      <path d="M265 255l19-13 15 18-21 16Z" fill="#fff9ea"/>
      <path d="M272 257l16-11"/>
      <path d="M181 272q-21 0-25-26l-13-5-14 9q-24-11-42 8-11 13 1 21l70 17q9 2 14-7Z" fill="#248064"/>
      <path d="M86 268l87 20-3 8q-3 5-13 3l-71-18q-6-4 0-13Z" fill="#fff6da"/>
      <path d="M133 249l-7 9m18-6-7 9" stroke="#fff6da"/>
      <path d="M278 264l19-12 19 9q24-19 41 5 7 11-6 16l-64 17q-10 3-12-7l-5-19Z" fill="#248064"/>
      <path d="M274 287l85-21 2 8q0 6-7 9l-67 17q-11 2-13-13Z" fill="#fff6da"/>
      <path d="M309 261l7 9m-17-5 7 8" stroke="#fff6da"/>
      <path d="M147 143Q91 119 92 184M322 156Q385 175 401 123" strokeWidth="10"/>
      <path d="M76 180q-8 7-5 19 2 8 9 7 1 8 10 7 5 5 12 1 8-5 2-17 14 3 6-10-9-16-34-7Z" fill="#fff9ea"/>
      <path d="M80 205l-1-9m11 15-2-13" strokeWidth="3"/>
      <g className="wave" fill="#fff9ea">
        <path d="M381 119q-8-18-5-24 4-7 11 1l7 9-5-23q-1-12 9-9 4 1 10 23l11-14q8-7 12 1 2 5-10 23l11-2q10 1 5 10-17 23-38 21Z"/>
        <path d="M394 105q22-4 16 10-8 0-13 7m-10-1 15 9q6 3 2 10t-11 3l-16-10q-9-10 0-14 4-2 10 2Z"/>
      </g>
      <g transform="rotate(-5 235 155)">
        <path d="M238 108L333 19q7-5 10 3l-86 98Zm15 7 107-66q8-2 7 7l-99 73Z" fill="#f2af54"/>
        <path d="M121 115Q161 78 341 111L343 125H121Z" fill="#9b3921"/>
        <path d="M142 124q-22-17-10-31-8-27 19-24 9-20 24-6 20-8 23 29l-12 31Z" fill="#70b567"/>
        <path d="M153 80l21 38m-29-23 18 3 4-18" strokeWidth="3"/>
        <path d="M170 119q-1-28 15-32 0-23 20-21 11-18 27-4 19-2 22 17 21-6 26 16 17 5 8 30Z" fill="#fff8dc"/>
        <path d="M209 79l6-4m12 11 4 5m-34 1-3 8m49-24 4 4m10 18 4 2m-45-1 4-2" strokeWidth="3" stroke="#d39043"/>
        <path d="M260 122q1-27 24-29 14-22 30-1 21-3 12 20l-18 15Z" fill="#95c75c"/>
        <path d="M276 117l29-16m-10 5 1-8" strokeWidth="3"/>
        <path d="M145 119q22-41 44 0Z" fill="#f55631"/>
        <path d="M120 120Q129 202 209 220l5 10h43l5-10q68-12 81-100Z" fill="#ff7435"/>
        <path d="M135 132q19 75 118 77 49-1 76-45-26 48-70 53l-4 10h-39l-6-10q-70-17-86-85Z" fill="#ee4b20" stroke="none"/>
        <path d="M123 113q110 6 218 0c13-1 13 17 1 18q-112 7-221 0c-14-2-11-18 2-18Z" fill="#ff984d"/>
        <g fill="#153f34" stroke="none"><ellipse cx="204" cy="160" rx="6" ry="10"/><ellipse cx="267" cy="160" rx="6" ry="10"/></g>
        <path d="M219 170q19 27 34-1Z" fill="#153f34"/>
        <path d="M229 180q6-6 15-1-6 7-15 1" fill="#ffb3a5" stroke="none"/>
        <path d="M181 174l9-2m91 2 9-2" stroke="#ffcca4" strokeWidth="7"/>
        <path d="M141 147l4 11" stroke="#ffd39f" strokeWidth="6"/>
      </g>
      <path d="M182 45q-13-10 0-24m29 15q-12-10 1-23m26 32q-12-10 2-23" strokeWidth="4"/>
      <path d="M47 111q-12-28-36-23 1 24 36 23Z" fill="#83bc6d"/>
      <path d="M45 110l-21-13"/>
      <path d="M405 207q27-9 33-34 6-17 20-7 14 13-11 32-18 14-42 9Z" fill="#f85629"/>
      <path d="M438 171q5-15 17-9l7-9m-24 18 12-1 8 9" stroke="#227956"/>
      <path d="M69 269l-18 1m11 11H32m337 7 15 1m13-11 17-2" strokeWidth="3"/>
    </g>
  </svg>
}

export function ProfileFields({profile:p, setProfile}) {
  function update(values) { setProfile({...p, ...values}) }
  return <>
    <div className="pair">
      <label>City<div className="field"><MapPin/><select value={p.city} onChange={e=>update({city:e.target.value, lat:null, lng:null})}>
        {cities.map(city=><option key={city}>{city}</option>)}
      </select></div></label>
      <label>Diet<div className="field"><Leaf/><select value={p.diet} onChange={e=>update({diet:e.target.value})}>
        {Object.entries(diets).map(([id,name])=><option key={id} value={id}>{name}</option>)}
      </select></div></label>
    </div>
    <label>Budget per cart (₹)<input type="number" min="1" max="100000" required value={p.budget || ""}
      onChange={e=>update({budget:Number(e.target.value)})}/></label>
    <label>Delivery address<input value={p.address} minLength="2" maxLength="220" required
      onChange={e=>update({address:e.target.value})}/></label>
    <details className="coords"><summary>Delivery coordinates</summary>
      <p className="muted">Optional. Without a pin, ETA uses the city centre.</p>
      <div className="pair">{["lat","lng"].map(k=><label key={k}>{k==="lat"?"Latitude":"Longitude"}
        <input type="number" step="any" min={k==="lat"?-90:-180} max={k==="lat"?90:180}
          value={p[k]??""} onChange={e=>update({[k]:e.target.value===""?null:Number(e.target.value)})}/>
      </label>)}</div>
    </details>
    <fieldset><legend>Allergens to exclude <span>(optional)</span></legend>
      <div className="flex flex-wrap gap-2 mt-2">{allergens.map(a=><label key={a} className="chip">
        <input type="checkbox" checked={p.allergens.includes(a)}
          onChange={e=>update({allergens:e.target.checked?[...p.allergens,a]:p.allergens.filter(x=>x!==a)})}/>
        <Check/>{pretty(a)}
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
  return <div className="entry">
    <header className="top"><Brand/><Help/></header>
    <main className="landing">
      <section className="hero">
        <div className="eyebrow"><span/> AI FOOD ASSISTANT</div>
        <h1>What are you<br/><em>craving?</em></h1>
        <p>Tell Genie what sounds good. Get dishes that fit your taste, budget and delivery time.</p>
        <Mascot/>
      </section>
      <section className="access panel">
        <h2>{invite?"Join a group order":mode==="Demo"?"Your preferences":mode==="Sign up"?"Create your account":"Welcome back"}</h2>
        <div className="tabs">{["Demo","Log in","Sign up"].map(m=>
          <button key={m} disabled={busy} aria-pressed={mode===m} onClick={()=>{setMode(m);setError("")}}>{m}</button>)}</div>
        <form onSubmit={submit} className="form">
          {mode!=="Demo" && <>
            <label>Email<input type="email" name="email" required autoComplete="email" placeholder="you@example.com"/></label>
            <label>Password<input type="password" name="password" minLength="10" maxLength="128" required
              autoComplete={mode==="Sign up"?"new-password":"current-password"} placeholder="At least 10 characters"/></label>
          </>}
          {mode!=="Log in" && <ProfileFields profile={p} setProfile={setP}/>}
          {error && <p role="alert">{error}</p>}
          <button disabled={busy} className="primary">{busy?"Connecting…":mode==="Demo"?"Start demo":mode}<ArrowRight/></button>
        </form>
        <small className="fine"><ShieldCheck/> Simulated orders only. No payments or deliveries.</small>
        <small className="legal">{mode==="Demo"?"Demo expires in 4 hours. ":""}Use a fictional address. Groq may process chats.</small>
      </section>
    </main>
  </div>
}
