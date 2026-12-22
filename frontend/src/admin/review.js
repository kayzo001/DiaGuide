import { fold } from "../chat.js"
export const states = ["En attente", "À préciser", "Approuvé", "Rejeté"]
export const conclusions = [
  "À préciser",
  "Conflit confirmé",
  "Contextes distincts",
  "Compatibles",
  "Faux positif",
]
export const fields = (rows, k) => [...new Set(rows.map((r) => r[k]).filter(Boolean))].sort()
export const latest = (d) => d.history.find((a) => a.version === d.hash && a.numero === d.seq)
export const textFor = (d) => {
  const current = latest(d)
  return current && current.decision !== "Rejeté" ? current.formulation : d.statement
}
export function available(d) {
  const ids = new Set(d.passages.map((p) => p.id))
  return ids.size > 0 && ids.size === d.sources.length && d.sources.every((s) => ids.has(s))
}
export function reviewed(d, body, conflict = false) {
  if (
    !body.confirmed ||
    [body.name, body.qualification, body.reference].some((x) => x.trim().length < 3) ||
    body.reason.trim().length < 8
  )
    throw Error("Complétez tous les champs et confirmez la vérification médicale.")
  if (conflict) {
    if (d.sources.length !== 2 || !conclusions.includes(body.state))
      throw Error("Comparaison incomplète.")
  } else {
    if (!available(d) || !d.sources.includes(body.source))
      throw Error("Source absente ou retirée. Avis bloqué.")
    if (body.statement.trim().length < 5) throw Error("Formulation incomplète.")
    const prev = latest(d)
    if (
      body.state === "Approuvé" &&
      body.statement.trim() !== d.statement.trim() &&
      !(prev?.decision === "À préciser" && prev.formulation === body.statement.trim())
    )
      throw Error("Enregistrez d’abord la reformulation avec « À préciser », puis relisez-la.")
  }
  return { ...body, seq: d.seq, version: conflict ? d.version : d.hash }
}
export function selectRows(rows, f) {
  const q = fold(f.q || "")
  return rows.filter(
    (r) =>
      (!f.published || r.published) &&
      ["state", "category", "priority", "predicate", "flag"].every(
        (k) =>
          !f[k] ||
          r[k] === f[k] ||
          (k === "state" && f[k] === "À traiter" && states.slice(0, 2).includes(r.state)),
      ) &&
      fold(
        [r.id, r.statement, r.search, r.predicate, r.context_id, r.title, r.publishers].join(" "),
      ).includes(q),
  )
}
export function csv(rows) {
  const keys = [...new Set(rows.flatMap(Object.keys))]
  function cell(v) {
    let text = typeof v === "object" && v !== null ? JSON.stringify(v) : String(v ?? "")
    if (typeof v === "string" && /^[=+@-]/.test(text.trimStart())) text = "'" + text
    return '"' + text.replaceAll('"', '""') + '"'
  }
  return (
    "\uFEFF" +
    [keys, ...rows.map((row) => keys.map((k) => row[k]))].map((r) => r.map(cell).join(";")).join("\r\n")
  )
}
export async function request(path, token, method = "GET", body) {
  const headers = token ? { Authorization: "Bearer " + token } : {}
  if (body && !(body instanceof FormData)) {
    headers["Content-Type"] = "application/json"
    body = JSON.stringify(body)
  }
  const r = await fetch("/api/admin/" + path, {
    method,
    headers,
    body,
    cache: "no-store",
    redirect: "error",
    signal: AbortSignal.timeout(610000),
  })
  const result = await r.json().catch(() => null)
  if (!r.ok || result === null) {
    const detail = typeof result?.detail === "string" ? result.detail : ""
    const messages = {
      401: token ? "Session expirée. Reconnectez-vous." : "Mot de passe incorrect.",
      403: detail || "Opération non autorisée.",
      409: (detail || "Dossier modifié.") + " Actualisez les données avant de poursuivre.",
      422: "Vérifiez les champs et le format des données.",
      413: "Fichier trop volumineux.",
    }
    throw Object.assign(
      Error(messages[r.status] || "Service indisponible. Vérifiez les données avant de réessayer."),
      { status: r.status },
    )
  }
  return result
}
