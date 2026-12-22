import test from "node:test"
import assert from "node:assert/strict"
import { selectRows, csv, available, reviewed } from "../src/admin/review.js"

const d = {
  id: "DG-0016",
  search: "DG-0050",
  context_id: "CTX-173",
  statement: "Proposition originale",
  hash: "a".repeat(64),
  seq: 2,
  state: "En attente",
  passages: [{ id: "abc" }],
  sources: ["abc"],
  history: [],
}
const vote = {
  name: "Test",
  qualification: "Test",
  reference: "Page 3",
  reason: "Test technique",
  state: "Approuvé",
  source: "abc",
  statement: d.statement,
  confirmed: true,
}
test("alias, context, state and accent-insensitive searches", () => {
  for (const q of ["dg-0050", "ctx-173", "ORIGINALE"])
    assert.equal(selectRows([d], { q, state: "À traiter" }).length, 1)
  assert.equal(selectRows([d], { published: true }).length, 0)
  assert.equal(selectRows([{ statement: "évaluation" }], { q: "evaluation" }).length, 1)
})
test("only reviewed wording and exact source identifiers can be submitted", () => {
  assert.equal(available({ ...d, passages: [{ id: "other" }] }), false)
  for (const change of [
    { source: "other" },
    { confirmed: false },
    { statement: "Nouveau texte" },
    { name: "  " },
  ])
    assert.throws(() => reviewed(d, { ...vote, ...change }))
  const history = [{ decision: "À préciser", version: d.hash, numero: 2, formulation: "Nouveau texte" }]
  const checked = reviewed({ ...d, history }, { ...vote, statement: "Nouveau texte" })
  assert.equal(checked.version, d.hash)
  assert.equal(checked.seq, 2)
  assert.throws(() => reviewed({ ...d, history, seq: 3 }, { ...vote, statement: "Nouveau texte" }))
})
test("conflict review needs both sources and explicit confirmation", () => {
  const pair = { version: "v", seq: 3, sources: [{}, {}] }
  const input = { ...vote, state: "Compatibles" }
  assert.throws(() => reviewed(pair, { ...input, confirmed: false }, true))
  assert.throws(() => reviewed({ ...pair, sources: [{}] }, input, true))
  assert.equal(reviewed(pair, input, true).version, "v")
})
test("CSV exports preserve multiline text and escape spreadsheet formulas", () => {
  const text = csv([{ review: 'a;"b"\nline', risk: "  =1+1" }])
  assert.ok(text.startsWith("\uFEFF"))
  assert.ok(text.includes('""b""'))
  assert.ok(text.includes("'  =1+1"))
})
