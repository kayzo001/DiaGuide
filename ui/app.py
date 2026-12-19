"""DiaGuide chat UI (Module 6). Run: streamlit run ui/app.py   (needs the API on DIAGUIDE_API_URL)"""
import os
from datetime import datetime

import requests
import streamlit as st

HISTORY_TURNS = max(1, min(24, int(os.getenv("HISTORY_TURNS") or "24")))

API = os.environ.get("DIAGUIDE_API_URL", "http://localhost:8000")

UI = {
    "fr": {"title": "DiaGuide", "sub": "Informations sur le diabète à partir de documents officiels (OMS, ADA, HAS, FID, NIDDK, Ministère de la Santé – Maroc).",
           "disclaimer": "⚕️ DiaGuide ne remplace pas un médecin. En cas d'urgence : 141 (SAMU) ou 15 (Protection civile).",
           "ask": "Posez votre question sur le diabète…", "new": "Nouvelle conversation", "export": "Exporter la conversation",
           "voice": "Question vocale (60 s max)", "edit": "Vérifiez ou corrigez le texte avant d'envoyer :", "send": "Envoyer",
           "repeat": "Je n'ai pas bien compris l'enregistrement. Répétez ou tapez votre question.",
           "sources": "Sources", "listen": "🔊 Écouter", "useful": "Cette réponse vous a-t-elle été utile ?",
           "thanks": "Merci pour votre retour.", "error": "Le service DiaGuide ne répond pas. Réessayez dans un instant.",
           "facts": "Relations du graphe utilisées", "lang": "Langue de l'interface", "thinking": "Recherche dans les documents…"},
    "en": {"title": "DiaGuide", "sub": "Diabetes information from official documents (WHO, ADA, HAS, IDF, NIDDK, Moroccan Ministry of Health).",
           "disclaimer": "⚕️ DiaGuide does not replace a doctor. Emergency in Morocco: 141 (SAMU) or 15 (Civil Protection).",
           "ask": "Ask your question about diabetes…", "new": "New conversation", "export": "Export the conversation",
           "voice": "Voice question (60 s max)", "edit": "Check or correct the text before sending:", "send": "Send",
           "repeat": "I could not understand the recording. Please repeat or type your question.",
           "sources": "Sources", "listen": "🔊 Listen", "useful": "Was this answer useful?",
           "thanks": "Thank you for your feedback.", "error": "The DiaGuide service is not responding. Please try again shortly.",
           "facts": "Graph relations used", "lang": "Interface language", "thinking": "Searching the documents…"},
}

st.set_page_config(page_title="DiaGuide", page_icon="⚕️", layout="centered")
ss = st.session_state
ss.setdefault("messages", [])  # RG 06: kept only in this browser session
ss.setdefault("ui_lang", "fr")
ss.setdefault("transcript", None)
ss.setdefault("voice_alert", None)
ss.setdefault("confirm_numbers", False)

with st.sidebar:
    ss.ui_lang = st.radio(UI["fr"]["lang"] + " / " + UI["en"]["lang"], ["fr", "en"], index=["fr", "en"].index(ss.ui_lang), horizontal=True)
    T = UI[ss.ui_lang]
    if st.button(T["new"], width="stretch"):
        ss.messages, ss.transcript, ss.voice_alert = [], None, None
        ss.mic_id = ss.get("mic_id",0) + 1
        ss.last_audio = None
        st.rerun()
    export = "\n\n".join(
        f"{'Vous' if m['role'] == 'user' else 'DiaGuide'} : {m['content']}"
        + ("\n" + m["alert"] if m.get("alert") else "")
        + "".join(f"\n  [{s['n']}] {s['organisme']} ({s['annee']}) – {s['titre']} – {s['url']}" for s in m.get("sources", []))
        for m in ss.messages)
    st.download_button(T["export"], data=f"DiaGuide – {datetime.now():%Y-%m-%d %H:%M}\n{T['disclaimer']}\n\n{export}",
                       file_name="diaguide_conversation.txt", disabled=not ss.messages, width="stretch")
    audio = st.audio_input(T["voice"],key=f"mic{ss.get('mic_id',0)}")

T = UI[ss.ui_lang]
st.title(T["title"])
st.caption(T["sub"])
st.info("Prototype universitaire · Validation médicale en attente" if ss.ui_lang == "fr" else "Academic prototype · Medical review pending")
st.warning(T["disclaimer"])  # RG 04: permanent


