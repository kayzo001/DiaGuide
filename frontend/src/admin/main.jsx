import React, { useState, useEffect, useCallback, useRef } from "react"
import { createRoot } from "react-dom/client"
import {
  ShieldCheck,
  LogOut,
  FolderHeart,
  GitCompare,
  Files,
  Server,
  Settings2,
  RefreshCw,
  LockKeyhole,
  ArrowRight,
  Menu,
  X,
} from "lucide-react"
import "@fontsource-variable/manrope"
import { Session } from "./common"
import { request } from "./review"
import { Review } from "./Review.jsx"
import { Services, Documents } from "./Operations"
import "./admin.css"

const sections = [
  ["medical", "Validation médicale", FolderHeart],
  ["conflicts", "Conflits de recommandations", GitCompare],
  ["documents", "Documents", Files],
  ["status", "État des services", Server],
  ["models", "Modèles", Settings2],
]
const logo = (
  <div className="brand">
    <img src="/mark.svg" alt="" />
    DiaGuide
  </div>
)
function App() {
  const [session, setSession] = useState(null),
    [error, alert] = useState(""),
    [busy, setBusy] = useState(false)
  useEffect(() => {
    if (!session) return
    const end = setTimeout(() => {
      setSession(null)
      alert("Session expirée. Reconnectez-vous.")
    }, 3600000)
    return () => clearTimeout(end)
  }, [session])
  async function login(e) {
    e.preventDefault()
    const form = e.currentTarget,
      password = form.elements.password.value
    form.reset()
    setBusy(true)
    alert("")
    try {
      const { token } = await request("login", null, "POST", { password })
      const { review_only } = await request("session", token)
      if (typeof review_only !== "boolean") throw Error("Mode de connexion indisponible.")
      setSession({ token, reviewOnly: review_only })
    } catch (e) {
      alert(e.message)
    } finally {
      setBusy(false)
    }
  }
  const leave = useCallback((reason) => {
    setSession(null)
    alert(reason)
  }, [])
  return session ? (
    <Workspace {...session} leave={leave} />
  ) : (
    <main className="login">
      <section>
        {logo}
        <div className="seal">
          <ShieldCheck />
        </div>
        <h1>Espace médical</h1>
        <p>Connectez-vous pour examiner les dossiers et comparer les recommandations.</p>
        <form onSubmit={login}>
          <label>
            Mot de passe
            <input
              type="password"
              name="password"
              autoComplete="current-password"
              required
              maxLength={72}
            />
          </label>
          {error && <p role="alert">{error}</p>}
          <button className="primary" disabled={busy}>
            {busy ? "Connexion…" : "Se connecter"}
            <ArrowRight />
          </button>
        </form>
        <small>
          <LockKeyhole /> Accès réservé aux personnes autorisées
        </small>
      </section>
    </main>
  )
}
function Workspace({ token, reviewOnly, leave }) {
  const [page, change] = useState("medical"),
    [epoch, refresh] = useState(0),
    [message, tell] = useState("")
  const [busy, setBusy] = useState(false),
    [open, toggle] = useState(false)
  const sending = useRef(false)
  const api = useCallback(
    async (...args) => {
      const [path, method, body] = args
      try {
        return await request(path, token, method, body)
      } catch (e) {
        if (e.status === 401) leave(e.message)
        throw e
      }
    },
    [token, leave],
  )
  const run = async (action) => {
    if (sending.current) return
    sending.current = true
    setBusy(true)
    tell("")
    try {
      const note = await action()
      tell(note)
      refresh((n) => n + 1)
    } finally {
      sending.current = false
      setBusy(false)
    }
  }
  const logout = () => {
    request("logout", token, "POST").catch(() => {})
    leave("")
  }
  const links = sections.slice(0, reviewOnly ? 2 : 5)
  const title = links.find(([id]) => id === page)[1]
  return (
    <Session.Provider value={{ api, reviewOnly, epoch, run, busy }}>
      <div className="layout">
        <aside className={open ? "opened" : ""}>
          {logo}
          <p>Espace médical</p>
          <button
            className="toggle"
            aria-label="Navigation"
            aria-expanded={open}
            onClick={() => toggle(!open)}
          >
            {open ? <X /> : <Menu />}
          </button>
          <nav>
            {links.map(([id, label, Icon]) => (
              <button
                key={id}
                aria-current={id === page ? "page" : undefined}
                disabled={busy}
                onClick={() => {
                  tell("")
                  change(id)
                  toggle(false)
                }}
              >
                <Icon />
                {label}
              </button>
            ))}
          </nav>
          <div className="account">
            <small>
              <ShieldCheck />
              {reviewOnly ? "Revue locale isolée" : "Administration locale"}
            </small>
            <button disabled={busy} onClick={logout}>
              <LogOut />
              Se déconnecter
            </button>
          </div>
        </aside>
        <main className="workspace">
          <header>
            <div>
              <small>DIAGUIDE &nbsp; / &nbsp; {reviewOnly ? "REVUE" : "ADMINISTRATION"}</small>
              <h1>{title}</h1>
            </div>
            <button
              disabled={busy}
              onClick={() => {
                refresh((n) => n + 1)
                tell("")
              }}
            >
              <RefreshCw />
              Actualiser
            </button>
          </header>
          {reviewOnly && (
            <p className="notice">
              <LockKeyhole />
              Registre local isolé · Publication désactivée
            </p>
          )}
          {message && (
            <div role="status" className="success">
              {message}
              <button onClick={() => tell("")} aria-label="Fermer">
                <X />
              </button>
            </div>
          )}
          <fieldset className="content" disabled={busy}>
            {page === "medical" || page === "conflicts" ? (
              <Review key={page} conflict={page === "conflicts"} />
            ) : page === "documents" ? (
              <Documents />
            ) : (
              <Services key={page} models={page === "models"} />
            )}
          </fieldset>
        </main>
      </div>
    </Session.Provider>
  )
}
createRoot(document.getElementById("root")).render(<App />)
