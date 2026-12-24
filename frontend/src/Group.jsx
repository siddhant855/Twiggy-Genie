import React,{useEffect,useState} from "react"
import {api,pretty} from "./api"

export function Guest({invite,token,leave}) {
  const [menu,setMenu]=useState(null)
  const [busy,setBusy]=useState(false)
  const [message,setMessage]=useState("")
  const [error,setError]=useState("")
  async function load(){
    try {setMenu(await api("/api/group/menu",token,{invite}))}
    catch(e){setError(e.message)}
  }
  useEffect(()=>{load()},[invite])
  async function add(dish_id){
    setBusy(true);setError("");setMessage("")
    try {
      const result=await api("/api/group/add",token,{invite,dish_id})
      setMessage(result.message);await load()
    }catch(e){setError(e.message)}finally{setBusy(false)}
  }
  return <section className="login">
    <div className="brand">Twiggy <span>Genie</span></div>
    <h1>Group order</h1>
    <p className="muted">Each tap adds one portion. The host reviews and places the order.</p>
    {error&&<p role="alert">{error}</p>}
    {message&&<p role="status" className="notice">{message}</p>}
    {menu&&<><h2>{menu.restaurant}</h2>
      {!menu.items.length&&<p>No eligible items within the remaining budget.</p>}
      {menu.items.map(x=><div className="row" key={x.id}>
        <div><b>{x.name}</b> · ₹{x.price}<small>{x.id} · {x.veg_type} · {x.allergens.map(pretty).join(", ")||"No listed allergens"}</small></div>
        <button disabled={busy} onClick={()=>add(x.id)}>Add</button>
      </div>)}</>}
    <button className="w-full mt-4" onClick={leave}>Back to my own cart</button>
  </section>
}

export function Share({token,report}) {
  const [url,setUrl]=useState("")
  const [copied,setCopied]=useState(false)
  async function change(start){
    try{
      const result=await api("/api/group/invite",token,null,start?"POST":"DELETE")
      setUrl(start?location.origin+"/#join="+result.invite:"");setCopied(false)
    }catch(e){report(e)}
  }
  return <details className="mt-4"><summary>Group order</summary>
    <p className="muted">Anyone with a valid link and an account in this city can add items for 30 minutes. Only you can check out. The cart must meet everyone’s restrictions.</p>
    {url&&<><input readOnly aria-label="Group link" value={url} onFocus={e=>e.target.select()}/>
      <button onClick={async()=>{try{await navigator.clipboard.writeText(url);setCopied(true)}catch{report(new Error("Select and copy the link manually."))}}}>{copied?"Copied":"Copy link"}</button></>}
    <div className="flex gap-2 mt-2"><button onClick={()=>change(true)}>{url?"Replace link":"Create link"}</button>
      <button onClick={()=>change(false)}>Revoke</button></div>
  </details>
}
