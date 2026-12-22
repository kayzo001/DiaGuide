// No live API or real credentials. All browser requests to the API are intercepted.
import assert from "node:assert/strict"
import { createServer } from "vite"
import { chromium } from "playwright-core"
const server = await createServer({
  configFile: false,
  optimizeDeps: { entries: ["index.html", "admin.html"] },
  server: { host: "127.0.0.1" },
})
await server.listen()
let browser
try {
  browser = await chromium.launch({
    channel: process.env.CHROME_CHANNEL || "chrome",
    args: ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"],
  })
  const page = await browser.newPage()
  page.setDefaultTimeout(10000)
  page.setDefaultNavigationTimeout(90000)
  const home = server.resolvedUrls.local[0]
  const errors = [],
    writes = []
  page.on("pageerror", (e) => {
    console.error(e.message)
    errors.push(e.message)
  })
  page.on("response", (r) => {
    if (r.status() >= 400) console.error(r.url(), r.status())
  })
  const dossier = {
    id: "DG-0016",
    priority: "P1",
    state: "Approuvé",
    category: "Relation",
    statement: "Texte de test",
    predicate: "TEST",
    search: "DG-0050",
    available: true,
    context_id: "CTX-173",
    context_priority: "P2",
  }
  const item = {
    ...dossier,
    hash: "a".repeat(64),
    seq: 1,
    rev: 2,
    originals: [],
    passages: [{ id: "src", text: "Justificatif", section: "p. 1" }],
    sources: ["src"],
    history: [
      { version: "a".repeat(64), numero: 1, decision: "Approuvé", formulation: dossier.statement },
    ],
  }
  const pair = {
    id: "CF-123",
    title: "Deux guides",
    publishers: "A et B",
    flag: "Signal",
    question: "Question fixture",
    version: "b".repeat(64),
    state: "En attente",
    history: [],
    seq: 0,
    sources: ["a", "b"].map((id) => ({ id, quote: "Test", org: id })),
  }
  let restricted = false,
    spoken = ""
  await page.route("**/api/**", async (route) => {
    const req = route.request(),
      path = new URL(req.url()).pathname.split("/api/")[1]
    const json = (value, status = 200) => route.fulfill({ json: value, status })
    if (path === "chat-config") return json({ turns: 24 })
    if (path === "stt")
      return json({
        text: "35 mg/dL",
        alternate: "35 mg par décilitre",
        lang: "fr",
        alert: "Voice warning",
        uncertain_reading: true,
        needs_review: true,
      })
    if (path === "chat" && req.postDataJSON().question === "En clair")
      return json({
        answer: "Quelle question souhaitez-vous reprendre ?",
        status: "idk",
        categorie: "clarify",
        choices: ["Première question", "Deuxième question"],
        lang: "fr",
        sources: [],
      })
    if (path === "chat")
      return json({ answer: "Body", alert: "Warning", sources: [], status: "emergency", lang: "en" })
    if (path === "tts") {
      spoken = req.postDataJSON().text
      return route.fulfill({ contentType: "audio/wav", body: "RIFF" })
    }
    if (path === "admin/login") return json({ token: "test" })
    if (req.headers().authorization !== "Bearer test") return json({}, 401)
    if (req.method() === "POST") {
      if (path !== "admin/logout") writes.push([path, req.postDataJSON()])
      return json({ ok: true })
    }
    const data = {
      session: { review_only: restricted },
      medical: [dossier],
      "medical/DG-0016": item,
      "medical-history": [],
      "graph-stats": { review: [], relations: {} },
      "releases/DG-0016": [],
      conflicts: [pair],
      "conflicts/CF-123": pair,
    }
    const result = data[path.slice(6)]
    return json(result ?? {}, result ? 200 : 404)
  })
  const click = (name) => page.getByRole("button", { name, exact: true }).click()
  await page.goto(home)
  const level = page.getByLabel("Niveau pour cette discussion")
  await level.selectOption("simple")
  const firstRequest = page.waitForRequest((r) => r.url().endsWith("/api/chat"))
  await page.getByRole("textbox", { name: "Votre question" }).fill("Question")
  await click("Envoyer")
  assert.equal((await firstRequest).postDataJSON().style, "simple")
  await page.locator(".answer").waitFor()
  assert.equal(await page.locator(".answer .alert").innerText(), "Warning")
  assert.equal(await page.locator('[aria-label="Régénérer"]').count(), 0)
  const audio = page.waitForResponse((r) => r.url().endsWith("/api/tts"))
  await click("Écouter")
  await audio
  assert.equal(spoken, "Warning Body")
  await page.setViewportSize({ width: 375, height: 780 })
  await click("Question vocale (60 s max)")
  await page.locator(".mic-meter").waitFor()
  await page.waitForTimeout(500)
  await click("Arrêter")
  await page.locator(".review").waitFor()
  const sendVoice = page.getByRole("button", { name: "Envoyer", exact: true })
  const checked = page.locator(".review input")
  assert.equal(await sendVoice.isDisabled(), true)
  assert.equal(await page.locator(".review .alert").innerText(), "Voice warning")
  await page.locator(".review summary").click()
  await click("Utiliser cette version")
  await checked.check()
  await page.locator(".composer textarea").fill("Lecture corrigée")
  assert.equal(await checked.isChecked(), false)
  assert.equal(await sendVoice.isDisabled(), true)
  await checked.check()
  const guarded = page.waitForRequest((r) => r.url().endsWith("/api/chat"))
  await click("Envoyer")
  assert.equal((await guarded).postDataJSON().voice_warning, true)
  await page.locator('[aria-label="Ajouter aux favoris"]').last().click()
  assert.equal(
    await page.evaluate(() =>
      Object.keys(localStorage).some((k) => k.startsWith("diaguide.react.chat.")),
    ),
    false,
  )
  await click("Gérer la discussion")
  await page.getByLabel("Dossier", { exact: true }).fill("Suivi")
  await click("Sauvegarder dans ce navigateur")
  await page.reload()
  await click("Favoris")
  await page.locator(".folders").selectOption("Suivi")
  await page.locator(".entry button").first().click()
  await page.locator(".turn:focus").waitFor()
  assert.equal(await level.inputValue(), "simple")
  assert.match(await page.locator(".turn:focus").innerText(), /Warning/)
  await click("Réglages")
  await page.getByLabel("Réduire les animations").check()
  await page.keyboard.press("Escape")
  await page.locator(".app.still").waitFor()
  await click("Nouveau")
  assert.equal(await level.inputValue(), "")
  await page.locator(".composer textarea").fill("En clair")
  await click("Envoyer")
  const choice = page.waitForRequest((r) => r.url().endsWith("/api/chat"))
  await click("Deuxième question")
  assert.equal((await choice).postDataJSON().question, "Deuxième question")
  await page.locator(".turn .alert").last().waitFor()
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 375)
  await page.setViewportSize({ width: 1280, height: 800 })
  async function login() {
    await page.goto(home + "admin.html")
    if (!(await page.locator("#root").count())) throw Error(await page.locator("body").innerText())
    await page.locator("input[type=password]").fill("test")
    await click("Se connecter")
    await page.locator(".detail h2").waitFor()
  }
  await login()
  await page.getByRole("searchbox").first().fill("DG-0050")
  assert.match(await page.locator(".detail h2").innerText(), /DG-0016/)
  await click("Publier")
  assert.equal(writes.length, 0)
  const release = page.locator("form").filter({ hasText: "Publier" })
  for (const key of ["operator", "reference", "password"])
    await release.locator("[name=" + key + "]").fill("Test fixture")
  await release.getByRole("checkbox").check()
  await click("Publier")
  await page.locator(".success").waitFor()
  assert.equal(writes[0][1].rev, 2)
  assert.equal(writes[0][1].action, "Publier")
  await click("Conflits de recommandations")
  await click("Consigner la décision")
  assert.equal(writes.length, 1)
  for (const key of ["name", "qualification", "reference", "reason"])
    await page.locator("form [name=" + key + "]").fill("Test fixture")
  await page.locator("form [name=confirmed]").check()
  await click("Consigner la décision")
  await page.locator(".success").waitFor()
  assert.equal(writes[1][1].version, pair.version)
  await click("Se déconnecter")
  await page.locator(".login").waitFor()
  restricted = true
  await login()
  assert.equal(await page.locator("nav button").count(), 2)
  assert.equal(await page.getByText("Publier", { exact: true }).count(), 0)
  await page.setViewportSize({ width: 375, height: 810 })
  await page.waitForTimeout(200)
  assert.equal(await page.evaluate(() => document.body.scrollWidth), 375)
  assert.deepEqual(errors, [])
  console.log(
    "Chat warnings, playback, login, review search, release controls, conflict decisions, logout, restricted mode and mobile layout passed.",
  )
} finally {
  await browser?.close()
  await server.close()
}
