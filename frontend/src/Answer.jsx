import React, { useEffect, useState, useRef } from "react"
import {
  BookOpen,
  Copy,
  Check,
  Volume2,
  RotateCcw,
  ThumbsUp,
  ThumbsDown,
  ArrowUpRight,
  ChevronDown,
  LoaderCircle,
  Square,
} from "lucide-react"
import { plain, post, warnings, url } from "./chat"
import { Star } from "lucide-react"
import PagePreview from "./PagePreview"

export function Action({ label, children, ...props }) {
  return (
    <button aria-label={label} title={label} type="button" className="icon" {...props}>
      {children}
    </button>
  )
}

export function stopSpeech() {
  window.dispatchEvent(new Event("dg-stop-speech"))
}

export function Answer({
  message: m,
  star,
  saved,
  offline,
  fr,
  redo,
  rate,
  fail,
  busy,
  speed = 1,
  autoplay = false,
  recording = false,
}) {
  const t = (a, b) => (fr ? a : b)
  const [source, setSource] = useState(null),
    [copied, setCopied] = useState(false),
    [manual, setManual] = useState(false)
  const [playing, setPlaying] = useState(false),
    [loading, setLoading] = useState(false)
  const audio = useRef(),
    request = useRef(null)
  function stop() {
    request.current?.abort()
    request.current = null
    if (audio.current) {
      audio.current.onended = null
      audio.current.onerror = null
      audio.current.pause()
      URL.revokeObjectURL(audio.current.src)
      audio.current = null
    }
    setPlaying(false)
    setLoading(false)
  }
  useEffect(() => {
    window.addEventListener("dg-stop-speech", stop)
    const escape = (e) => {
      if (e.key === "Escape") stop()
    }
    window.addEventListener("keydown", escape)
    if (autoplay) listen()
    return () => {
      window.removeEventListener("dg-stop-speech", stop)
      window.removeEventListener("keydown", escape)
      stop()
    }
  }, [])
  async function listen() {
    if (playing || loading) return stop()
    stopSpeech()
    const current = new AbortController()
    request.current = current
    const timer = setTimeout(() => current.abort(), 120000)
    setLoading(true)
    try {
      const text = [...warnings(m, m.lang ? m.lang === "fr" : fr), m.content].filter(Boolean).join(" ")
      if (text.length > 5000) throw Error("Too long")
      const blob = await post("tts", { text, lang: m.lang, rate: speed }, 120000, current.signal)
      if (request.current !== current) return
      audio.current = new Audio(URL.createObjectURL(blob))
      audio.current.onended = stop
      audio.current.onerror = () => {
        if (request.current === current) {
          stop()
          fail(t("Lecture impossible.", "Playback failed."))
        }
      }
      await audio.current.play()
      if (request.current === current) setPlaying(true)
    } catch {
      if (request.current === current) {
        stop()
        fail(t("Lecture indisponible. Réessayez avec Écouter.", "Audio unavailable. Try Listen again."))
      }
    } finally {
      clearTimeout(timer)
      if (request.current === current) setLoading(false)
    }
  }
  async function copy() {
    try {
      await navigator.clipboard.writeText(plain(m, fr))
      setCopied(true)
      setTimeout(() => setCopied(false), 1900)
    } catch {
      setManual(true)
    }
  }
  const sources = m.sources || []
  function reveal(n) {
    setSource(n)
    requestAnimationFrame(() => document.getElementById(m.id + "-src" + n)?.focus())
  }
  return (
    <article className="answer">
      <div className="signature">
        <img src="/mark.svg" alt="" />
        DiaGuide
      </div>
      {warnings(m, fr).map((a, i) => (
        <div key={i} className="alert" role="alert">
          {a}
        </div>
      ))}
      {m.comparison && m.comparison !== "possible_conflict" && (
        <small>
          {t(
            "Comparaison des sources · Consultez les extraits originaux",
            "Source comparison · Check the original excerpts",
          )}
        </small>
      )}
      <div className="body" aria-live="polite">
        {m.content.split(/(\[\d+\])/).map((piece, i) => {
          const n = Number(piece.slice(1, -1))
          return i % 2 && sources.some((s) => s.n === n) ? (
            <button className="ref" key={i} aria-label={"Source " + n} onClick={() => reveal(n)}>
              {piece}
            </button>
          ) : (
            piece
          )
        })}
      </div>
      {sources.length > 0 && (
        <div className="sources">
          {sources.map((s) => (
            <div key={s.n} className="source">
              <button
                id={m.id + "-src" + s.n}
                className="sourceTitle"
                aria-expanded={source === s.n}
                onClick={() => setSource(source === s.n ? null : s.n)}
              >
                <BookOpen /> [{s.n}] {s.organisme} · {s.annee}
                <span>
                  {s.section || s.titre}
                  {s.pages?.length ? " · PDF p. " + s.pages.join(", ") : ""}
                </span>
                <ChevronDown />
              </button>
              {source === s.n && (
                <div className="preview">
                  <strong>{s.titre}</strong>
                  <p>{s.extrait}</p>
                  {s.preview_key &&
                    (s.local_preview || s.pages?.length > 0) &&
                    !offline &&
                    m.status === "answered" &&
                    !m.alert &&
                    !m.comparison && <PagePreview source={s} fr={fr} />}
                  {s.pages?.length > 0 && <p>PDF · p. {s.pages.join(", ")}</p>}
                  {url(s) && (
                    <a href={url(s)} target="_blank" rel="noreferrer">
                      {t("Ouvrir le document", "Open document")} <ArrowUpRight />
                    </a>
                  )}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
      {m.facts?.length > 0 && (
        <details>
          <summary>{t("Relations du graphe utilisées", "Graph relations used")}</summary>
          {m.facts.map((f, i) => (
            <p key={i}>{f}</p>
          ))}
        </details>
      )}
      <div className="actions">
        <Action
          label={
            m.bookmarked
              ? t("Retirer des favoris", "Unstar reply")
              : t("Ajouter aux favoris", "Star reply")
          }
          disabled={!star}
          aria-pressed={!!m.bookmarked}
          onClick={star}
        >
          <Star fill={m.bookmarked ? "currentColor" : "none"} />
        </Action>
        <Action label={t("Copier", "Copy")} onClick={copy}>
          {copied ? <Check /> : <Copy />}
        </Action>
        <Action
          label={playing || loading ? t("Arrêter la lecture", "Stop playback") : t("Écouter", "Listen")}
          disabled={recording || (offline && !playing && !loading)}
          onClick={listen}
        >
          {loading ? <LoaderCircle className="spin" /> : playing ? <Square /> : <Volume2 />}
        </Action>
        {redo && !m.alert && m.status !== "emergency" && (
          <Action label={t("Régénérer", "Regenerate")} disabled={offline || busy} onClick={redo}>
            <RotateCcw />
          </Action>
        )}
        <span className="separator" />
        {[true, false].map((v, i) => (
          <Action
            key={i}
            label={v ? t("Utile", "Helpful") : t("Pas utile", "Not helpful")}
            aria-pressed={m.rated === v}
            disabled={offline || busy || m.rated != null}
            onClick={() => rate(v)}
          >
            {i ? <ThumbsDown /> : <ThumbsUp />}
          </Action>
        ))}
        <small role="status">
          {copied ? t("Copié", "Copied") : m.rated != null ? t("Merci", "Thanks") : ""}
        </small>
      </div>
      {m.bookmarked && !saved && (
        <small>
          {t("Sauvegardez la discussion pour conserver ce favori.", "Save the chat to keep this star.")}
        </small>
      )}
      {manual && (
        <textarea
          readOnly
          autoFocus
          aria-label={t("Texte à copier", "Text to copy")}
          onFocus={(e) => e.target.select()}
          value={plain(m, fr)}
        />
      )}
    </article>
  )
}
