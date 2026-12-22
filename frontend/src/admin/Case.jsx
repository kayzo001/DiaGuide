import React, { useState } from "react"
import { BookOpenCheck } from "lucide-react"
import { Data, Table, Link, Select, Submit, Confirm, useSession } from "./common"
import { available, latest, textFor, reviewed, conclusions } from "./review"
import { fold } from "../chat"

export function Decision({ d, id, source, conflict = false }) {
  const { api } = useSession()
  async function save(body) {
    const payload = reviewed(d, conflict ? body : { ...body, source }, conflict)
    await api((conflict ? "conflicts/" : "medical/") + encodeURIComponent(id), "POST", payload)
    return id + " · Avis enregistré dans l’historique. Aucune publication automatique."
  }
  return (
    <article>
      <h3>{conflict ? "Conclusion médicale" : "Avis du médecin"}</h3>
      <Submit action={save} label={conflict ? "Consigner la décision" : "Enregistrer l’avis"}>
        <label>
          Nom du médecin
          <input name="name" required minLength={3} maxLength={120} />
        </label>
        <label>
          Qualification / spécialité
          <input name="qualification" required minLength={3} maxLength={160} />
        </label>
        {!conflict && (
          <>
            <label>
              Formulation examinée
              <textarea
                name="statement"
                rows={5}
                defaultValue={textFor(d)}
                required
                minLength={5}
                maxLength={1800}
              />
            </label>
            <small>
              Pour modifier un texte, enregistrez d’abord « À préciser », puis relisez la nouvelle
              formulation.
            </small>
          </>
        )}
        <label>
          {conflict ? "Références vérifiées, pages ou sections" : "Édition et page ou section"}
          <input name="reference" required minLength={3} maxLength={conflict ? 500 : 350} />
        </label>
        <label>
          {conflict ? "Justification, population et exceptions" : "Justification et conditions cliniques"}
          <textarea name="reason" required rows={4} minLength={8} maxLength={2000} />
        </label>
        <Select
          label={conflict ? "Conclusion clinique" : "Décision"}
          name="state"
          options={conflict ? conclusions : ["À préciser", "Approuvé", "Rejeté"]}
        />
        <Confirm>
          {conflict
            ? "Je confirme être médecin et avoir vérifié les deux publications."
            : "Je confirme être le médecin responsable et avoir examiné les sources et les limites."}
        </Confirm>
      </Submit>
    </article>
  )
}

function Release({ id, d }) {
  const { api } = useSession()
  const path = "releases/" + encodeURIComponent(id)
  const current = latest(d),
    action = d.published ? "Retirer" : "Publier"
  return (
    <details open={d.state === "Approuvé"}>
      <summary>Publication contrôlée et retraits</summary>
      <Data path={path}>
        {(events) => (
          <>
            <Table rows={events} />
            {d.state !== "Approuvé" || current?.decision !== "Approuvé" ? (
              <p>Un avis approuvé sur la version actuelle est requis.</p>
            ) : (
              <>
                <blockquote>{current.formulation}</blockquote>
                <p>
                  {current.medecin} · {current.reference} · {current.passage}
                </p>
                <p className="warning">
                  Réservé au responsable de diffusion distinct du médecin. Vérifiez l’attestation signée
                  hors application.
                </p>
                {!d.published && !available(d) ? (
                  <p role="alert">Publication bloquée. Source manquante.</p>
                ) : (
                  <Submit
                    label={action}
                    action={async (data) => {
                      if (
                        !data.confirmed ||
                        data.operator.trim().length < 3 ||
                        data.reference.trim().length < 8 ||
                        !data.password
                      )
                        throw Error("Demande incomplète.")
                      await api(path, "POST", {
                        ...data,
                        action,
                        version: d.hash,
                        seq: d.seq,
                        rev: d.rev ?? 0,
                      })
                      return id + (d.published ? " · Retrait enregistré." : " · Publication enregistrée.")
                    }}
                  >
                    <label>
                      Responsable de diffusion
                      <input name="operator" minLength={3} maxLength={120} required />
                    </label>
                    <label>
                      Référence de l’attestation ou motif du retrait
                      <input name="reference" minLength={8} maxLength={350} required />
                    </label>
                    <label>
                      Mot de passe de publication
                      <input type="password" autoComplete="off" required name="password" />
                    </label>
                    <Confirm>Je confirme la vérification et cette opération.</Confirm>
                  </Submit>
                )}
              </>
            )}
          </>
        )}
      </Data>
    </details>
  )
}

