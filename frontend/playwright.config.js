import {defineConfig} from "@playwright/test"

export default defineConfig({
  testDir: "./e2e",
  timeout: 120000,
  expect: {timeout: 45000},
  workers: 1,
  use: {launchOptions: process.env.CHROMIUM_BIN ? {executablePath:process.env.CHROMIUM_BIN} : {}, baseURL: process.env.TEST_WEB_URL || "http://localhost:5173"},
  projects: [
    {name:"desktop",use:{viewport:{width:1366,height:860}}},
    {name:"mobile",use:{viewport:{width:390,height:844},isMobile:true}}
  ]
})
