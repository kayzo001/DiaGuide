import test from "node:test"
import assert from "node:assert/strict"
import {
  fresh,
  readChats,
  prefix,
  append,
  matches,
  requestFor,
  responseStyle,
  plain,
  url,
  suggest,
} from "../src/chat.js"

test("chat levels stay independent and unknown preferences fall back safely", () => {
  const first = { ...fresh(), style: "simple" }
  const revised = append(first, "Question", { answer: "Answer", status: "answered", style: "detailed" })
  assert.equal(responseStyle(revised, "standard"), "simple")
  assert.equal(responseStyle(fresh(), "detailed"), "detailed")
  assert.equal(responseStyle({ style: "invalid" }, "invalid"), "standard")
  assert.equal(revised.messages[1].style, "detailed")
  assert.deepEqual(Object.keys(requestFor(revised, "Next", 4, false, false).history[1]), [
    "role",
    "content",
  ])
})
test("clarification actions never accompany safety alerts", () => {
  const data = {
    answer: "Choose",
    status: "idk",
    categorie: "clarify",
    choices: ["First question", "Second question"],
  }
  assert.deepEqual(append(fresh(), "Q", data).messages[1].choices, data.choices)
  assert.equal(append(fresh(), "Q", data, false, "Warning").messages[1].choices, undefined)
})

test("verified answer suggestions skip previously asked questions", () => {
  const prior = "Comment le diabète affecte les reins ?"
  assert.equal(suggest("Pourquoi ?", true, "Les reins [1].")[0], prior)
  assert.ok(
    !suggest("Pourquoi ?", true, "Les reins [1].", [{ role: "user", content: prior }]).includes(prior),
  )
})

const data = {
  answer: "Réponse [1].",
  status: "answered",
  lang: "fr",
  sources: [
    {
      n: 1,
      organisme: "OMS",
      annee: 2026,
      titre: "Diabète",
      locator: "page 8",
      pages: [8],
      link: "https://example.org/file.pdf#page=8",
    },
  ],
}
test("saved history can contain page locators, malformed records are ignored", () => {
  const chat = { ...append(fresh(), "Question", data), saved: true }
  const store = {
    [prefix + chat.id]: JSON.stringify(chat),
    [prefix + "invalid"]: "broken",
    getItem(k) {
      return this[k]
    },
  }
  assert.deepEqual(readChats(store), [JSON.parse(JSON.stringify(chat))])
  assert.ok(matches(chat, "reponse"))
  assert.ok(!matches(chat, "abc"))
  delete store[prefix + chat.id]
  assert.equal(readChats(store).length, 0)
})
test("regeneration replaces exactly one exchange, with bounded prior context", () => {
  let c = fresh()
  for (let i = 0; i < 4; i++) c = append(c, "Q" + i, data)
  const request = requestFor(c, "Q3", 1, true, false)
  assert.equal(request.history.length, 2)
  assert.equal(request.history[0].content, "Q2")
  assert.deepEqual(Object.keys(request.history[1]), ["role", "content"])
  const regenerated = append(c, "Q3", { ...data, answer: "New" }, true)
  assert.equal(regenerated.messages.length, 8)
  assert.equal(regenerated.messages.at(-1).content, "New")
})
test("voice alert survives editing, warnings precede copied text", () => {
  const req = requestFor(fresh(), "edited", 24, false, "Alert")
  assert.equal(req.voice_warning, true)
  const c = append(fresh(), "edited", { ...data, comparison: "possible_conflict" }, false, "Alert")
  const copy = plain(c.messages[1], true)
  assert.ok(copy.startsWith("Alert"))
  assert.match(copy, /Divergence possible/)
  assert.match(copy, /page=8/)
  assert.match(copy, /141/)
  assert.equal(url({ url: "javascript:void(0)" }), "")
})
test("topic-sensitive suggestions in both languages", () => {
  assert.match(suggest("dt2", true)[0], /symptômes/)
  assert.match(suggest("A1C", false)[0], /A1C/)
  assert.ok(suggest("insuline", true).some((q) => q.includes("effets secondaires")))
})
