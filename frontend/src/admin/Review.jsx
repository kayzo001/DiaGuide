import React, { useState, useRef } from "react"
import { ChevronLeft, ChevronRight, Search } from "lucide-react"
import { Data, Table, Export, Metrics, Select, useSession, Link } from "./common"
import { selectRows, states, fields } from "./review"
import { Case, Decision } from "./Case"

export function Review({ conflict }) {
  const { reviewOnly } = useSession()
  const [f, set] = useState({}),
    [page, go] = useState(1),
    [size, per] = useState(10),
    [id, choose] = useState("")
  const detail = useRef()
  const path = conflict ? "conflicts" : "medical"
  const filter = (k, v) => {
    set(k === "queue" ? { queue: v } : { ...f, [k]: v })
    go(1)
    choose("")
  }
  return (
    <Data path={path}>
      {(rows) => {
        if (!rows.length)
          return <p>Aucun {conflict ? "conflit" : "dossier"} chargé. Vérifiez le registre.</p>
        const count = (s) => rows.filter((r) => r.state === s).length
        const done = count("Approuvé") + count("Rejeté")
        const metrics = conflict
          ? [
              ["Comparaisons", rows.length],
              ["En attente", count("En attente")],
              ["À préciser", count("À préciser")],
              ["Conflits confirmés", count("Conflit confirmé")],
            ]
          : [["Dossiers", rows.length], ...states.map((s) => [s, count(s)])]
        const extracted = rows.filter((r) => r.category === "Extraction"),
          context = rows.filter((r) => r.context_id)
        const standalone = context.filter((x) => x.id === x.context_id).length
        const pool =
          f.queue === "context"
            ? context
                .map((x) => ({ ...x, priority: x.context_priority }))
                .sort(
                  (a, b) =>
                    a.priority.localeCompare(b.priority) || a.context_id.localeCompare(b.context_id),
                )
            : f.queue === "extract"
              ? extracted
              : rows
        const results = selectRows(pool, f)
        const pages = Math.max(1, Math.ceil(results.length / size)),
          current = Math.min(page, pages)
        const slice = results.slice((current - 1) * size, current * size)
        const selected = (slice.find((r) => r.id === id) || slice[0])?.id
        const select = (k, label, options = fields(pool, k)) => (
          <Select
            label={label}
            value={f[k] || ""}
            empty="Tous"
            options={options}
            onChange={(e) => filter(k, e.target.value)}
          />
        )
        const move = (n) => {
          go(n)
          choose("")
        }
        return (
          <>
            <Metrics entries={metrics} />
            {conflict ? (
              <p>Une divergence peut dépendre de la population, du geste ou de la date du guide.</p>
            ) : (
              <>
                <div className="progress">
                  <progress value={done} max={rows.length} />
                  {done} décisions finales sur {rows.length}
                </div>
                <p className="muted">
                  Les avis sont conservés dans Neo4j. Une approbation ne publie aucune réponse et ne
                  modifie aucune alerte.
                </p>
              </>
            )}
            <section className="panel">
              {!conflict && (
                <div className="tabs">
                  {[
                    ["", "Tous les dossiers", rows.length],
                    ["extract", "Réextraction", extracted.length],
                    ["context", "Contextes cliniques", context.length],
                  ].map(([k, label, n]) => (
                    <button
                      key={k}
                      aria-pressed={(f.queue || "") === k}
                      onClick={() => filter("queue", k)}
                    >
                      {label}
                      <b>{n}</b>
                    </button>
                  ))}
                </div>
              )}
              {f.queue === "context" && (
                <p>
                  {standalone} dossiers distincts et {context.length - standalone} compléments. La
                  priorité concerne la lecture du contexte, sans valeur de triage.
                </p>
              )}
              <div className="filters">
                <label className="search">
                  Rechercher
                  <div>
                    <Search />
                    <input
                      type="search"
                      placeholder={
                        conflict ? "Médicament, complication, organisme…" : "Dossier, terme ou organisme…"
                      }
                      value={f.q || ""}
                      onChange={(e) => filter("q", e.target.value)}
                    />
                  </div>
                </label>
                {conflict ? (
                  <>
                    {select("category", "Domaine")}
                    {select("flag", "Signal détecté")}
                    {select("state", "Avis médical")}
                  </>
                ) : (
                  <>
                    {select("state", "État de la revue", ["À traiter", ...states])}
                    {select("category", "Catégorie")}
                    {select("priority", "Priorité", ["P1", "P2"])}
                    {select("predicate", "Relation")}
                    {!reviewOnly && (
                      <label className="check">
                        <input
                          type="checkbox"
                          checked={!!f.published}
                          onChange={(e) => filter("published", e.target.checked)}
                        />
                        Dossiers publiés
                      </label>
                    )}
                  </>
                )}
              </div>
              <div className="row">
                <strong>{results.length} résultat(s)</strong>
                <div className="pager">
                  <Select
                    label="Par page"
                    options={[10, 20, 50]}
                    value={size}
                    onChange={(e) => {
                      per(+e.target.value)
                      move(1)
                    }}
                  />
                  <button
                    aria-label="Page précédente"
                    disabled={current <= 1}
                    onClick={() => move(current - 1)}
                  >
                    <ChevronLeft />
                  </button>
                  <Select
                    label={"Page sur " + pages}
                    options={Array.from({ length: pages }, (_, i) => i + 1)}
                    value={current}
                    onChange={(e) => move(+e.target.value)}
                  />
                  <button
                    aria-label="Page suivante"
                    disabled={current >= pages}
                    onClick={() => move(current + 1)}
                  >
                    <ChevronRight />
                  </button>
                </div>
              </div>
              {selected ? (
                <div className="records">
                  {slice.map((r) => (
                    <button
                      className="record"
                      key={r.id}
                      aria-current={selected === r.id}
                      onClick={() => {
                        choose(r.id)
                        detail.current?.scrollIntoView({ block: "start" })
                      }}
                    >
                      <span>
                        <b>{r.id}</b>
                        <small>{r.context_id && r.context_id !== r.id ? r.context_id : r.category}</small>
                      </span>
                      <span>
                        {r.statement || r.title}
                        <small>
                          {conflict
                            ? r.publishers + " · " + r.flag
                            : r.predicate +
                              " · " +
                              (r.available ? "Sources référencées" : "Sources à revoir")}
                        </small>
                      </span>
                      <span className="tag">
                        {r.priority} {r.state}
                      </span>
                      <ChevronRight />
                    </button>
                  ))}
                </div>
              ) : (
                <p>Aucun résultat pour ces filtres.</p>
              )}
              {!conflict && (
                <details>
                  <summary>Registre et export des avis</summary>
                  <Export rows={results} file="dossiers_diaguide">
                    Télécharger la sélection
                  </Export>
                  <Data path="medical-history">
                    {(events) => (
                      <>
                        <Export rows={events} file="avis_diaguide">
                          Télécharger les avis
                        </Export>
                        <Table rows={events} />
                      </>
                    )}
                  </Data>
                </details>
              )}
            </section>
            <div ref={detail} className="detail">
              {selected && (
                <Data path={path + "/" + encodeURIComponent(selected)}>
                  {(item) =>
                    conflict ? (
                      <Conflict item={item} key={selected} />
                    ) : (
                      <Case d={item} id={selected} key={selected} />
                    )
                  }
                </Data>
              )}
            </div>
            {!reviewOnly && !conflict && (
              <details className="panel">
                <summary>Inventaire technique du graphe</summary>
                <Data path="graph-stats">
                  {(s) => (
                    <>
                      <Table rows={s.review} />
                      <pre>{JSON.stringify(s.relations, null, 2)}</pre>
                    </>
                  )}
                </Data>
              </details>
            )}
          </>
        )
      }}
    </Data>
  )
}
function Conflict({ item }) {
  return (
    <section className="panel">
      <small>
        {item.id} · {item.flag}
      </small>
      <h2>{item.question}</h2>
      <p>{item.chronology}</p>
      <p className="warning">Une date plus récente ne tranche pas un conflit.</p>
      <div className="split">
        {item.sources.map((s) => (
          <article key={s.id}>
            <h3>
              {s.org} · {s.year}
            </h3>
            <b>{s.title}</b>
            <p>{s.scope}</p>
            <blockquote>{s.quote.replaceAll("<br>", " ").replace(/<\/?sup>/g, "")}</blockquote>
            <Link href={s.link || s.url}>
              Document original · {s.org} · {s.id}
            </Link>
            <details>
              <summary>Passage complet · {s.org}</summary>
              <small>{s.locator}</small>
              <pre>{s.text}</pre>
            </details>
          </article>
        ))}
      </div>
      {item.history.length > 0 && (
        <details>
          <summary>
            Dernier avis médical · {item.history[0].decision} · Historique ({item.history.length})
          </summary>
          <Table rows={item.history} />
        </details>
      )}
      <p className="notice">
        La décision reste dans le registre médical. Elle ne publie aucune consigne et ne modifie aucun
        traitement.
      </p>
      {item.sources.length === 2 ? (
        <Decision d={item} conflict id={item.id} />
      ) : (
        <p role="alert">Comparaison incomplète.</p>
      )}
    </section>
  )
}
