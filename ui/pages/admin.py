"""DiaGuide administration (RG 34-36): service status, models, documents, graph relation validation."""
import os

import pandas as pd
import requests
import streamlit as st

API = os.environ.get("DIAGUIDE_API_URL", "http://localhost:8000")
st.set_page_config(page_title="DiaGuide – Admin", page_icon="🔐", layout="wide")
ss = st.session_state

if not ss.get("admin_token"):
    st.title("🔐 Administration")
    with st.form("login"):
        pw = st.text_input("Mot de passe administrateur", type="password")
        if st.form_submit_button("Se connecter"):
            try:
                r = requests.post(f"{API}/admin/login", json={"password": pw}, timeout=10)
            except requests.RequestException:
                st.error("Service indisponible.")
                st.stop()
            if r.ok:
                ss.admin_token = r.json()["token"]
                st.rerun()
            st.error("Mot de passe incorrect.")
    st.stop()

H = {"Authorization": f"Bearer {ss.admin_token}"}


def api(method, path, **kw):
    try:
        r = requests.request(method, f"{API}{path}", headers=H, timeout=60, **kw)
    except requests.RequestException:
        st.error("Service indisponible.")
        st.stop()
    if r.status_code == 401:
        ss.admin_token = None
        st.rerun()
    if r.status_code==409:
        st.warning(r.json().get("detail","Dossier modifié. Actualiser avant de poursuivre."))
        if st.button("Actualiser le dossier"):
            st.rerun()
        st.stop()
    if not r.ok:
        st.error(f"Opération impossible ({r.status_code}). Vérifiez les services et les données.")
        st.stop()
    return r.json()


st.title("Administration DiaGuide")
if st.sidebar.button("Se déconnecter"):
    api("POST","/admin/logout")
    ss.admin_token = None
    st.rerun()

tab_status, tab_models, tab_docs, tab_graph, tab_conflicts = st.tabs(["État des services", "Modèles", "Documents", "Validation médicale", "Conflits de recommandations"])

with tab_status:
    s = api("GET", "/admin/status")
    cols = st.columns(5)
    for col, name in zip(cols, ["ollama", "neo4j", "turbovec", "stt", "tts"]):
        col.metric(name.upper(), "✅" if s[name]["ok"] else "❌")
    st.json(s, expanded=False)
    fb = api("GET", "/admin/feedback")
    st.metric("Réponses jugées utiles", f"{fb['useful']} / {fb['total']}")

with tab_models:
    models = s["ollama"].get("models", [])
    with st.form("models"):
        llm_m = st.selectbox("Modèle de génération (LLM)", models, index=models.index(s["llm_model"]) if s["llm_model"] in models else 0)
        emb_m = st.selectbox("Modèle d'embeddings", models, index=next((i for i, m in enumerate(models) if m.startswith(s["embed_model"])), 0))
        st.caption("Changer le modèle d'embeddings reconstruit tout l'index TurboVec (RG 36), ce qui prend environ 40 minutes sur CPU.")
        if st.form_submit_button("Enregistrer", disabled=not models):
            r = api("POST", "/admin/models", json={"llm_model": llm_m, "embed_model": emb_m.removesuffix(":latest")})
            st.success("Réindexation lancée." if r["reindexing"] else "Enregistré.")
    if s.get("maintenance",{}).get("status") == "failed":
        st.error("La reconstruction a échoué. Vérifiez les journaux du service API.")
    if st.button("Recharger les index"):
        api("POST", "/admin/reload")
        st.success("Index rechargés.")

with tab_docs:
    docs = api("GET", "/admin/documents")
    st.dataframe(pd.DataFrame(docs), width="stretch", hide_index=True)
    st.caption("Les nouveaux textes restent en attente de vérification avant indexation. Consultez docs/EXPLOITATION.md.")
    upload = st.file_uploader("Document à vérifier · 2 Mo maximum", type=["md","txt"])
    if upload is not None and st.button("Déposer pour vérification"):
        result = api("POST","/admin/submissions",files={"document": (upload.name, upload.getvalue())})
        st.success("En attente de vérification · " + result["sha256"])
    with st.form("delete"):
        doc = st.selectbox("Supprimer un document (TurboVec + Neo4j, RG 28)", [d["doc_id"] for d in docs])
        ok = st.checkbox("Je confirme la suppression")
        if st.form_submit_button("Supprimer") and ok:
            r = api("DELETE", f"/admin/documents/{doc}")
            st.success(f"{r['removed_chunks']} passages supprimés.")

