import React, {useEffect, useRef, useState} from "react"
import {createRoot} from "react-dom/client"
import {api,diets,pretty,stream} from "./api"
import {Account,ProfileFields,Brand,Mark,Help,Mascot} from "./Account"
import {Guest,Share} from "./Group"
import {MapPin, UserRound, LogOut, ShoppingBag, ArrowUpRight, Bell, Workflow, ChevronDown, LoaderCircle, Check, CircleAlert, Square, Mic, ArrowUp, Volume2, RefreshCw, Store, Minus, Plus, Clock3, ArrowRight, History, ShieldCheck, Flame, Utensils, Languages, Heart} from "lucide-react"
import "@fontsource-variable/dm-sans"
import "@fontsource-variable/fraunces"
import "@fontsource-variable/fraunces/wght-italic.css"
import "./style.css"

const recognition = window.SpeechRecognition || window.webkitSpeechRecognition
const finished = o => ["DELIVERED","CANCELLED"].includes(o.status)
const shortcuts = [
  [Flame,"Spicy under ₹300","Order something spicy under ₹300"],
  [Utensils,"Lunch ideas","Show me lunch options"],
  [Languages,"Try Hinglish","Veg khana ₹350 ke andar"],
  [Heart,"My usual","My usual"]
]
const steps=["PLACED","ACCEPTED","PREPARING","OUT_FOR_DELIVERY","DELIVERED"]
const stamp=()=>new Date().toLocaleTimeString("en-IN",{hour:"numeric",minute:"2-digit"})
function Diet({type}){return <i aria-hidden="true" className={"diet "+type}/>}
const id = () => crypto.randomUUID()

