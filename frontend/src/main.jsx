import React, {useEffect, useRef, useState} from "react"
import {createRoot} from "react-dom/client"
import {api,diets,pretty,stream} from "./api"
import {Account,ProfileFields} from "./Account"
import {Guest,Share} from "./Group"
import "./style.css"

const recognition = window.SpeechRecognition || window.webkitSpeechRecognition
const finished = o => ["DELIVERED","CANCELLED"].includes(o.status)
const sample = ["Spicy veg under ₹300, no peanuts, within 30 minutes","Show me lunch options","Veg khana ₹350 ke andar","My usual"]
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
  useEffect(()=>{end.current?.scrollIntoView({block:"nearest"})},[messages])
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
    setMessages(old=>[...old,{key:id(),role:"user",text},{key:reply,role:"bot",text:"",tools:[]}])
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
    <header className="flex items-center justify-between flex-wrap gap-3">
      <div className="brand">Twiggy <span>Genie</span></div>
      <div className="flex items-center gap-2 flex-wrap"><span className="muted">{profile.city}</span>
        <button disabled={busy} onClick={()=>{setError("");setEdit(edit?null:profile)}}>{edit?"Close":"Profile"}</button>
        <button disabled={busy} onClick={async()=>{try{await api("/api/auth/logout",token,null,"POST")}catch(e){report(e)}finally{exit()}}}>Sign out</button>
      </div>
    </header>
    {error&&<div role="alert" className="flex justify-between items-center gap-2">{error}<button onClick={()=>setError("")}>Dismiss</button></div>}
    {edit?<form className="form login" onSubmit={save}><h1>Profile</h1>
      <ProfileFields profile={edit} setProfile={setEdit}/>
      <p className="muted">Saving resets the cart, previews and group link.</p>
      <button className="primary">Save and reset cart</button><button type="button" onClick={()=>setEdit(null)}>Cancel</button></form>:
    <main className="layout">
      <section className="chat panel">
        <div className="flex items-center justify-between border-b border-stone-200 px-5 py-4 gap-3">
          <div><h2>Order with Genie</h2><small>{diets[profile.diet]} · ₹{profile.budget} limit
          {profile.allergens.length?" · Excludes "+profile.allergens.map(pretty).join(", "):""}</small></div>
          <a className="mobile" href="#cart">Cart ({cart?.items.length||0})</a>
        </div>
        <div className="timeline" role="log" aria-live="polite">
          {!messages.length&&<div className="welcome"><h1>What would you like?</h1>
            <p>Try a dish, budget or delivery time. You’ll review the cart before ordering.</p>
            <div className="flex flex-wrap gap-2 mt-4">{sample.map(x=><button key={x} onClick={()=>send(x)}>{x}</button>)}</div>
          </div>}
          {messages.map(m=><div className={m.role} key={m.key}>
            {m.tools?.length>0&&<details className="trace"><summary>{m.tools.length} tool calls {m.mode?"· "+m.mode:""}</summary>
              {m.tools.map((x,i)=><small key={i}>{pretty(x.name)} · {x.phase==="start"?"running":x.code}</small>)}
            </details>}
            {m.text||"Working…"}
            {m.choices?.dishes.map(d=><div className="row" key={d.id}>
              <div><b>{d.name}</b><small>{d.restaurant_name} · {d.eta_minutes} min · {d.id}</small>
              <small>{d.veg_type} · {d.allergens.join(", ")||"No listed allergens"}</small></div>
              <button disabled={busy} onClick={()=>send("Add "+m.choices.quantity+" "+d.id,{limits:m.choices.limits})}>
                Add ₹{d.price*m.choices.quantity}</button></div>)}
          </div>)}
          <div ref={end}/>
        </div>
        {approval&&!busy&&<div className="notice flex flex-wrap gap-2 items-center">
          <b>{approval.second?"Second approval":"Confirm order"} · ₹{cart?.total}</b>
          <button className="primary" onClick={()=>send("yes")}>{approval.second?"Yes, confirm again":"Yes, place order"}</button>
          <button onClick={()=>send("no")}>No</button>
        </div>}
        <form className="composer" onSubmit={e=>{e.preventDefault();send(question,{channel:dictated?"voice":"text"})}}>
          <div className="flex gap-2"><input aria-label="Message Genie" placeholder="Type in English or Hinglish" maxLength={800} disabled={busy}
            value={question} onChange={e=>setQuestion(e.target.value)} required/>
            <button disabled={busy||!question.trim()} className="primary">Send</button></div>
          <div className="flex items-center gap-3 flex-wrap mt-2">
            {recognition&&<button type="button" disabled={busy} onClick={dictate}>{listen?"Stop listening":"Voice input"}</button>}
            {"speechSynthesis" in window&&<label className="check"><input type="checkbox" checked={speak}
              onChange={e=>{setSpeak(e.target.checked);if(!e.target.checked)window.speechSynthesis.cancel()}}/>Read aloud</label>}
            {dictated&&<small>Review transcript. Use the button to approve.</small>}
          </div>
        </form>
      </section>
      <aside className="space-y-4" id="cart">
        <section className="panel box">
          <div className="flex items-center justify-between"><h2>Your cart</h2><button disabled={busy} onClick={refresh}>Refresh</button></div>
          {!cart?.items.length?<p className="muted my-4">Your cart is empty. Ask Genie for a suggestion.</p>:<>
            <p className="mt-3 font-semibold">{cart.items[0].restaurant_name}</p>
            {cart.items.map(line=><div className="row" key={line.id}>
              <div>{line.quantity} × {line.name}<small>{line.id} · ₹{line.price} each · Spice {line.spice_level}/5</small>
                <small>{line.veg_type} · {line.allergens.map(pretty).join(", ")||"No listed allergens"}</small>
                <button className="link" disabled={busy} onClick={()=>send("Remove "+line.id)}>Remove</button></div>
              <b>₹{line.subtotal}</b></div>)}
            <div className="row"><b>Total</b><b>₹{cart.total}</b></div>
            <p>{cart.eta_minutes} min · {Math.max(...cart.items.map(x=>x.prep_minutes))} prep + {cart.items[0].travel_minutes} travel</p>
            <small>{profile.address} · {profile.city}{cart.approximate_location?" · approximate":""}</small>
            <div className="flex gap-2 mt-4"><button disabled={busy} className="primary grow" onClick={()=>send("Preview")}>Review order</button>
              <button disabled={busy} onClick={()=>send("Clear cart")}>Clear</button></div>
            <Share token={token} report={report}/>
          </>}
        </section>
        <section className="panel box"><h2>Recent orders</h2>
          {!orders.length&&<p className="muted mt-2">No orders yet.</p>}
          {orders.map(o=><div className="row" key={o.order_id}>
            <div><b>₹{o.cart.total} · {pretty(o.status).toLowerCase()}</b>
              <small>{o.cart.items[0].name} · {o.order_id.slice(0,8)}</small>
              <button disabled={busy} className="link" onClick={()=>send("Track order",{order_id:o.order_id})}>Track</button>
              {["PLACED","ACCEPTED"].includes(o.status)&&<button disabled={busy} className="link ml-3"
                onClick={()=>send("Cancel order",{order_id:o.order_id})}>Cancel order</button>}</div>
          </div>)}
        </section>
        <small>Simulation only. Ingredient labels can be incomplete. Chat may be sent to Groq. Speech support depends on your browser.</small>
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
