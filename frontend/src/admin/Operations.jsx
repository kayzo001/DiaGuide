import React, { useState } from "react"
import { Data, Metrics, Select, Table, Confirm, Submit, useSession } from "./common"
import { fields } from "./review"
function Models({ s }) {
  const { api } = useSession()
  const choices = s.ollama.models || []
  return (
    <section className="panel">
      <h2>Configuration locale</h2>
      <p>
        Génération · {s.llm_model} / Embeddings · {s.embed_model}
      </p>
      <p className="warning">
        Changer le modèle d’embeddings reconstruit tout l’index TurboVec. Prévoyez environ 40 minutes sur
        CPU.
      </p>
      <Submit
        disabled={!choices.length}
        label="Enregistrer"
        action={async (body) => {
          const result = await api("models", "POST", {
            ...body,
            embed_model: body.embed_model.replace(/:latest$/, ""),
          })
          return result.reindexing ? "Réindexation lancée." : "Modèles enregistrés."
        }}
      >
        {[
          ["llm_model", "Modèle de génération"],
          ["embed_model", "Modèle d’embeddings"],
        ].map(([k, label]) => (
          <Select
            key={k}
            name={k}
            options={choices}
            required
            empty="Sélectionner"
            label={label}
            defaultValue={choices.find((m) => m === s[k] || m === s[k] + ":latest") || ""}
          />
        ))}
      </Submit>
      {s.maintenance?.status === "failed" && (
        <p role="alert">La reconstruction a échoué. Vérifiez les journaux de l’API.</p>
      )}
      <p>Maintenance · {s.maintenance?.status || "—"}</p>
      <Submit
        label="Recharger les index"
        action={async () => {
          await api("reload", "POST")
          return "Index rechargés."
        }}
      />
    </section>
  )
}
export function Services({ models }) {
  return (
    <Data path="status">
      {(s) =>
        models ? (
          <Models s={s} />
        ) : (
          <>
            <Metrics
              entries={["ollama", "neo4j", "turbovec", "stt", "tts"].map((n) => [
                n.toUpperCase(),
                s[n]?.ok ? "Actif" : "Indisponible",
              ])}
            />
            <section className="panel">
              <Data path="feedback">
                {(f) => (
                  <h2>
                    Réponses jugées utiles · {f.useful} / {f.total}
                  </h2>
                )}
              </Data>
              <details>
                <summary>Diagnostic détaillé</summary>
                <pre>{JSON.stringify(s, null, 2)}</pre>
              </details>
            </section>
          </>
        )
      }
    </Data>
  )
}
function Editions({ rows }) {
  const [hidden, set] = useState([])
  return (
    <details>
      <summary>Veille documentaire et historique des éditions</summary>
      <p>
        Une date manquante ou une ancienneté de cinq ans déclenche une revue. Aucune exclusion
        automatique.
      </p>
      <div className="tabs">
        {fields(rows, "status").map((status) => (
          <label className="check" key={status}>
            <input
              type="checkbox"
              checked={!hidden.includes(status)}
              onChange={(e) =>
                set(e.target.checked ? hidden.filter((x) => x !== status) : [...hidden, status])
              }
            />
            {status}
          </label>
        ))}
      </div>
      <Table rows={rows.filter((r) => !hidden.includes(r.status))} />
    </details>
  )
}
export function Documents() {
  const { api } = useSession()
  return (
    <section className="panel">
      <Data path="editions">{(rows) => <Editions rows={rows} />}</Data>
      <Data path="documents">
        {(docs) => (
          <>
            <h2>Corpus actif · {docs.length} documents</h2>
            <Table rows={docs} />
            <div className="split">
              <article>
                <h3>Soumettre un document</h3>
                <p>Les textes restent en attente de vérification avant indexation.</p>
                <Submit
                  label="Déposer pour vérification"
                  action={async ({ document }) => {
                    if (!/\.(txt|md)$/i.test(document.name) || document.size > 2000000 || !document.size)
                      throw Error("Fichier .txt ou .md non vide, 2 Mo maximum.")
                    const data = new FormData()
                    data.append("document", document)
                    const result = await api("submissions", "POST", data)
                    return "En attente de vérification · " + result.sha256
                  }}
                >
                  <label>
                    Texte ou Markdown UTF-8 · 2 Mo maximum
                    <input required type="file" accept=".txt,.md" name="document" />
                  </label>
                </Submit>
              </article>
              <article>
                <h3>Retirer du corpus</h3>
                <p>La suppression concerne TurboVec et Neo4j.</p>
                <Removal docs={docs} />
              </article>
            </div>
          </>
        )}
      </Data>
    </section>
  )
}
function Removal({ docs }) {
  const [id, set] = useState(""),
    { api } = useSession()
  return (
    <Submit
      label="Supprimer"
      danger
      disabled={!id}
      action={async ({ confirmed }) => {
        if (!confirmed || !id) throw Error("Confirmez la suppression.")
        const r = await api("documents/" + encodeURIComponent(id), "DELETE")
        return r.removed_chunks + " passages supprimés."
      }}
    >
      <Select
        label="Document à supprimer"
        empty="Sélectionner"
        required
        value={id}
        onChange={(e) => set(e.target.value)}
        options={docs.map((d) => d.doc_id)}
      />
      {id && <Confirm key={id}>Je confirme la suppression de {id}.</Confirm>}
    </Submit>
  )
}
