export const fresh = () => ({
  id: crypto.randomUUID(),
  title: "",
  messages: [],
  saved: false,
  updated: Date.now(),
})
export const prefix = "diaguide.react.chat."
export function responseStyle(chat, fallback) {
  const valid = (value) => ["standard", "simple", "detailed"].includes(value)
  return valid(chat?.style) ? chat.style : valid(fallback) ? fallback : "standard"
}
export const fold = (text) => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().trim()
export function matches(chat, term) {
  const query = fold(term)
  return (
    !query ||
    fold(chat.title).includes(query) ||
    chat.messages.some((m) => fold(m.content).includes(query))
  )
}
export function readChats(storage) {
  const chats = []
  for (const key of Object.keys(storage)) {
    if (!key.startsWith(prefix)) continue
    try {
      const c = JSON.parse(storage.getItem(key))
      if (
        key !== prefix + c.id ||
        !/^[\da-f-]{36}$/.test(c.id) ||
        !c.saved ||
        typeof c.title !== "string" ||
        !Number.isFinite(c.updated) ||
        !Array.isArray(c.messages) ||
        !c.messages.length ||
        c.messages.length % 2
      )
        continue
      if (
        c.messages.every(
          (m, i) =>
            m.role === (i % 2 ? "assistant" : "user") &&
            typeof m.content === "string" &&
            (m.choices == null ||
              (Array.isArray(m.choices) &&
                m.choices.length <= 4 &&
                m.choices.every((v) => typeof v === "string" && v.length <= 60))) &&
            ["alert", "comparison", "status", "lang", "graph_status"].every(
              (k) => m[k] == null || typeof m[k] === "string",
            ) &&
            (!m.facts || (Array.isArray(m.facts) && m.facts.every((f) => typeof f === "string"))) &&
            (!m.sources ||
              (Array.isArray(m.sources) &&
                m.sources.every(
                  (s) =>
                    Number.isInteger(s.n) &&
                    Object.entries(s).every(
                      ([k, v]) =>
                        v == null ||
                        ["number", "string", "boolean"].includes(typeof v) ||
                        (["pages", "preview_pages"].includes(k) &&
                          Array.isArray(v) &&
                          v.every(Number.isInteger)),
                    ),
                ))),
        )
      )
        chats.push(
          c.folder == null
            ? c
            : { ...c, folder: typeof c.folder === "string" ? c.folder.slice(0, 48) : "" },
        )
    } catch {
      /* Leave damaged browser entries untouched. */
    }
  }
  return chats.sort((a, b) => b.updated - a.updated)
}
export function requestFor(chat, question, turns, redo, warning) {
  const prior = redo ? chat.messages.slice(0, -2) : chat.messages
  return {
    question,
    history: prior
      .slice(-turns * 2)
      .map(({ role, content }) => ({ role, content: content.slice(0, 1000) })),
    voice_warning: !!warning,
  }
}
export function append(chat, question, data, redo, warning) {
  const { answer, alert, comparison, graph_status, status, sources, lang, facts } = data
  if (typeof answer !== "string" || !answer) throw Error("Empty answer")
  return {
    ...chat,
    title: chat.title || question.replace(/\s+/g, " ").slice(0, 72),
    updated: Date.now(),
    messages: [
      ...(redo ? chat.messages.slice(0, -2) : chat.messages),
      { role: "user", content: question },
      {
        role: "assistant",
        content: answer,
        ...(data.status === "idk" &&
        data.categorie === "clarify" &&
        !alert &&
        !warning &&
        data.choices?.length
          ? { choices: data.choices }
          : {}),
        ...(data.style ? { style: responseStyle(data) } : {}),
        alert: alert || warning,
        comparison,
        graph_status,
        status,
        sources,
        lang,
        facts,
      },
    ],
  }
}
export function suggest(question, fr, answer = "", history = []) {
  const q = fold(question)
  const seen = new Set([q, ...history.filter((m) => m.role === "user").map((m) => fold(m.content))])
  const choices = /glycem|a1c|glucose/.test(q)
    ? [
        ["Que mesure l’HbA1c ?", "What does A1C measure?"],
        ["Quelle différence entre glycémie et HbA1c ?", "How do blood glucose and A1C differ?"],
        ["C’est quoi la glycémie à jeun ?", "What is fasting blood glucose?"],
      ]
    : /metform|insulin|medicament|medication|statine/.test(q)
      ? [
          ["À quoi ça sert ?", "What is it used for?"],
          ["Et les effets secondaires ?", "What are the side effects?"],
          ["C’est quoi l’hypoglycémie ?", "What is hypoglycemia?"],
        ]
      : [
          ["Quelles sont les complications du diabète ?", "What are the complications of diabetes?"],
          ["Comment le diabète affecte les yeux ?", "How does diabetes affect the eyes?"],
          [
            "Quelle différence entre le type 1 et le type 2 ?",
            "How do type 1 and type 2 diabetes differ?",
          ],
        ]
  const topics = [
    [
      /rein|renal|kidney/,
      ["Comment le diabète affecte les reins ?", "How does diabetes affect the kidneys?"],
    ],
    [
      /yeux|retin|vision|eye/,
      ["Comment le diabète affecte les yeux ?", "How does diabetes affect the eyes?"],
    ],
    [/a1c/, ["Que mesure l’HbA1c ?", "What does A1C measure?"]],
    [/insulin/, ["Quel est le rôle de l’insuline ?", "What is the role of insulin?"]],
    [
      /activite physique|exercise/,
      [
        "Quels sont les bienfaits de l’activité physique pour le diabète ?",
        "How does exercise help with diabetes?",
      ],
    ],
  ]
  for (const [pattern, pair] of topics.reverse())
    if (!pattern.test(q) && pattern.test(fold(answer))) choices.unshift(pair)
  if (/(?:dt|type ?)[12]/.test(q) && !/sympt|signes/.test(q))
    choices.unshift(["Et les symptômes ?", "What are its symptoms?"])
  return choices
    .map((p) => p[fr ? 0 : 1])
    .filter((x, i, all) => !seen.has(fold(x)) && all.indexOf(x) === i)
    .slice(0, 2)
}

