import React, { useState, useEffect, useRef } from "react"
import { createRoot } from "react-dom/client"
import {
  PanelLeft,
  Sun,
  Moon,
  Plus,
  Search,
  MessageSquare,
  Ellipsis,
  FileDown,
  Settings2,
  ArrowUp,
  ArrowUpRight,
  ShieldCheck,
  Bookmark,
  Trash2,
  Pencil,
  X,
  BookOpen,
  Activity,
  Eye,
  FlaskConical,
  LockKeyhole,
  ArrowRight,
  Languages,
} from "lucide-react"
import "@fontsource-variable/manrope"
import {
  fresh,
  readChats,
  prefix,
  matches,
  safety,
  post,
  requestFor,
  responseStyle,
  append,
  suggest,
  streamChat,
} from "./chat"
import { Answer, Action, stopSpeech } from "./Answer"
import Voice from "./Voice"
import "./style.css"
import { Star, History, Settings } from "lucide-react"
import "./layout.css"
import { useConnection, Install } from "./Offline"

function Dialog({ title, close, children, full }) {
  const ref = useRef()
  useEffect(() => {
    ref.current.showModal()
  }, [])
  return (
    <dialog
      className={full ? "settingsPage" : ""}
      ref={ref}
      aria-labelledby="dialog-title"
      onCancel={close}
      onClick={(e) => {
        if (e.target === ref.current) close()
      }}
    >
      <section>
        <div className="row">
          <h2 id="dialog-title">{title}</h2>
          <Action label="Fermer / Close" onClick={close}>
            <X />
          </Action>
        </div>
        {children}
      </section>
    </dialog>
  )
}

function Progress({ fr, stage, stop }) {
  const labels = {
    emergency: ["Contrôle de sécurité", "Safety check"],
    classify: ["Analyse de la question", "Understanding the question"],
    multiple: ["Analyse des sous-questions", "Checking each question"],
    retrieve: ["Recherche des sources", "Searching sources"],
    generate: ["Préparation de la réponse", "Preparing answer"],
    verify: ["Vérification des citations", "Checking citations"],
  }
  const [elapsed, tick] = useState(0)
  useEffect(() => {
    const id = setInterval(() => tick((n) => n + 1), 1000)
    return () => clearInterval(id)
  }, [])
  return (
    <div className="progress">
      <span role="status">
        {labels[stage]?.[fr ? 0 : 1] ??
          (fr ? "Recherche et vérification en cours" : "Searching and checking sources")}
      </span>
      <i />
      <i />
      <i />
      <span>{elapsed} s</span>
      {stop && (
        <button type="button" onClick={stop}>
          {fr ? "Arrêter" : "Stop"}
        </button>
      )}
    </div>
  )
}