def medical_dashboard():
    import math
    import unicodedata

    def fold(value):
        return "".join(c for c in unicodedata.normalize("NFD", value.casefold()) if not unicodedata.combining(c))

    def export_csv(entries):
        def safe(value):
            return "'" + value if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")) else value
        frame=pd.DataFrame([{k:safe(v) for k,v in e.items()} for e in entries])
        return frame.to_csv(index=False,sep=";").encode("utf-8-sig")

    st.subheader("Validation médicale")
    st.caption("Les avis sont conservés dans Neo4j. Une approbation ici ne publie aucune réponse et ne modifie aucune alerte.")
    if ss.pop("review_saved",False):
        st.success("Avis enregistré dans l’historique du dossier.")
    rows=api("GET","/admin/medical")
    if not rows:
        st.info("Aucun dossier chargé. Relancer l’import du graphe.")
        return
    states=["En attente","À préciser","Approuvé","Rejeté"]
    counts={s:sum(x["state"]==s for x in rows) for s in states}
    cols=st.columns(5)
    for col,label,value in zip(cols,["Dossiers","En attente","À préciser","Approuvés","Rejetés"],[len(rows),*counts.values()]):
        col.metric(label,value,border=True)
    done=counts["Approuvé"]+counts["Rejeté"]
    st.progress(done/len(rows),text=f"{done} décisions finales sur {len(rows)} dossiers")
    a,b,c=st.columns([3,2,2])
    q=fold(a.text_input("Rechercher",placeholder="DG-0016, insuline, NIDDK…"))
    state=b.selectbox("État de la revue",["Tous les états","À traiter"]+states)
    category=c.selectbox("Catégorie",["Toutes"]+sorted({x["category"] for x in rows}))
    a,b,c=st.columns([2,3,2])
    priority=a.selectbox("Priorité",["Toutes","P1","P2"],help="Priorité de lecture, sans valeur de triage.")
    predicate=b.selectbox("Relation",["Toutes"]+sorted({x["predicate"] for x in rows}))
    per=c.selectbox("Dossiers par page",[10,20,50])
    results=[x for x in rows if
             (not q or q in fold(" ".join([x["id"],x["statement"],x["search"],x["predicate"]]))) and
             (state=="Tous les états" or state==x["state"] or (state=="À traiter" and x["state"] in states[:2])) and
             (category=="Toutes" or category==x["category"]) and
             (priority=="Toutes" or priority==x["priority"]) and
             (predicate=="Toutes" or predicate==x["predicate"])]
    with st.expander("Registre et export des avis"):
        events=api("GET","/admin/medical-history")
        if events:
            st.dataframe(events,hide_index=True,width="stretch")
            st.download_button("Télécharger les avis",export_csv(events),"avis_diaguide.csv","text/csv")
        else:
            st.caption("Aucun avis enregistré.")
        if results:
            st.download_button("Télécharger la sélection",export_csv(results),"dossiers_diaguide.csv","text/csv")
    if not results:
        st.info("Aucun dossier pour ces filtres.")
        return
    n=math.ceil(len(results)/per)
    pager=st.columns([2,5])
    page=pager[0].selectbox(f"Page sur {n}",range(1,n+1))
    part=results[(page-1)*per:page*per]
    keys={x["id"]:x for x in part}
    case=pager[1].selectbox(f"Ouvrir un dossier · {len(results)} résultats",list(keys),
                            format_func=lambda k:f"{k} · {keys[k]['statement']}")
    st.dataframe([{"Dossier":x["id"],"Priorité":x["priority"],"État":x["state"],
                   "Catégorie":x["category"],"Proposition":x["statement"],"Sources":"OK" if x["available"] else "À revoir"}
                  for x in part],hide_index=True,width="stretch")
    d=api("GET","/admin/medical/"+case)
    uid=f"{case}-{d['hash']}-{d['seq']}"
    st.divider()
    st.subheader(f"{case} · {d['category']}")
    st.caption(f"{d['state']}   ·   {d['priority']}   ·   Révision {d['seq']}   ·   {d['sl']} → {d['tl']}")
    if d["category"] in ("Urgence","Acidocétose"):
        st.warning("Dossier de sécurité. Contrôler les conditions cumulatives, unités et critères de déclenchement. Aucun changement automatique.")
    st.text(d["statement"])
    st.info(d["scope"])
    st.caption(d["question"])
    if d["originals"]:
        with st.expander(f"Formulations initiales ({len(d['members'])}) · variantes ({len(d['variants'])}) · liens voisins ({len(d['related'])})",expanded=d["category"]=="Correction"):
            for item in d["originals"]:
                key=item["id"]
                if key in d["members"]:
                    st.text(f"{key}   {item['subject']} → {item['relation']} {item['direction']} → {item['target']}")
                    st.caption(item["reason"])
                    if item["quote"]:
                        st.text("Repère · "+item["quote"])
                    st.caption("Passage initial · "+item["original_source"]+"   /   Passage à examiner · "+item["source"])
            neighbors=[x for x in d["originals"] if x["id"] not in d["members"]]
            if neighbors:
                st.caption("Ces liens restent bloqués. Aucun avis ne leur est transféré.")
                st.dataframe([{"ID":x["id"],"Rôle":"Variante" if x["id"] in d["variants"] else "Voisin",
                               "Sujet":x["subject"],"Relation":x["relation"],"Cible":x["target"],"Source":x["source"]}
                              for x in neighbors],hide_index=True,width="stretch")
    if d.get("previous"):
        st.warning("Anciennes décisions à rapprocher avant de rendre un nouvel avis.")
        st.dataframe(d["previous"],hide_index=True,width="stretch")
    events=d["history"]
    with st.expander(f"Historique du dossier ({len(events)})"):
        if events:
            st.dataframe(events,hide_index=True,width="stretch")
        else:
            st.caption("Premier examen.")
    opts={p["id"]:p for p in d["passages"]}
    if not opts or len(opts)!=len(d["sources"]):
        st.error("Source absente ou retirée. Avis bloqué.")
        return
    left,right=st.columns([1,1],gap="large")
    with left:
        st.markdown("#### Justificatifs")
        search=fold(st.text_input("Filtrer les passages",key="find"+uid,placeholder="Terme ou section"))
        available=[k for k,p in opts.items() if search in fold(k+" "+p["text"]+" "+p["section"])]
        if not available:
            st.info("Aucun passage correspondant.")
            return
        source=st.selectbox("Passage examiné",available,key="pass"+uid)
        passage=opts[source]
        st.caption(passage["doc"]+" · "+passage["section"])
        if passage["url"].startswith(("https://","http://")):
            st.link_button("Consulter le document complet",passage["url"])
        with st.container(height=420,border=True):
            st.text(passage["text"])
    with right:
        st.markdown("#### Avis du médecin")
        latest=next((a for a in events if a["version"]==d["hash"] and a["numero"]==d["seq"]),None)
        default=latest["formulation"] if latest and latest["decision"]!="Rejeté" else d["statement"]
        st.caption("Pour modifier un texte, enregistrer d’abord « À préciser », puis relire la nouvelle formulation.")
        with st.form("decision"+uid+source):
            name=st.text_input("Nom du médecin",max_chars=120)
            qual=st.text_input("Qualification / spécialité",max_chars=160)
            wording=st.text_area("Formulation examinée",default,max_chars=1800)
            ref=st.text_input("Édition et page ou section",max_chars=350)
            reason=st.text_area("Justification et conditions cliniques",max_chars=2000)
            vote=st.selectbox("Décision",["À préciser","Approuvé","Rejeté"])
            ok=st.checkbox("Je confirme être le médecin responsable et avoir examiné les sources et les limites.")
            if st.form_submit_button("Enregistrer l’avis",type="primary"):
                if not ok or min(map(lambda v:len(v.strip()),[name,qual,ref]))<3 or len(reason.strip())<8 or len(wording.strip())<5:
                    st.error("Compléter tous les champs, justifier l’avis et confirmer la revue.")
                elif vote=="Approuvé" and wording.strip()!=default.strip() and wording.strip()!=d["statement"].strip():
                    st.error("Enregistrez d’abord les changements avec « À préciser ».")
                else:
                    api("POST","/admin/medical/"+case,json=dict(name=name,qualification=qual,statement=wording,
                        reason=reason,reference=ref,state=vote,source=source,version=d["hash"],seq=d["seq"],confirmed=ok))
                    ss.review_saved=True
                    st.rerun()


