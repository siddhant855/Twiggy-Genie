import {test,expect} from "@playwright/test"

test("isolated demo cart, quantity and explicit consent",async ({page})=>{
  await page.goto("/")
  await page.getByLabel("Budget per cart").fill("1000")
  await page.getByRole("button",{name:"Start demo"}).click()
  const input=page.getByLabel("Message Genie")
  const send=async text=>{
    await input.fill(text)
    await page.getByRole("button",{name:"Send",exact:true}).click()
    await expect(input).toBeEnabled()
  }
  await send("Add D0001")
  await expect(page.getByText("Confirm order · ₹343")).toBeVisible()
  await send("Make it two")
  await expect(page.getByText("Confirm order · ₹686")).toBeVisible()
  await expect(page.getByText("No orders yet.")).toBeVisible()
  await page.getByRole("button",{name:"Yes, place order"}).click()
  await expect(page.getByText(/placed\. Follow its progress/)).toBeVisible()
  await expect(page.getByText("Your cart is empty.",{exact:false})).toBeVisible()
  await expect(page.getByRole("button",{name:"Track",exact:true})).toBeVisible()
  expect(await page.evaluate(()=>document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy()
})

test("chat-only exclusions and a declined preview leave the cart safe",async ({page})=>{
  await page.goto("/")
  await page.getByRole("button",{name:"Start demo"}).click()
  const input=page.getByLabel("Message Genie")
  async function ask(text){
    await input.fill(text)
    await page.getByRole("button",{name:"Send",exact:true}).click()
    await expect(input).toBeEnabled()
  }
  await ask("Add D0010 no peanuts,soy")
  await expect(page.getByText("No open local match",{exact:false})).toBeVisible()
  await expect(page.getByText("Your cart is empty.",{exact:false})).toBeVisible()
  await ask("Add D0001 no peanuts,soy")
  await expect(page.getByText("Confirm order · ₹343")).toBeVisible()
  await page.getByRole("button",{name:"No",exact:true}).click()
  await expect(page.getByText("No order placed.",{exact:false})).toBeVisible()
  await ask("yes")
  await expect(page.getByText("Please review your cart first.",{exact:false})).toBeVisible()
  await expect(page.getByText("No orders yet.")).toBeVisible()
  await expect(page.getByText("D0001 · ₹343 each",{exact:false})).toBeVisible()
})
