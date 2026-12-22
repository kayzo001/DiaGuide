import pdfMake from "pdfmake/build/pdfmake"
import fonts from "pdfmake/build/vfs_fonts"
import { warnings, citation, url, safety } from "./chat"
pdfMake.addVirtualFileSystem(fonts)
export function download(chat, fr) {
  const heading = { bold: true, color: "#00685e", fontSize: 13, margin: [0, 12, 0, 6] }
  const warning = { color: "#942d19", bold: true, margin: [0, 4, 0, 6] }
  const content = [
    { ...heading, text: "DiaGuide", fontSize: 24 },
    { ...heading, text: chat.title },
    {
      text: fr
        ? "Prototype universitaire · Validation médicale en attente"
        : "Academic prototype · Medical review pending",
    },
    { ...warning, text: safety(fr) },
  ]
  for (const m of chat.messages) {
    content.push(
      { ...heading, text: m.role === "user" ? (fr ? "Vous" : "You") : "DiaGuide" },
      ...warnings(m, fr).map((text) => ({ ...warning, text })),
      { text: m.content },
    )
    for (const s of m.sources || []) {
      content.push({ text: citation(s), fontSize: 10, margin: [0, 7, 0, 2], bold: true })
      if (url(s)) content.push({ text: url(s), link: url(s), color: "#00685e", fontSize: 9 })
    }
  }
  pdfMake
    .createPdf({
      content,
      defaultStyle: { fontSize: 11, lineHeight: 1.32, color: "#1c3436" },
      footer: (n, total) => ({
        text: "DiaGuide    ·    " + n + " / " + total,
        alignment: "center",
        fontSize: 9,
      }),
    })
    .download("DiaGuide.pdf")
}
