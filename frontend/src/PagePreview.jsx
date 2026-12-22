import React, { useEffect, useRef, useState } from "react"
import { post } from "./chat"
import { X, ZoomIn, ZoomOut, FileText } from "lucide-react"

export default function PagePreview({ source, fr }) {
  const dialog = useRef()
  const [page, select] = useState(null),
    [result, set] = useState(null),
    [scale, zoom] = useState(1)
  const { chunk_id, extrait, preview_key, local_preview: local } = source
  const pages = local ? [1] : source.preview_pages || source.pages
  const kind = local ? "local" : "original"
  const label = local
    ? fr
      ? "Extrait PDF local"
      : "Local PDF excerpt"
    : fr
      ? "Page originale"
      : "Original page"
  useEffect(() => {
    if (!page) return
    const controller = new AbortController()
    dialog.current.showModal()
    set(null)
    post("source-page", { chunk_id, excerpt: extrait, page, preview_key, kind }, 15000, controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) set(data)
      })
      .catch(() => {
        if (!controller.signal.aborted) set(false)
      })
    return () => controller.abort()
  }, [page, chunk_id, extrait, preview_key, kind])
  return (
    <>
      <button className="previewButton" onClick={() => select(pages[0])}>
        <FileText />
        {local ? label : fr ? "Voir la page PDF" : "Preview PDF page"}
      </button>
      <dialog className="pageDialog" ref={dialog} onClose={() => select(null)} aria-label={label}>
        <div className="toolbar">
          {local ? (
            <strong style={{ marginRight: "auto" }}>{label}</strong>
          ) : (
            <select
              aria-label="Page"
              value={page || pages[0]}
              onChange={(e) => select(Number(e.target.value))}
            >
              {pages.map((n) => (
                <option key={n} value={n}>
                  Page {n}
                </option>
              ))}
            </select>
          )}
          <button disabled={scale <= 1} aria-label="Zoom −" onClick={() => zoom(scale - 0.5)}>
            <ZoomOut />
          </button>
          <button disabled={scale >= 3} aria-label="Zoom +" onClick={() => zoom(scale + 0.5)}>
            <ZoomIn />
          </button>
          <button aria-label={fr ? "Fermer" : "Close"} onClick={() => dialog.current.close()}>
            <X />
          </button>
        </div>
        {local && (
          <small style={{ display: "block" }}>
            {fr
              ? "Mise en page DiaGuide à partir du texte indexé. Vérifiez le document source pour le contexte et les tableaux."
              : "DiaGuide layout from indexed text. Check the original for context and tables."}
          </small>
        )}
        <small role="status">
          {result === null
            ? fr
              ? "Chargement…"
              : "Loading…"
            : !result
              ? fr
                ? "Aperçu indisponible ou expiré. Consultez l’extrait."
                : "Preview unavailable or expired. See excerpt."
              : result.boxes.length
                ? fr
                  ? "Mots de l’extrait surlignés"
                  : "Matching words highlighted"
                : fr
                  ? "Aucun passage identifié avec certitude"
                  : "No confident match"}
        </small>
        <div className="sheetScroll">
          {result && (
            <div className="sheet" style={{ width: scale * 100 + "%" }}>
              <img
                src={result.image}
                alt={source.titre + (local ? " · " + label : " · p. " + page)}
                onLoad={(e) => {
                  const box = e.currentTarget.parentElement.parentElement
                  box.scrollTop = Math.max(
                    0,
                    ((result.boxes[0]?.[1] || 0) * e.currentTarget.height) / 100 - 80,
                  )
                  box.scrollLeft = 0
                }}
              />
              {result.boxes.map(([x, y, w, h], i) => (
                <i key={i} style={{ left: x + "%", top: y + "%", width: w + "%", height: h + "%" }} />
              ))}
            </div>
          )}
        </div>
      </dialog>
    </>
  )
}
