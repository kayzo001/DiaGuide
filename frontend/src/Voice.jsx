import React, { useRef, useEffect, useState } from "react"
import { Mic, Square, LoaderCircle } from "lucide-react"
import { Action, stopSpeech } from "./Answer"
import { post } from "./chat"

// Optional silence detection only stops capture. It never approves or sends a draft.
function monitor(stream, recorder, autoStop, setLevel) {
  if (!window.AudioContext) return () => {}
  let ctx, frame
  const close = () => {
    cancelAnimationFrame(frame)
    ctx?.close().catch(() => {})
  }
  try {
    ctx = new AudioContext()
    const meter = ctx.createAnalyser()
    meter.fftSize = 1024
    ctx.createMediaStreamSource(stream).connect(meter)
    const samples = new Float32Array(meter.fftSize)
    let last = 0,
      active = 0,
      previous = 0
    function update(now) {
      if (now - previous >= 80) {
        previous = now
        meter.getFloatTimeDomainData(samples)
        const rms = Math.sqrt(samples.reduce((sum, v) => sum + v * v, 0) / samples.length)
        setLevel(Math.min(1, rms * 9))
        if (rms > 0.018) {
          last = now
          active++
        }
        if (autoStop && active >= 4 && now - last > 2600 && recorder.state === "recording") {
          recorder.stop()
          return
        }
      }
      frame = requestAnimationFrame(update)
    }
    frame = requestAnimationFrame(update)
  } catch {
    close()
    return () => {}
  }
  return close
}

export default function Voice({
  state,
  setState,
  receive,
  disabled,
  fr,
  fail,
  autoStop = false,
  language = "auto",
}) {
  const [elapsed, tick] = useState(0),
    [level, setLevel] = useState(0)
  const release = useRef(),
    alive = useRef(true)
  const recorder = useRef(),
    timer = useRef()
  useEffect(() => {
    alive.current = true
    return () => {
      alive.current = false
      release.current?.()
      clearTimeout(timer.current)
      if (recorder.current) recorder.current.onstop = null
      recorder.current?.stream.getTracks().forEach((t) => t.stop())
    }
  }, [])
  useEffect(() => {
    if (state !== "recording") return
    const start = Date.now()
    const interval = setInterval(() => tick(Math.floor((Date.now() - start) / 1000)), 500)
    return () => clearInterval(interval)
  }, [state])
  async function record() {
    if (state === "recording") {
      if (recorder.current?.state === "recording") recorder.current.stop()
      return
    }
    let stream
    try {
      setState("waiting")
      stopSpeech()
      stream = await navigator.mediaDevices.getUserMedia({
        audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      })
      if (!alive.current) {
        stream.getTracks().forEach((t) => t.stop())
        return
      }
      const r = new MediaRecorder(stream),
        chunks = []
      recorder.current = r
      let failed = false
      r.onerror = () => {
        failed = true
      }
      r.ondataavailable = (e) => chunks.push(e.data)
      r.onstop = async () => {
        release.current?.()
        release.current = null
        clearTimeout(timer.current)
        stream.getTracks().forEach((t) => t.stop())
        setState("waiting")
        try {
          if (failed) throw Error("Recording interrupted")
          const data = new FormData()
          data.append("audio", new Blob(chunks, { type: r.mimeType }), "voice.webm")
          data.append("language", language)
          const result = await post("stt", data, 300000)
          if (alive.current) receive(result)
        } catch {
          fail(
            fr
              ? "Transcription impossible. Réessayez ou écrivez votre question."
              : "Could not transcribe. Please retry or type your question.",
          )
        } finally {
          setState("")
        }
      }
      r.start()
      tick(0)
      setLevel(0)
      release.current = monitor(stream, r, autoStop, setLevel)
      setState("recording")
      timer.current = setTimeout(() => {
        if (r.state === "recording") r.stop()
      }, 59000)
    } catch {
      stream?.getTracks().forEach((t) => t.stop())
      fail(
        fr
          ? "Microphone indisponible. Vérifiez les autorisations."
          : "Microphone unavailable. Check browser permissions.",
      )
      setState("")
    }
  }
  return (
    <>
      {state === "recording" && (
        <span className="mic-meter">
          <meter aria-label={fr ? "Niveau sonore" : "Input level"} value={level} min="0" max="1" />
          {elapsed} s
        </span>
      )}
      <Action
        disabled={disabled || state === "waiting"}
        label={
          state === "recording"
            ? fr
              ? "Arrêter"
              : "Stop"
            : fr
              ? "Question vocale (60 s max)"
              : "Voice question (60 s max)"
        }
        onClick={record}
      >
        {state === "waiting" ? (
          <LoaderCircle className="spin" />
        ) : state === "recording" ? (
          <Square />
        ) : (
          <Mic />
        )}
      </Action>
    </>
  )
}