function App() {
  const [view, setView] = useState("all"),
    [folder, setFolder] = useState(""),
    [destination, fileIn] = useState("")
  useEffect(() => {
    const sync = () =>
      show((current) =>
        location.hash === "#settings" ? "settings" : current === "settings" ? "" : current,
      )
    sync()
    window.addEventListener("hashchange", sync)
    return () => window.removeEventListener("hashchange", sync)
  }, [])
  const [prefs, setPrefs] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem("dg.preferences")) || {}
    } catch {
      return {}
    }
  })
  const fr = prefs.language !== "en",
    t = (a, b) => (fr ? a : b)
  const [chats, setChats] = useState(() => {
    try {
      return readChats(localStorage)
    } catch {
      return []
    }
  })
  const [id, setId] = useState(null),
    [query, search] = useState(""),
    [draft, write] = useState("")
  const [pending, wait] = useState(null),
    [voice, setVoice] = useState(""),
    [review, setReview] = useState(null)
  const [confirmed, confirm] = useState(false),
    [error, notify] = useState(""),
    [modal, show] = useState("")
  const [target, select] = useState(null),
    [name, rename] = useState(""),
    [turns, limit] = useState(24)
  const streaming = useRef(false),
    controller = useRef(null)
  const [newStyle, setNewStyle] = useState("")
  const [menu, toggle] = useState(() => window.matchMedia("(min-width: 861px)").matches)
  const [exporting, exportState] = useState(false)
  const input = useRef(),
    thread = useRef(),
    op = useRef(false),
    nav = useRef()
  const active = chats.find((c) => c.id === id)
  const customStyle = active ? active.style : newStyle
  const style = responseStyle({ style: customStyle }, prefs.style)
  const levels = [
    ["simple", t("Simple", "Simple")],
    ["standard", "Standard"],
    ["detailed", t("Détaillée", "Detailed")],
  ]
  const messages = active?.messages || [],
    last = messages.at(-1)
  const locked = !!(pending || voice || exporting)
  const [autoMessage, setAutoMessage] = useState(null)
  const speed = [0.8, 1, 1.15].includes(prefs.speed) ? prefs.speed : 1
  const needsCheck =
    review &&
    (review.uncertain_reading || review.needs_review || /\d|dose|insulin|m[eé]tformine?/i.test(draft))
  const fail = (msg) =>
    notify(msg || t("Service indisponible. Veuillez réessayer.", "Service unavailable. Please retry."))
  const starters = [
    [
      BookOpen,
      t("Comprendre le diabète", "Diabetes basics"),
      t("C’est quoi le diabète de type 2 ?", "What is type 2 diabetes?"),
    ],
    [
      Activity,
      t("Signes et symptômes", "Signs and symptoms"),
      t("Quels sont les symptômes du diabète ?", "What are the symptoms of diabetes?"),
    ],
    [
      FlaskConical,
      t("Analyses et suivi", "Tests and monitoring"),
      t("Que signifie l’HbA1c ?", "What is the A1C test?"),
    ],
    [
      Eye,
      t("Complications", "Complications"),
      t("Comment le diabète affecte les yeux ?", "How does diabetes affect the eyes?"),
    ],
  ]
  const offline = useConnection((r) => {
    streaming.current = r.progress === true
    if (Number.isInteger(r.turns) && r.turns > 0) limit(Math.min(64, r.turns))
  })
  useEffect(() => {
    const watcher = matchMedia("(min-width: 861px)")
    const resize = () => toggle(watcher.matches)
    watcher.addEventListener("change", resize)
    return () => watcher.removeEventListener("change", resize)
  }, [])
  useEffect(() => {
    document.documentElement.lang = fr ? "fr" : "en"
  }, [fr])
  useEffect(() => {
    const mobile = matchMedia("(max-width:860px)").matches
    const root = document.querySelector("main")
    root.inert = mobile && menu
    if (mobile && menu && !modal) nav.current?.querySelector("button")?.focus()
    const close = (e) => {
      if (e.key === "Escape" && !modal && mobile) toggle(false)
    }
    window.addEventListener("keydown", close)
    return () => window.removeEventListener("keydown", close)
  }, [menu, modal])
  useEffect(() => {
    if (thread.current) {
      const box = thread.current
      if (pending) box.scrollTop = box.scrollHeight
      else if (messages.length)
        box.querySelector(".turn:last-of-type")?.scrollIntoView({ block: "start" })
      else box.scrollTop = 0
    }
  }, [id, pending])
  useEffect(() => {
    const el = input.current
    function resize() {
      el.style.height = "auto"
      el.style.height = Math.min(144, el.scrollHeight) + "px"
    }
    resize()
    window.addEventListener("resize", resize)
    return () => window.removeEventListener("resize", resize)
  }, [draft, prefs, menu])
  function preference(k, v) {
    const next = { ...prefs, [k]: v }
    setPrefs(next)
    try {
      localStorage.setItem("dg.preferences", JSON.stringify(next))
    } catch {
      /* still works for this tab */
    }
  }
  function replace(chat) {
    if (chat.saved) {
      try {
        if (localStorage.getItem(prefix + chat.id) === null) chat = { ...chat, saved: false }
        else localStorage.setItem(prefix + chat.id, JSON.stringify(chat))
      } catch {
        fail(
          t(
            "Échec de sauvegarde. La nouvelle version reste dans cet onglet.",
            "Save failed. The new version is only in this tab.",
          ),
        )
      }
    }
    setChats((rows) =>
      [chat, ...rows.filter((c) => c.id !== chat.id)].sort((a, b) => b.updated - a.updated),
    )
  }
  function openChat(next, index) {
    if (locked) return
    stopSpeech()
    setAutoMessage(null)
    setId(next)
    setNewStyle("")
    write("")
    notify("")
    setReview(null)
    confirm(false)
    search("")
    if (matchMedia("(max-width:860px)").matches) toggle(false)
    if (index != null)
      requestAnimationFrame(() =>
        requestAnimationFrame(() => {
          const turn = document.getElementById("turn-" + index)
          turn?.focus({ preventScroll: true })
          turn?.scrollIntoView({ block: "start" })
        }),
      )
    else if (!matchMedia("(max-width:860px)").matches) requestAnimationFrame(() => input.current?.focus())
  }
  function manage(c) {
    select(c)
    rename(c.title)
    fileIn(c.folder || "")
    show("manage")
  }
  function saveOrDelete(remove) {
    try {
      if (target.saved) localStorage.removeItem(prefix + target.id)
      if (remove) {
        setChats((rows) => rows.filter((c) => c.id !== target.id))
        if (target.id === id) openChat(null)
      } else {
        const revised = {
          ...target,
          saved: !target.saved,
          folder: destination.trim(),
          title: name.trim() || target.title,
        }
        if (revised.saved) localStorage.setItem(prefix + target.id, JSON.stringify(revised))
        setChats((rows) => rows.map((c) => (c.id === target.id ? revised : c)))
      }
    } catch {
      fail(t("Stockage inaccessible. Modification annulée.", "Storage unavailable. Change cancelled."))
    }
    show("")
  }
  async function send(text, redo = false) {
    if (offline) return
    const question = text.trim()
    if (!question || question.length > 1000 || locked || op.current || (needsCheck && !confirmed)) return
    op.current = true
    const chat = active || { ...fresh(), style: newStyle },
      warning = review?.alert
    stopSpeech()
    notify("")
    wait({ question, redo })
    write("")
    try {
      const payload = requestFor(chat, question, turns, redo, warning)
      if (style !== "standard") payload.style = style
      controller.current = streaming.current ? new AbortController() : null
      const data = controller.current
        ? await streamChat(payload, controller.current.signal, (stage) => wait({ question, redo, stage }))
        : await post("chat", payload)
      if (controller.current?.signal.aborted) throw Error("Stopped")
      const revised = append(chat, question, data, redo, warning)
      setAutoMessage(review && prefs.autoRead ? revised.messages.at(-1) : null)
      replace(revised)
      setId(chat.id)
      setReview(null)
      confirm(false)
    } catch {
      if (!redo) write(question)
      if (!controller.current?.signal.aborted) fail()
    } finally {
      controller.current = null
      op.current = false
      wait(null)
    }
  }
  async function rate(index, useful) {
    const next = {
      ...active,
      messages: messages.map((m, i) => (i === index ? { ...m, rated: useful } : m)),
    }
    replace(next)
    try {
      await post("feedback", { useful, status: messages[index].status || "" }, 10000)
    } catch {
      fail(t("Avis non transmis.", "Feedback could not be sent."))
    }
  }
  function receive(data) {
    confirm(false)
    setReview(data)
    write(data.low_confidence ? "" : data.text)
    if (data.low_confidence)
      fail(
        t(
          "Enregistrement peu clair. Saisissez votre question.",
          "Unclear recording. Please type your question.",
        ),
      )
    input.current.focus()
  }
  async function pdf() {
    exportState(true)
    try {
      const module = await import("./export")
      await module.download(active, fr)
    } catch {
      fail(t("Export PDF impossible.", "PDF export failed."))
    } finally {
      exportState(false)
    }
  }
  const folders = [...new Set(chats.map((c) => c.folder).filter(Boolean))].sort()
  const currentFolder = folders.includes(folder) ? folder : ""
  const filtered = chats.filter(
    (c) =>
      (!currentFolder || c.folder === currentFolder) &&
      matches(c, query) &&
      (view !== "saved" || c.saved),
  )
  const favorites = filtered.flatMap((c) =>
    c.messages.flatMap((m, i) => (i % 2 && m.bookmarked === true ? [{ c, i }] : [])),
  )
  const preferences = () => {
    location.hash = "settings"
  }
  const switchLabel = t("Afficher ou masquer les discussions", "Toggle chat history")
  const settings = t("Préférences", "Preferences"),
    close = () => {
      if (location.hash === "#settings")
        history.replaceState(null, "", location.pathname + location.search)
      show("")
    }
  const items = messages.filter((_, i) => i % 2 === 0)
  return (
    <div
      className={
        "app" +
        (prefs.dark ? " dark" : "") +
        (prefs.large ? " large" : "") +
        (prefs.contrast ? " contrast" : "") +
        (prefs.spacious ? " spacious" : "") +
        (prefs.still ? " still" : "")
      }
    >
      {menu && (
        <>
          <div className="scrim" onClick={() => toggle(false)} />
          <aside ref={nav} aria-label={t("Historique", "Chat history")}>
            <div className="brand">
              <img src="/mark.svg" alt="" />
              DiaGuide
              <Action label={switchLabel} onClick={() => toggle(false)}>
                <PanelLeft />
              </Action>
            </div>
            <button className="primary new" disabled={locked} onClick={() => openChat(null)}>
              <Plus />
              {t("Nouvelle conversation", "New chat")}
            </button>
            <label className="search">
              <Search />
              <input
                type="search"
                value={query}
                onChange={(e) => search(e.target.value)}
                aria-label={t("Rechercher", "Search")}
                placeholder={t("Rechercher…", "Search chats…")}
              />
            </label>
            <div className="filters">
              {[
                ["all", t("Tout", "All")],
                ["saved", t("Enregistrés", "Saved")],
                ["stars", t("Favoris", "Starred")],
              ].map(([key, title]) => (
                <button key={key} aria-pressed={view === key} onClick={() => setView(key)}>
                  {title}
                </button>
              ))}
            </div>
            {!!folders.length && (
              <select
                className="folders"
                aria-label={t("Filtrer par dossier", "Filter by folder")}
                value={currentFolder}
                onChange={(e) => setFolder(e.target.value)}
              >
                <option value="">{t("Tous les dossiers", "All folders")}</option>
                {folders.map((f) => (
                  <option key={f}>{f}</option>
                ))}
              </select>
            )}
            <nav>
              {view === "stars" &&
                favorites.map(({ c, i }) => (
                  <div key={c.id + i} className="entry">
                    <button disabled={locked} onClick={() => openChat(c.id, (i - 1) / 2)}>
                      <Star />
                      <span>{c.messages[i - 1].content}</span>
                    </button>
                  </div>
                ))}
              {view === "stars" && !favorites.length && (
                <div className="empty">
                  {t(
                    "Utilisez l’étoile sous une réponse pour la retrouver ici.",
                    "Star a reply to find it here.",
                  )}
                </div>
              )}
              {view !== "stars" && !filtered.length && (
                <div className="empty">
                  {query ? (
                    t("Aucun résultat", "No results")
                  ) : (
                    <>
                      <MessageSquare />
                      {t("Vos discussions apparaîtront ici.", "Your chats will appear here.")}
                    </>
                  )}
                </div>
              )}
              {view !== "stars" &&
                filtered.map((c) => (
                  <div key={c.id} className={"entry" + (c.id === id ? " current" : "")}>
                    <button
                      disabled={locked}
                      onClick={() => openChat(c.id)}
                      aria-current={id === c.id}
                      title={c.title}
                    >
                      {c.saved ? <Bookmark /> : <MessageSquare />}
                      <span>
                        {c.title}
                        {c.folder && <small>{c.folder}</small>}
                      </span>
                    </button>
                    <Action
                      label={t("Gérer ", "Manage ") + c.title}
                      onClick={() => manage(c)}
                      disabled={locked}
                    >
                      <Ellipsis />
                    </Action>
                  </div>
                ))}
            </nav>
            <div className="privacy">
              <LockKeyhole />
              {t(
                "Sans sauvegarde, les discussions restent dans cet onglet.",
                "Unsaved chats stay in this tab.",
              )}
            </div>
            <button className="sideAction" onClick={preferences}>
              <Settings2 />
              {settings}
            </button>
          </aside>
        </>
      )}
      <main>
        <header>
          {!menu && (
            <Action label={switchLabel} onClick={() => toggle(true)}>
              <PanelLeft />
            </Action>
          )}
          <div className="headerTitle">
            {!menu && <img src="/mark.svg" alt="" />}
            <span>
              {active?.title || (!menu ? "DiaGuide" : t("Assistant santé", "Health assistant"))}
            </span>
          </div>
          {active && (
            <>
              <Action
                label={t("Gérer la discussion", "Manage chat")}
                disabled={locked}
                onClick={() => manage(active)}
              >
                {active.saved ? <Bookmark fill="currentColor" /> : <Ellipsis />}
              </Action>
              <Action label={t("Exporter en PDF", "Export PDF")} disabled={locked} onClick={pdf}>
                <FileDown />
              </Action>
            </>
          )}
          <button
            className="language"
            onClick={() => preference("language", fr ? "en" : "fr")}
            aria-label={(fr ? "FR" : "EN") + " · " + t("Switch to English", "Passer au français")}
          >
            <Languages />
            {fr ? "FR" : "EN"}
          </button>
          <Action
            label={prefs.dark ? t("Mode clair", "Light mode") : t("Mode sombre", "Dark mode")}
            onClick={() => preference("dark", !prefs.dark)}
          >
            {prefs.dark ? <Sun /> : <Moon />}
          </Action>
        </header>
        <div ref={thread} className="scroll">
          <div className="center">
            {!active && !pending && (
              <div className="intro">
                <section className="hero">
                  <div className="heroText">
                    <div className="badge">
                      <BookOpen />
                      {t("Sources officielles", "Official sources")}
                    </div>
                    <h1>
                      {t("Bonjour !", "Hello!")}
                      <br />
                      {t("Comment puis-je vous aider ?", "How can I help you?")}
                    </h1>
                    <p>
                      {t(
                        "Posez vos questions sur le diabète et retrouvez les sources de chaque réponse.",
                        "Ask about diabetes and explore the sources behind each answer.",
                      )}
                    </p>
                  </div>
                </section>
                <h2 className="promptTitle">{t("Par où commencer ?", "Where to start?")}</h2>
                <div className="cards">
                  {starters.map(([Icon, title, q], i) => (
                    <button key={i} disabled={locked || !!review || !!draft} onClick={() => send(q)}>
                      <span className={"tile tile" + i}>
                        <Icon />
                      </span>
                      <span>
                        <b>{title}</b>
                        <span>{q.replace(/ (?=[?!:;])/g, "\u00a0")}</span>
                      </span>
                      <ArrowUpRight />
                    </button>
                  ))}
                </div>
              </div>
            )}
            {items.map((q, i) => (
              <section tabIndex={-1} id={"turn-" + i} className="turn" key={id + "-" + i}>
                <div className="question">{q.content}</div>
                <Answer
                  offline={offline}
                  star={
                    locked
                      ? null
                      : () =>
                          replace({
                            ...active,
                            messages: messages.map((m, j) =>
                              j === i * 2 + 1 ? { ...m, bookmarked: !m.bookmarked } : m,
                            ),
                          })
                  }
                  saved={active.saved}
                  key={messages[i * 2 + 1].content}
                  message={{ ...messages[i * 2 + 1], id: "m" + i }}
                  speed={speed}
                  recording={!!voice}
                  autoplay={autoMessage === messages[i * 2 + 1]}
                  fr={fr}
                  busy={locked || !!review || !!draft}
                  redo={i === items.length - 1 ? () => send(q.content, true) : null}
                  rate={(v) => rate(i * 2 + 1, v)}
                  fail={fail}
                />
              </section>
            ))}
            {pending && (
              <>
                {!pending.redo && <div className="question">{pending.question}</div>}
                <Progress
                  fr={fr}
                  stage={pending.stage}
                  stop={controller.current ? () => controller.current?.abort() : null}
                />
              </>
            )}
            {last?.status === "idk" && last.choices?.length > 0 && !last.alert && !pending && (
              <div className="suggestions">
                {last.choices.map((q) => (
                  <button
                    disabled={offline || locked || !!review || !!draft}
                    key={q}
                    onClick={() => send(q)}
                  >
                    <ArrowRight />
                    {q}
                  </button>
                ))}
              </div>
            )}
            {last?.status === "answered" && !last.alert && !pending && (
              <div className="suggestions">
                {suggest(items.at(-1).content, fr, last.content, items).map((q) => (
                  <button
                    disabled={offline || locked || !!review || !!draft}
                    key={q}
                    onClick={() => send(q)}
                  >
                    <ArrowRight />
                    {q}
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
        <footer>
          {offline && (
            <div className="offline" role="status">
              {t("Hors ligne · Lecture locale uniquement", "Offline · Local reading only")}
            </div>
          )}
          <div className="center">
            {error && (
              <div className="alert" role="alert">
                {error}
                <Action label="OK" onClick={() => notify("")}>
                  <X />
                </Action>
              </div>
            )}
            {voice && (
              <div role="status">
                {voice === "recording"
                  ? t("Enregistrement · 60 s max", "Recording · 60 s max")
                  : t("Traitement audio…", "Processing audio…")}
              </div>
            )}
            {review && (
              <div className="review">
                {review.alert && (
                  <div role="alert" className="alert">
                    {review.alert}
                  </div>
                )}
                <div className="row">
                  {t("Vérifiez la transcription avant l’envoi.", "Review the transcript before sending.")}
                  <Action
                    disabled={locked}
                    label={t("Annuler la dictée", "Discard dictation")}
                    onClick={() => {
                      setReview(null)
                      write("")
                      confirm(false)
                    }}
                  >
                    <X />
                  </Action>
                </div>
                {review.alternate && !review.low_confidence && (
                  <details>
                    <summary>{t("Autre transcription possible", "Alternative transcript")}</summary>
                    <p>{review.alternate}</p>
                    {review.alternate.length <= 1000 && (
                      <button
                        type="button"
                        disabled={locked}
                        onClick={() => {
                          write(review.alternate)
                          setReview({
                            ...review,
                            text: review.alternate,
                            alternate: review.text,
                            needs_review: true,
                          })
                          confirm(false)
                        }}
                      >
                        {t("Utiliser cette version", "Use this version")}
                      </button>
                    )}
                  </details>
                )}
                {needsCheck && (
                  <label>
                    <input
                      type="checkbox"
                      checked={confirmed}
                      onChange={(e) => confirm(e.target.checked)}
                    />
                    {t(
                      "J’ai vérifié les médicaments, nombres, décimales et unités.",
                      "I checked medicines, numbers, decimals and units.",
                    )}
                  </label>
                )}
              </div>
            )}
            <label className="answer-style">
              {t("Réponse", "Answer")}
              <select
                aria-label={t("Niveau pour cette discussion", "Answer level for this chat")}
                disabled={locked}
                value={levels.some(([k]) => k === customStyle) ? customStyle : ""}
                onChange={(e) =>
                  active ? replace({ ...active, style: e.target.value }) : setNewStyle(e.target.value)
                }
              >
                <option value="">
                  {t("Défaut", "Default")} ·{" "}
                  {levels.find(([k]) => k === responseStyle(null, prefs.style))[1]}
                </option>
                {levels.map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
            <form
              className="composer"
              onSubmit={(e) => {
                e.preventDefault()
                send(draft)
              }}
            >
              <textarea
                ref={input}
                maxLength={1000}
                rows={1}
                disabled={locked}
                aria-label={t("Votre question", "Your question")}
                placeholder={t("Votre question…", "Ask a question…")}
                onKeyDown={(e) => {
                  if (
                    e.key === "Enter" &&
                    !e.shiftKey &&
                    !e.nativeEvent.isComposing &&
                    !matchMedia("(pointer:coarse)").matches
                  ) {
                    e.preventDefault()
                    send(draft)
                  }
                }}
                value={draft}
                onChange={(e) => {
                  write(e.target.value)
                  confirm(false)
                }}
              />
              {draft.length > 900 && <small>{draft.length}/1000</small>}
              <Voice
                {...{ fr, receive, fail, state: voice, setState: setVoice }}
                autoStop={!!prefs.autoStop}
                language={["fr", "en"].includes(prefs.dictation) ? prefs.dictation : "auto"}
                disabled={offline || !!pending || !!draft || !!review}
              />
              <button
                className="primary send"
                disabled={offline || locked || !draft.trim() || (needsCheck && !confirmed)}
                aria-label={t("Envoyer", "Send")}
              >
                <ArrowUp />
              </button>
            </form>
            <div className="disclaimer">
              <ShieldCheck />
              <span>
                {safety(fr)}
                <br />
                {t(
                  "Prototype universitaire · Validation médicale en attente",
                  "Academic prototype · Medical review pending",
                )}
              </span>
            </div>
          </div>
        </footer>
        {!review && !voice && !pending && (
          <div className="mobileBar">
            <button
              onClick={() => {
                setView("all")
                toggle(true)
              }}
            >
              <History />
              {t("Historique", "History")}
            </button>
            <button disabled={locked} onClick={() => openChat(null)}>
              <Plus />
              {t("Nouveau", "New")}
            </button>
            <button
              onClick={() => {
                setView("stars")
                setFolder("")
                search("")
                toggle(true)
              }}
            >
              <Star />
              {t("Favoris", "Starred")}
            </button>
            <button onClick={preferences}>
              <Settings />
              {t("Réglages", "Settings")}
            </button>
          </div>
        )}
      </main>
      {modal === "settings" && (
        <Dialog full title={settings} close={close}>
          <h3>{t("Explications", "Explanations")}</h3>
          <label className="option">
            {t("Niveau par défaut", "Default answer level")}
            <select
              value={responseStyle(null, prefs.style)}
              onChange={(e) => preference("style", e.target.value)}
            >
              {levels.map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <p>
            {t(
              "Simple privilégie les mots courants. Détaillée ajoute du contexte si les sources le permettent. Le menu près de votre question change uniquement cette discussion.",
              "Simple favors everyday words. Detailed adds context when supported by sources. The menu near your question applies only to this chat.",
            )}
          </p>
          <p>
            {t(
              "Pour une seule réponse, commencez par « Je débute, » ou « En détail, ». Vous pouvez aussi demander « Reprends la deuxième question ».",
              "For just one reply, start with “In simple terms,” or “In detail,”. You can also ask “Go back to the second question”.",
            )}
          </p>
          <h3>{t("Affichage et accessibilité", "Display and accessibility")}</h3>
          {[
            ["dark", t("Mode sombre", "Dark mode")],
            ["large", t("Grand texte et grands boutons", "Large text and controls")],
            ["contrast", t("Contraste élevé", "High contrast")],
            ["spacious", t("Espacer les lignes", "Wider line spacing")],
            ["still", t("Réduire les animations", "Reduce motion")],
            ["autoStop", t("Terminer la dictée après une pause", "End dictation after a pause")],
            [
              "autoRead",
              t("Lire les réponses aux questions dictées", "Read replies to voice questions aloud"),
            ],
          ].map(([k, label]) => (
            <React.Fragment key={k}>
              {k === "autoStop" && <h3>{t("Voix et langue", "Voice and language")}</h3>}
              <label className="option">
                {label}
                <input
                  type="checkbox"
                  checked={!!prefs[k]}
                  onChange={(e) => preference(k, e.target.checked)}
                />
              </label>
            </React.Fragment>
          ))}
          <label className="option">
            {t("Langue de dictée", "Dictation language")}
            <select
              value={prefs.dictation || "auto"}
              onChange={(e) => preference("dictation", e.target.value)}
            >
              <option value="auto">{t("Automatique", "Automatic")}</option>
              <option value="fr">Français</option>
              <option value="en">English</option>
            </select>
          </label>
          <label className="option">
            {t("Vitesse de lecture", "Reading speed")}
            <select value={speed} onChange={(e) => preference("speed", Number(e.target.value))}>
              <option value="0.8">{t("Lente", "Slow")} · 0.8×</option>
              <option value="1">Standard · 1×</option>
              <option value="1.15">{t("Rapide", "Fast")} · 1.15×</option>
            </select>
          </label>
          <label className="option">
            {t("Langue", "Language")}
            <select value={fr ? "fr" : "en"} onChange={(e) => preference("language", e.target.value)}>
              <option value="fr">Français</option>
              <option value="en">English</option>
            </select>
          </label>
          <Install fr={fr} />
        </Dialog>
      )}
      {modal === "manage" && (
        <Dialog title={t("Gérer la discussion", "Manage chat")} close={close}>
          <form
            className="rename"
            onSubmit={(e) => {
              e.preventDefault()
              replace({ ...target, folder: destination.trim(), title: name.trim() || target.title })
              close()
            }}
          >
            <input
              list="folders"
              placeholder={t("Dossier (facultatif)", "Folder (optional)")}
              aria-label={t("Dossier", "Folder")}
              maxLength={48}
              value={destination}
              onChange={(e) => fileIn(e.target.value)}
            />
            <datalist id="folders">
              {folders.map((f) => (
                <option key={f} value={f} />
              ))}
            </datalist>
            <button className="primary">{t("Classer", "Move")}</button>
          </form>
          <form
            className="rename"
            onSubmit={(e) => {
              e.preventDefault()
              if (name.trim()) {
                replace({ ...target, title: name.trim(), folder: destination.trim() })
                close()
              }
            }}
          >
            <input
              aria-label={t("Titre", "Title")}
              value={name}
              maxLength={90}
              onChange={(e) => rename(e.target.value)}
            />
            <button className="primary" disabled={!name.trim()}>
              <Pencil />
              {t("Renommer", "Rename")}
            </button>
          </form>
          <p>
            {t(
              "La sauvegarde conserve le texte dans ce navigateur, même après fermeture. Évitez les appareils partagés.",
              "Saved text stays in this browser after closing. Avoid shared devices.",
            )}
          </p>
          <button className="option" onClick={() => saveOrDelete(false)}>
            <Bookmark />
            {target.saved
              ? t("Retirer la sauvegarde", "Remove saved copy")
              : t("Sauvegarder dans ce navigateur", "Save in this browser")}
          </button>
          <button className="option danger" onClick={() => show("delete")}>
            <Trash2 />
            {t("Supprimer", "Delete")}
          </button>
        </Dialog>
      )}
      {modal === "delete" && (
        <Dialog title={t("Supprimer cette discussion ?", "Delete this chat?")} close={close}>
          <p>{target.title}</p>
          <p>
            {t("La copie sauvegardée sera également supprimée.", "This also deletes the saved copy.")}
          </p>
          <div className="row">
            <button onClick={close}>{t("Annuler", "Cancel")}</button>
            <button className="primary destroy" onClick={() => saveOrDelete(true)}>
              {t("Confirmer la suppression", "Confirm deletion")}
            </button>
          </div>
        </Dialog>
      )}
    </div>
  )
}
createRoot(document.getElementById("root")).render(<App />)
