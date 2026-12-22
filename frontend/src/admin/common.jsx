import React, { useContext, useEffect, useState, createContext } from "react"
import { ArrowUpRight, Download, LoaderCircle } from "lucide-react"
import { csv } from "./review"
import { url } from "../chat"
export const Session = createContext(null)
export const useSession = () => useContext(Session)

export function Data({ path, children }) {
  const { api, epoch } = useSession()
  const [value, set] = useState(null)
  const key = path + "|" + epoch
  useEffect(() => {
    let current = true
    api(path)
      .then((data) => {
        if (current) set({ key, data })
      })
      .catch((e) => {
        if (current) set({ key, error: e.message })
      })
    return () => {
      current = false
    }
  }, [key, api])
  if (value?.key !== key)
    return (
      <p className="loading" role="status">
        <LoaderCircle />
        Chargement…
      </p>
    )
  if (value.error) return <p role="alert">{value.error}</p>
  return children(value.data)
}

export function Table({ rows }) {
  if (!rows?.length) return <p className="muted">Aucune donnée disponible.</p>
  const columns = [...new Set(rows.flatMap(Object.keys))]
  return (
    <div className="sheet" tabIndex={0}>
      <table>
        <thead>
          <tr>
            {columns.map((k) => (
              <th key={k}>{k}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {columns.map((k) => (
                <td key={k}>{typeof r[k] === "object" ? JSON.stringify(r[k]) : String(r[k] ?? "")}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
export function Export({ rows, file, children }) {
  return (
    <button
      disabled={!rows.length}
      onClick={() => {
        const a = document.createElement("a")
        a.href = URL.createObjectURL(new Blob([csv(rows)], { type: "text/csv;charset=utf-8" }))
        a.download = file + ".csv"
        a.click()
        setTimeout(() => URL.revokeObjectURL(a.href), 30000)
      }}
    >
      <Download />
      {children}
    </button>
  )
}
export function Link({ href, children }) {
  const link = url({ url: href })
  return link ? (
    <a target="_blank" rel="noreferrer" href={link}>
      {children}
      <ArrowUpRight />
    </a>
  ) : null
}
export function Metrics({ entries }) {
  return (
    <div className="metrics">
      {entries.map(([label, n]) => (
        <div key={label}>
          <span>{label}</span>
          <strong>{n}</strong>
        </div>
      ))}
    </div>
  )
}
export function Select({ label, options, empty, ...props }) {
  return (
    <label>
      {label}
      <select {...props}>
        {empty && <option value="">{empty}</option>}
        {options.map((o) => (
          <option key={o} value={o}>
            {o}
          </option>
        ))}
      </select>
    </label>
  )
}
export function Submit({ children, action, label, disabled = false, danger = false }) {
  const { run, busy } = useSession(),
    [error, set] = useState("")
  return (
    <form
      onSubmit={async (e) => {
        e.preventDefault()
        const form = e.currentTarget
        const values = Object.fromEntries(new FormData(form))
        if (form.elements.namedItem("confirmed")) values.confirmed = values.confirmed === "on"
        if (form.elements.namedItem("password")) form.elements.namedItem("password").value = ""
        set("")
        try {
          await run(() => action(values))
        } catch (err) {
          set(err.message)
        }
      }}
    >
      {children}
      {error && <p role="alert">{error}</p>}
      <button type="submit" className={danger ? "danger" : "primary"} disabled={busy || disabled}>
        {label}
      </button>
    </form>
  )
}
export function Confirm({ children }) {
  return (
    <label className="check">
      <input name="confirmed" type="checkbox" required />
      {children}
    </label>
  )
}