export async function streamChat(payload, signal, stage) {
  const response = await fetch("/api/chat-stream", {
    method: "POST",
    signal,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  })
  if (!response.ok) throw Error("Chat unavailable")
  const reader = response.body.getReader(),
    decoder = new TextDecoder()
  let buffer = ""
  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) throw Error("Incomplete response")
      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split("\n")
      buffer = lines.pop()
      for (const line of lines) {
        const event = JSON.parse(line)
        if (event.result) return event.result
        if (event.stage) stage(event.stage)
      }
    }
  } finally {
    await reader.cancel().catch(() => {})
  }
}
export function url(s) {
  try {
    const u = new URL(s.link || s.url)
    return ["https:", "http:"].includes(u.protocol) ? u.href : ""
  } catch {
    return ""
  }
}
export const citation = (s) =>
  "[" +
  s.n +
  "] " +
  s.organisme +
  " (" +
  s.annee +
  ") · " +
  s.titre +
  " " +
  (s.locator || s.section || "")
export function warnings(m, fr) {
  return [
    m.alert,
    m.comparison === "possible_conflict" &&
      (fr
        ? "Divergence possible · Validation médicale nécessaire"
        : "Possible conflict · Clinical review required"),
    m.graph_status === "unavailable" &&
      (fr ? "Graphe indisponible · Recherche limitée" : "Graph unavailable · Limited retrieval"),
  ].filter(Boolean)
}
export function safety(fr) {
  return fr
    ? "DiaGuide ne remplace pas un médecin. Urgence au Maroc : 141 (SAMU) ou 15 (Protection civile)."
    : "DiaGuide does not replace a doctor. Emergency in Morocco: 141 (SAMU) or 15 (Civil Protection)."
}
export function plain(m, fr) {
  return [
    ...warnings(m, fr),
    m.content,
    ...(m.sources || []).map((s) => citation(s) + " " + url(s)),
    safety(fr),
  ].join("\n\n")
}
export async function post(path, body, timeout = 600000, signal) {
  const opts =
    body instanceof FormData
      ? { body }
      : { headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }
  const response = await fetch("/api/" + path, {
    method: "POST",
    ...opts,
    signal: signal || AbortSignal.timeout(timeout),
  })
  if (!response.ok) throw Error(String(response.status))
  return path === "tts" ? response.blob() : response.json()
}