function Workspace({token,exit}) {
  const [profile,setProfile]=useState(null), [edit,setEdit]=useState(null)
  const [cart,setCart]=useState(null), [orders,setOrders]=useState([])
  const [messages,setMessages]=useState([]), [question,setQuestion]=useState("")
  const [approval,setApproval]=useState(null), [busy,setBusy]=useState(false)
  const [error,setError]=useState(""), [listen,setListen]=useState(false)
  const [speak,setSpeak]=useState(false), [dictated,setDictated]=useState(false)
  const end=useRef(null), microphone=useRef(null), active=useRef(null), version=useRef(-1)
  const focusOrder=orders.find(o=>!finished(o))?.order_id

  function report(e){
    if(e.status===401) {exit();return}
    if(e.name!=="AbortError") setError(e.message)
  }
  function updateCart(next){
    if(next.version<version.current)return
    version.current=next.version
    setCart(next)
    setApproval(prev=>prev && prev.version===next.version?prev:null)
  }
  async function refresh(){
    try{
      const [p,c,o]=await Promise.all([api("/api/profile",token),api("/api/cart",token),api("/api/orders",token)])
      setProfile(p);updateCart(c.cart);setOrders(o)
    }catch(e){report(e)}
  }
  useEffect(()=>{
    refresh()
    return ()=>{active.current?.abort();microphone.current?.abort();window.speechSynthesis?.cancel()}
  },[])
  useEffect(()=>{
    if(busy||!profile)return
    const timer=setInterval(async()=>{
      if(document.hidden)return
      try {updateCart((await api("/api/cart",token)).cart)} catch(e){report(e)}
    },10000)
    return ()=>clearInterval(timer)
  },[busy,profile])
  useEffect(()=>{
    if(!approval)return
    const timer=setTimeout(()=>{setApproval(null);setError("Preview expired. Review the cart again.")},
      Math.max(0,Date.parse(approval.expires)-Date.now()))
    return ()=>clearTimeout(timer)
  },[approval])
  useEffect(()=>{const log=end.current?.parentElement;if(log)log.scrollTop=log.scrollHeight},[messages])
  function orderEvent(order,notify=true){
    setOrders(old=>[order,...old.filter(o=>o.order_id!==order.order_id)].sort((a,b)=>Date.parse(b.placed_at)-Date.parse(a.placed_at)))
    if(notify)setMessages(old=>[...old,{key:id(),role:"status",text:"Order "+order.order_id.slice(0,8)+" · "+pretty(order.status).toLowerCase()}])
  }
  useEffect(()=>{
    if(!focusOrder)return
    const controller=new AbortController()
    let timer
    let previous=orders.find(o=>o.order_id===focusOrder)?.status
    async function track(){
      try{
        await stream("/api/orders/"+focusOrder+"/events",token,null,controller.signal,(kind,o)=>{
          if(kind==="order" && previous!==o.status) {previous=o.status;orderEvent(o)}
        })
      } catch(e){ if(e.status===401){report(e);return} }
      if(!controller.signal.aborted)timer=setTimeout(track,4000)
    }
    track()
    return ()=>{controller.abort();clearTimeout(timer)}
  },[focusOrder])

  async function save(e){
    e.preventDefault();setError("")
    try{
      await api("/api/profile",token,edit,"PUT")
      setEdit(null);setApproval(null);await refresh()
      setMessages(old=>[...old,{key:id(),role:"status",text:"Profile updated and cart cleared."}])
    }catch(err){report(err)}
  }
  async function send(value,extras={}){
    const text=value.trim()
    if(!text||busy)return
    const reply=id()
    setBusy(true);setQuestion("");setError("");setApproval(null);setDictated(false)
    setMessages(old=>[...old,{key:id(),role:"user",time:stamp(),text},{key:reply,role:"bot",time:stamp(),text:"",tools:[]}])
    const update=fn=>setMessages(old=>old.map(m=>m.key===reply?fn(m):m))
    const controller=new AbortController()
    active.current=controller
    let cartVersion=version.current
    try{
      await stream("/api/chat",token,{message:text,approval:approval?.approval||null,...extras},controller.signal,(kind,p)=>{
        if(kind==="tool")update(m=>({...m,tools:p.phase==="start"?[...m.tools,p]:
          m.tools.map((tool,i)=>i===m.tools.length-1?p:tool)}))
        if(kind==="delta")update(m=>({...m,text:m.text+p.text}))
        if(kind==="choices")update(m=>({...m,choices:p}))
        if(kind==="cart"){cartVersion=p.version;updateCart(p)}
        if(kind==="preview")setApproval({...p,version:cartVersion})
        if(kind==="order")orderEvent(p,false)
        if(kind==="done"){
          update(m=>({...m,text:p.text,mode:p.usage.mode}))
          if(speak&&"speechSynthesis" in window){
            window.speechSynthesis.cancel()
            const speech=new SpeechSynthesisUtterance(p.text);speech.lang="en-IN";window.speechSynthesis.speak(speech)
          }
        }
      })
    }catch(e){
      setApproval(null);report(e)
      update(m=>({...m,text:"Unable to finish that turn. Review cart and orders before retrying."}))
    }finally{await refresh();setBusy(false)}
  }
  function dictate(){
    if(listen){microphone.current?.stop();return}
    const mic=new recognition()
    mic.lang="en-IN"
    mic.onresult=e=>{setQuestion(e.results[0][0].transcript);setDictated(true)}
    mic.onend=()=>setListen(false)
    mic.onerror=()=>{setError("Speech unavailable. Check microphone permission or type instead.");setListen(false)}
    microphone.current=mic
    try{mic.start();setListen(true)}catch(e){report(e)}
  }
  if(!profile)return <main className="login">{error||"Loading your profile…"}
    {error&&<div className="flex gap-2"><button onClick={refresh}>Retry</button><button onClick={exit}>Sign out</button></div>}
    {error&&<button className="mt-3" disabled={busy} onClick={()=>send("clear cart")}>Reset cart</button>}</main>

  return <div className="shell">
    <header className="top">
      <Brand/>
      <nav>
        <span className="place"><MapPin/>{profile.city}</span>
        <button disabled={busy} onClick={()=>{setError("");setEdit(edit?null:profile)}}><UserRound/>{edit?"Close":"Profile"}</button>
        <button className="quiet" aria-label="Sign out" title="Sign out" disabled={busy} onClick={async()=>{try{await api("/api/auth/logout",token,null,"POST")}catch(e){report(e)}finally{exit()}}}><LogOut/><span>Sign out</span></button>
      </nav>
    </header>
    {error&&<div role="alert" className="between">{error}<button onClick={()=>setError("")}>Dismiss</button></div>}
    {edit?<form className="form login" onSubmit={save}><h1>Your profile</h1>
      <ProfileFields profile={edit} setProfile={setEdit}/>
      <p className="muted">Saving resets the cart, previews and group link.</p>
      <button className="primary">Save and reset cart</button><button type="button" onClick={()=>setEdit(null)}>Cancel</button></form>:
    <main className="layout">
      <section className="chat panel" id="chat">
        <div className="chatHead between">
          <div className="flex gap-3 items-center">
            <div className="avatar"><Mark/></div>
            <div><h2>Chat with Genie</h2><small><span className="cityLabel">{profile.city} · </span>{diets[profile.diet]} · ₹{profile.budget} limit
              {profile.allergens.length?" · Excludes "+profile.allergens.map(pretty).join(", "):""}</small></div>
          </div>
          <Help/>
          <a className="mobile" href="#cart" aria-label="View cart"><ShoppingBag/>{cart?.items.reduce((n,i)=>n+i.quantity,0)||0}</a>
        </div>
        <div className="timeline" role="log" aria-live="polite">
          {!messages.length&&<div className="welcome">
            <Mascot/>
            <h1>What’s on your <em>mind?</em></h1>
            <p>Tell me what you’re craving, or try one of these.</p>
            <div className="shortcuts">{shortcuts.map(([Icon,label,question])=>
              <button key={label} title={question} onClick={()=>send(question)} disabled={busy}><Icon/>{label}<ArrowUpRight/></button>)}</div>
          </div>}
          {messages.map(m=>m.role==="status"?<div key={m.key} className="status"><Bell/>{m.text}</div>:
            <div className={m.role} key={m.key}>
              {m.role==="bot"&&<div className="mini"><Mark/></div>}
              <div className="content">
                <div className="caption">{m.role==="bot"?"Genie":"You"} <time>{m.time}</time></div>
                <div className="bubble">
                  {m.tools?.length>0&&<details className="trace"><summary><Workflow/>{m.tools.length} tool {m.tools.length===1?"call":"calls"} {m.mode?"· "+m.mode:""}<ChevronDown/></summary>
                    {m.tools.map((x,i)=><small key={i}>{x.phase==="start"?<LoaderCircle className="spin"/>:x.ok?<Check/>:<CircleAlert/>}{pretty(x.name)} <span>{x.phase==="start"?"Running":pretty(x.code||"").toLowerCase()}</span></small>)}
                  </details>}
                  {m.text||<span className="working">Working…</span>}
                  {m.choices?.dishes.map(d=><div className="row option" key={d.id}>
                    <div><b><Diet type={d.veg_type}/>{d.name}</b><small>{d.restaurant_name} · {d.eta_minutes} min · {d.id}</small>
                    <small>{d.veg_type} · {d.allergens.map(pretty).join(", ")||"No listed allergens"}</small></div>
                    <button disabled={busy} onClick={()=>send("Add "+m.choices.quantity+" "+d.id,{limits:m.choices.limits})}>
                      Add ₹{d.price*m.choices.quantity}</button></div>)}
                </div>
              </div>
            </div>)}
          <div ref={end}/>
        </div>
        {approval&&!busy&&<div className="notice flex flex-wrap gap-2 items-center">
          <b>{approval.second?"Second approval":"Confirm order"} · ₹{cart?.total}</b>
          <button className="primary" onClick={()=>send("yes")}>{approval.second?"Yes, confirm again":"Yes, place order"}</button>
          <button onClick={()=>send("no")}>No</button>
        </div>}
        <form className="composer" onSubmit={e=>{e.preventDefault();send(question,{channel:dictated?"voice":"text"})}}>
          <div className="entryline">
            {recognition&&<button className={"icon talk"+(listen?" recording":"")} type="button" disabled={busy} title={listen?"Stop listening":"Voice input"} aria-label={listen?"Stop listening":"Voice input"} onClick={dictate}>{listen?<Square/>:<Mic/>}</button>}
            <input aria-label="Message Genie" placeholder={listen?"Listening…":"Type in English or Hinglish…"} maxLength={800} disabled={busy}
              value={question} onChange={e=>setQuestion(e.target.value)} required/>
            <button aria-label="Send" disabled={busy||!question.trim()} className="primary send">{busy?<LoaderCircle className="spin"/>:<ArrowUp/>}</button>
          </div>
          <div className="composerFoot">
            {"speechSynthesis" in window&&<label className="check"><Volume2/>Read aloud<input type="checkbox" checked={speak}
              onChange={e=>{setSpeak(e.target.checked);if(!e.target.checked)window.speechSynthesis.cancel()}}/></label>}
            <small>{dictated?"Review your transcript. Use the button to approve.":"You’ll review your cart before ordering."}</small>
          </div>
        </form>
      </section>
      <aside id="cart">
        <section className="panel box">
          <div className="between"><h2><ShoppingBag/>Your cart</h2><button className="icon" aria-label="Refresh" title="Refresh cart" disabled={busy} onClick={refresh}><RefreshCw/></button></div>
          {!cart?.items.length?<div className="empty">
            <svg width="122" height="106" viewBox="0 0 122 106" aria-hidden="true" stroke="#195340" strokeWidth="2.6" strokeLinejoin="round" strokeLinecap="round" fill="none">
              <ellipse fill="#f2e9d6" stroke="none" cx="60" cy="95" rx="48" ry="5"/>
              <path d="M39 42v-17a12 12 0 0 1 24 0v17"/>
              <path fill="#f5ab52" d="m27 32 57-6 14 52-57 7-15-6Z"/>
              <path fill="#ffda96" d="m40 40 50-7 10 54-60 8Z"/>
              <path fill="#fbb76a" d="m27 32 13 8v55L21 84Z"/>
              <path d="M22 84l10-7-1-32m1 32 8 16M52 46l-2-18a12 12 0 0 1 24-2l2 16M58 60v4m21-6v4m-15 7q6 7 12-1" strokeWidth="3"/>
              <path d="m98 12 1 11m8-6 6-5m-5 14 9 1M14 49l-6-5m6 13-8 2" stroke="#f56b27"/>
            </svg>
            <p>Your cart is empty.</p><small>Ask Genie for a suggestion.</small>
          </div>:<>
            <p className="store"><Store/>{cart.items[0].restaurant_name}</p>
            {cart.items.map(line=><div className="line" key={line.id}>
              <div className="between"><b><Diet type={line.veg_type}/>{line.quantity} × {line.name}</b><strong>₹{line.subtotal}</strong></div>
              <small>{line.id} · ₹{line.price} each · Spice {line.spice_level}/5</small>
              <small>{line.veg_type} · {line.allergens.map(pretty).join(", ")||"No listed allergens"}</small>
              <div className="lineActions">
                {cart.items.length===1&&<div className="stepper">
                  <button disabled={busy||line.quantity<=1} onClick={()=>send("Make it "+(line.quantity-1))} aria-label="Decrease quantity"><Minus/></button>
                  {line.quantity}
                  <button disabled={busy||line.quantity>=100} onClick={()=>send("Make it "+(line.quantity+1))} aria-label="Increase quantity"><Plus/></button>
                </div>}
                <button className="link" disabled={busy} onClick={()=>send("Remove "+line.id)}>Remove</button>
              </div>
            </div>)}
            <div className="between total"><b>Total</b><b>₹{cart.total}</b></div>
            <p className="eta"><Clock3/>{cart.eta_minutes} min <span>· {Math.max(...cart.items.map(x=>x.prep_minutes))} prep + {cart.items[0].travel_minutes} travel</span></p>
            <small className="destination">{profile.address} · {profile.city}{cart.approximate_location?" · approximate":""}</small>
            <div className="flex gap-2 mt-4"><button disabled={busy} className="primary grow" onClick={()=>send("Preview")}>Review order<ArrowRight/></button>
              <button disabled={busy} onClick={()=>send("Clear cart")}>Clear</button></div>
            <Share token={token} report={report}/>
          </>}
          <a className="mobile back" href="#chat"><ArrowUp/>Back to chat</a>
        </section>
        <section className="panel box orders"><h2><History/>Recent orders</h2>
          {!orders.length&&<p className="muted mt-3">No orders yet.</p>}
          {orders.map(o=><div className="receipt" key={o.order_id}>
            <div className="between"><b>₹{o.cart.total}</b><span className={"badge "+o.status}>{pretty(o.status).toLowerCase()}</span></div>
            <small>{o.cart.items[0].name} · {o.order_id.slice(0,8)}</small>
            {o.status!=="CANCELLED"&&<ol className="progress" aria-label="Order progress">{steps.map((s,i)=>
              <li key={s} className={i<=steps.indexOf(o.status)?"reached":""} title={pretty(s)} aria-current={s===o.status?"step":undefined}><span className="sr-only">{pretty(s)}</span></li>)}</ol>}
            <button disabled={busy} className="link" onClick={()=>send("Track order",{order_id:o.order_id})}>Track</button>
            {["PLACED","ACCEPTED"].includes(o.status)&&<button disabled={busy} className="link ml-4"
              onClick={()=>send("Cancel order",{order_id:o.order_id})}>Cancel order</button>}
          </div>)}
        </section>
        <small className="disclosure"><ShieldCheck/>Simulation only. Check ingredient labels. Chat may be processed by Groq.</small>
      </aside>
    </main>}
  </div>
}
function App(){
  const [token,setToken]=useState("")
  const [invite,setInvite]=useState(()=>new URLSearchParams(location.hash.slice(1)).get("join"))
  useEffect(()=>{if(invite)history.replaceState(null,"",location.pathname)},[])
  if(!token)return <Account onLogin={setToken} invite={invite}/>
  if(invite)return <Guest token={token} invite={invite} leave={()=>setInvite(null)}/>
  return <Workspace token={token} exit={()=>setToken("")}/>
}
createRoot(document.getElementById("root")).render(<App/>)