def render_answer(m: dict, idx: int):
    if m.get("alert"):
        st.error(m["alert"])  # RG 11: alert shown first
    if m.get("graph_status") == "unavailable":
        st.warning("Graphe indisponible · Recherche limitée" if ss.ui_lang == "fr" else "Graph unavailable · Limited retrieval")
    if m.get("comparison")=="possible_conflict":
        st.warning("Divergence possible · Validation médicale nécessaire" if ss.ui_lang=="fr" else "Possible conflict · Clinical review required")
    elif m.get("comparison"):
        st.caption("Comparaison des sources · Consultez les extraits originaux" if ss.ui_lang=="fr" else "Source comparison · Check the original excerpts")
    st.write(m["content"])
    if m.get("sources"):
        st.markdown(f"**{T['sources']}**")
        for s in m["sources"]:
            with st.expander(f"[{s['n']}] {s['organisme']} ({s['annee']}) – {s['titre']}"):
                st.markdown(f"> {s['extrait']}")
                st.caption(s["section"])
                st.link_button("↗ " + s["url"][:60], s["url"])
    if m.get("facts"):
        with st.expander(T["facts"]):
            st.markdown("\n".join(f"- {f}" for f in m["facts"]))
    c1, c2 = st.columns([1, 3])
    if c1.button(T["listen"], key=f"tts{idx}"):
        try:
            r = requests.post(f"{API}/tts", json={"text": ((m.get("alert") or "") + " " + m["content"]).strip()[:5000], "lang": m.get("lang", ss.ui_lang)}, timeout=120)
            r.raise_for_status()
        except requests.RequestException:
            st.error(T["error"])
        else:
            st.audio(r.content, format="audio/wav", autoplay=True)  # RG 23: sources are not read
    with c2:
        fb = st.feedback("thumbs", key=f"fb{idx}")
        if fb is not None and not m.get("rated"):
            try:
                requests.post(f"{API}/feedback", json={"useful": fb == 1, "status": m.get("status", "")}, timeout=10)
                m["rated"] = True
                st.caption(T["thanks"])
            except requests.RequestException:
                st.error(T["error"])


for i, m in enumerate(ss.messages):
    with st.chat_message(m["role"]):
        if m["role"] == "assistant":
            render_answer(m, i)
        else:
            st.text(m["content"])

# ----- voice: transcript is shown and editable before sending (RG 24) -----
if audio is not None and ss.get("last_audio") != audio.file_id:
    ss.last_audio = audio.file_id
    ss.transcript, ss.voice_alert = None, None
    try:
        r = requests.post(f"{API}/stt", files={"audio": ("q.wav", audio.getvalue(), "audio/wav")}, timeout=300)
        if r.status_code == 413:
            st.error("> 60 s")
        else:
            r.raise_for_status()
            d = r.json()
            ss.voice_alert = d.get("alert")
            ss.confirm_numbers = d.get("uncertain_reading", True)
            ss.transcript = None if d["low_confidence"] else d["text"]
            if d["low_confidence"]:
                st.info(T["repeat"])
    except requests.RequestException:
        st.error(T["error"])

question = None
if ss.voice_alert:
    st.error(ss.voice_alert)
if ss.transcript is not None:
    if ss.confirm_numbers:
        st.warning("Vérifiez les valeurs, les décimales et les unités avant envoi." if ss.ui_lang == "fr"
                   else "Check the numbers, decimal points and units before sending.")
    with st.form("voice_" + str(ss.last_audio)):
        edited = st.text_area(T["edit"], ss.transcript, max_chars=1000)
        confirmed = not ss.confirm_numbers or st.checkbox("Valeurs et unités vérifiées" if ss.ui_lang == "fr" else "I checked the numbers and units")
        if st.form_submit_button(T["send"]):
            if confirmed and edited.strip():
                question, ss.transcript = edited, None
            else:
                st.info("Vérifiez la transcription." if ss.ui_lang == "fr" else "Please check the transcript.")

typed = st.chat_input(T["ask"], max_chars=1000)  # RG 05
question = question or typed

if question:
    history = [{"role": m["role"], "content": m["content"][:1000]} for m in ss.messages[-2 * HISTORY_TURNS:]]
    ss.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.text(question)
    with st.chat_message("assistant"), st.spinner(T["thinking"]):
        try:
            r = requests.post(f"{API}/chat", json={"question": question, "history": history, "voice_warning": bool(ss.voice_alert and not typed)}, timeout=600)
            r.raise_for_status()
            d = r.json()
            preliminary = ss.voice_alert if not typed else None
            if preliminary:
                ss.voice_alert = None
            msg = {"role": "assistant", "content": d["answer"], "alert": d["alert"] or preliminary, "sources": d["sources"],
                   "comparison": d.get("comparison"), "graph_status": d.get("graph_status"), "facts": d["facts"], "lang": d["lang"], "status": d["status"]}
        except requests.RequestException:
            msg = {"role": "assistant", "content": T["error"], "alert": ss.voice_alert if not typed else None}
    ss.messages.append(msg)
    st.rerun()
