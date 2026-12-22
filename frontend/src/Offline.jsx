import React, { useState, useEffect } from "react"
let prompt
window.addEventListener("beforeinstallprompt", (e) => {
  prompt = e
  window.dispatchEvent(new Event("installready"))
})
if (import.meta.env.PROD && "serviceWorker" in navigator)
  navigator.serviceWorker.register("/sw.js").catch(() => {})
export function useConnection(configure) {
  const [offline, set] = useState(false)
  useEffect(() => {
    let live = true
    async function check() {
      try {
        const response = await fetch("/api/chat-config", { cache: "no-store" })
        const config = response.ok ? await response.json() : null
        if (live) {
          if (config) configure(config)
          set(!config)
        }
      } catch {
        if (live) set(true)
      }
    }
    check()
    window.addEventListener("online", check)
    window.addEventListener("offline", check)
    const timer = offline ? setInterval(check, 10000) : null
    return () => {
      live = false
      clearInterval(timer)
      window.removeEventListener("online", check)
      window.removeEventListener("offline", check)
    }
  }, [offline])
  return offline
}
export function Install({ fr }) {
  const [available, set] = useState(!!prompt)
  useEffect(() => {
    const ready = () => set(true)
    window.addEventListener("installready", ready)
    return () => window.removeEventListener("installready", ready)
  }, [])
  return (
    <>
      <h3>{fr ? "Application et confidentialité" : "App and privacy"}</h3>
      <p>
        {fr
          ? "Seules les discussions sauvegardées dans ce navigateur restent accessibles après fermeture. Évitez les appareils partagés. Les réponses et la voix nécessitent le serveur local."
          : "Only chats saved in this browser remain after closing. Avoid shared devices. Replies and voice need the local server."}
      </p>
      {available ? (
        <button
          className="primary"
          onClick={() => {
            prompt?.prompt()
            prompt = null
            set(false)
          }}
        >
          {fr ? "Installer DiaGuide" : "Install DiaGuide"}
        </button>
      ) : (
        <p>
          {fr
            ? "Si disponible, utilisez « Ajouter à l’écran d’accueil » dans votre navigateur."
            : "If available, choose Add to Home Screen in your browser."}
        </p>
      )}
    </>
  )
}