function Context({ note, id }) {
  const linked = note.id !== id
  return (
    <article className="context">
      <h3>
        {note.id} · {linked ? "Complément documentaire" : "Analyse du contexte"}
      </h3>
      {!note.passages.length ? (
        <p role="alert">
          Preuve retirée ou version modifiée. Rechargez le registre et revoyez la source.
        </p>
      ) : (
        <>
          {linked ? (
            <>
              <p className="notice">
                Complément consultatif. L’avis ci-dessous concerne le dossier principal et ses
                justificatifs d’origine.
              </p>
              <b>{note.statement}</b>
              <p>{note.scope}</p>
              <p>{note.question}</p>
            </>
          ) : (
            <p className="warning">
              Revue documentaire uniquement. Aucun avis ici ne peut publier une relation ou modifier une
              alerte.
            </p>
          )}
          {note.legacy && <small>Rapprochements sans transfert de décision · {note.legacy}</small>}
          <blockquote>{note.quote}</blockquote>
          {note.passages.map((p, i) => (
            <details key={p.id}>
              <summary>
                {i ? "À comparer" : "Source principale"} · {p.doc} · {p.year}
              </summary>
              <small>{p.section}</small>
              <pre>{p.text}</pre>
              <Link href={p.url}>Ouvrir la source · {p.doc}</Link>
            </details>
          ))}
          {note.extra_url && <Link href={note.extra_url}>Vérification externe · {note.id}</Link>}
        </>
      )}
    </article>
  )
}
function Originals({ d }) {
  const neighbors = d.originals.filter((x) => !d.members.includes(x.id))
  return (
    <details open={d.category === "Correction"}>
      <summary>
        Formulations initiales ({d.members.length}) · Variantes ({d.variants.length}) · Liens voisins (
        {d.related.length})
      </summary>
      {d.originals
        .filter((x) => d.members.includes(x.id))
        .map((x) => (
          <article key={x.id}>
            <b>
              {x.id} · {x.subject} → {x.relation} {x.direction} → {x.target}
            </b>
            <p>{x.reason}</p>
            {x.quote && <blockquote>{x.quote}</blockquote>}
            <small>
              Passage initial · {x.original_source} / Passage à examiner · {x.source}
            </small>
          </article>
        ))}
      {!!neighbors.length && (
        <>
          <p className="warning">Ces liens restent bloqués. Aucun avis ne leur est transféré.</p>
          <Table
            rows={neighbors.map((x) => ({
              ...x,
              rôle: d.variants.includes(x.id) ? "Variante" : "Voisin",
            }))}
          />
        </>
      )}
    </details>
  )
}
export function Case({ id, d }) {
  const { reviewOnly } = useSession()
  const [term, search] = useState(""),
    [source, choose] = useState("")
  const options = d.passages.filter((p) => fold([p.id, p.text, p.section].join(" ")).includes(fold(term)))
  const passage = options.find((p) => p.id === source) || options[0]
  return (
    <section className="panel">
      <div className="row">
        <h2>
          {id} · {d.category}
        </h2>
        <span className="tag">
          {d.state} · {d.priority} · Révision {d.seq}
        </span>
      </div>
      <small>
        {d.sl} → {d.tl}
      </small>
      {d.extraction_ref && (
        <>
          <p>
            {d.extraction_ref} · {d.extraction_location}
          </p>
          <Link href={d.extraction_url}>Consulter la référence de la réextraction</Link>
        </>
      )}
      {["Urgence", "Acidocétose"].includes(d.category) && (
        <p className="warning">
          Dossier de sécurité. Contrôlez les conditions cumulatives, les unités et les critères de
          déclenchement. Aucun changement automatique.
        </p>
      )}
      <h3>{d.statement}</h3>
      <p className="notice">{d.scope}</p>
      <p>{d.question}</p>
      {d.context_note && <Context note={d.context_note} id={id} />}
      {!!d.originals.length && <Originals d={d} />}
      {!!d.previous?.length && (
        <>
          <p className="warning">Anciennes décisions à rapprocher avant de rendre un nouvel avis.</p>
          <Table rows={d.previous} />
        </>
      )}
      <details>
        <summary>Historique du dossier ({d.history.length})</summary>
        <Table rows={d.history} />
      </details>
      {!reviewOnly && ["Relation", "Correction", "Extraction"].includes(d.category) && (
        <Release id={id} d={d} />
      )}
      {!available(d) ? (
        <p role="alert">Source absente ou retirée. Avis bloqué.</p>
      ) : (
        <div className="split">
          <article>
            <h3>
              <BookOpenCheck /> Justificatifs
            </h3>
            <label>
              Filtrer les passages
              <input
                value={term}
                type="search"
                placeholder="Terme ou section"
                onChange={(e) => search(e.target.value)}
              />
            </label>
            {!passage ? (
              <p>Aucun passage correspondant.</p>
            ) : (
              <>
                <Select
                  label="Passage examiné"
                  options={options.map((p) => p.id)}
                  value={passage.id}
                  onChange={(e) => choose(e.target.value)}
                />
                <small>
                  {passage.doc} · {passage.section}
                </small>
                <Link href={passage.url}>Consulter le document complet</Link>
                <pre key={passage.id} tabIndex={0}>
                  {passage.text}
                </pre>
              </>
            )}
          </article>
          {passage && <Decision d={d} id={id} key={passage.id} source={passage.id} />}
        </div>
      )}
    </section>
  )
}