with tab_graph:
    medical_dashboard()
    with st.expander("Inventaire technique du graphe"):
        stats=api("GET","/admin/graph-stats")
        st.dataframe(pd.DataFrame(stats.get("review", [])),hide_index=True,width="stretch")
        st.json(stats.get("relations", {}),expanded=False)



def conflict_dashboard():
    st.subheader("Conflits de recommandations")
    st.caption("Comparaisons proposées pour relecture. Un écart peut dépendre de la population, du geste ou de la date du guide.")
    if ss.pop("conflict_saved",False):
        st.success("Avis enregistré dans l’historique médical. Aucune modification des réponses du chatbot.")
    rows=api("GET","/admin/conflicts")
    if not rows:
        st.info("Aucune paire de sources active à examiner.")
        return
    counts=st.columns(4)
    counts[0].metric("Comparaisons",len(rows))
    counts[1].metric("En attente",sum(x["state"]=="En attente" for x in rows))
    counts[2].metric("À préciser",sum(x["state"]=="À préciser" for x in rows))
    counts[3].metric("Conflits confirmés",sum(x["state"]=="Conflit confirmé" for x in rows))
    filters=st.columns(3)
    result=rows
    for col,field,label in zip(filters,["category","flag","state"],["Domaine","Signal détecté","Avis médical"]):
        value=col.selectbox(label,["Tous"]+sorted({x[field] for x in rows}),key="cf_"+field)
        if value!="Tous":
            result=[x for x in result if x[field]==value]
    text=st.text_input("Chercher un médicament, une complication ou un organisme",key="cf_text").strip().casefold()
    opts={x["id"]:x for x in result if text in " ".join([x["title"],x["publishers"],x["id"]]).casefold()}
    if not opts:
        st.info("Aucune comparaison pour ces filtres.")
        return
    cid=st.selectbox(f"Comparaisons disponibles ({len(opts)})",list(opts),
        format_func=lambda k:opts[k]["title"]+" · "+opts[k]["publishers"]+" · "+opts[k]["state"],key="cf_select")
    item=api("GET","/admin/conflicts/"+cid)
    st.caption(cid+" · "+item["flag"])
    st.info(item["question"])
    for col,src in zip(st.columns(2),item["sources"]):
        with col:
            st.markdown(f"#### {src['org']} · {src['year']}")
            st.write(src["title"])
            st.caption(src["scope"])
            with st.container(height=205,border=True):
                st.text(src["quote"].replace("<br>"," ").replace("<sup>","").replace("</sup>",""))
            if src["url"].startswith(("https://","http://")):
                st.link_button("Document original · "+src["org"],src["url"])
            with st.expander("Passage complet · "+src["org"]):
                st.caption(src["id"]+" · "+src["section"])
                st.text(src["text"])
    events=item["history"]
    if events:
        st.write("Dernier avis médical — "+events[0]["decision"])
        with st.expander(f"Historique des avis ({len(events)})"):
            for event in events:
                st.text(event["date"]+" · "+event["medecin"]+" · "+event["qualification"])
                st.text(event["decision"]+" — "+event["justification"])
                st.text(event["reference"])
                st.divider()
    st.caption("La décision reste dans le registre médical. Elle ne publie aucune consigne et ne modifie aucun traitement.")
    uid="cf_"+item["version"]+str(item["seq"])
    with st.form(uid):
        left,right=st.columns(2)
        name=left.text_input("Médecin responsable",max_chars=120,key=uid+"name")
        qualification=right.text_input("Spécialité ou qualification",max_chars=160,key=uid+"qual")
        state=st.selectbox("Conclusion clinique",["À préciser","Conflit confirmé","Contextes distincts","Compatibles","Faux positif"],key=uid+"state")
        reason=st.text_area("Justification, population et exceptions",max_chars=2000,key=uid+"reason")
        ref=st.text_input("Références vérifiées, pages ou sections",max_chars=500,key=uid+"ref")
        confirmed=st.checkbox("Je confirme être médecin et avoir vérifié les deux publications.",key=uid+"confirm")
        if st.form_submit_button("Consigner la décision",type="primary"):
            if not confirmed or min(len(x.strip()) for x in (name,qualification,ref))<3 or len(reason.strip())<8:
                st.error("Complétez les champs et confirmez la vérification médicale.")
            else:
                api("POST","/admin/conflicts/"+cid,json=dict(version=item["version"],seq=item["seq"],
                    name=name,qualification=qualification,state=state,reason=reason,reference=ref,confirmed=True))
                ss.conflict_saved=True
                st.rerun()


with tab_conflicts:
    conflict_dashboard()
