import io
import unittest
import wave
from unittest.mock import patch
from fastapi.testclient import TestClient
from diaguide import api, config, emergency, voice


def audio(seconds):
    out=io.BytesIO()
    with wave.open(out,"wb") as f:
        f.setparams((1,2,16000,0,"NONE","NONE"))
        f.writeframes(b"\x00\x00"*(seconds*16000))
    return out.getvalue()


class VoiceAssistant(unittest.TestCase):
    def test_normalized_units_without_changing_numeric_value(self):
        for sentence,expected in (
            ("zéro virgule trente-cinq gramme par litre",35),
            ("zéro virgule zéro cinq grammes par litre",5),
            ("zero point three five grams per liter",35),
            ("thirty-five milligrams per deciliter",35),
            ("35 mg par décilitre",35),
            ("5,5 millimoles par litre",99),
        ):
            normalized=emergency.words_to_numbers(emergency.normalize(sentence))
            self.assertEqual(emergency.glucose_values(normalized),[expected],sentence)
            self.assertTrue(emergency.voice_screen(sentence)[1])
        self.assertTrue(emergency.voice_screen("Ma glie s'est misée de 35 mg par des 6 litres.")[0])
        self.assertFalse(emergency.voice_screen("Mon HbA1c est de six virgule cinq pour cent")[0])

    def test_independent_readings(self):
        for a,b in (("35 mg/dL","95 mg/dL"),("95 mg/dL","35 mg/dL")):
            data=dict(text=a,alternate=b,lang="fr",low_confidence=False)
            result=voice.screen(data,lambda q:False)
            self.assertTrue(result["alert"])
            self.assertTrue(result["uncertain_reading"])
            self.assertEqual(result["text"],a)
            self.assertEqual(result["alternate"],b)
        data=dict(text="Un médicament",alternate="Second transcript",lang="fr",low_confidence=True)
        self.assertTrue(voice.screen(data,lambda q:q=="Second transcript")["alert"])

    def test_weak_raw_cannot_be_upgraded_silently(self):
        weak=dict(text="il ne répond plus",lang="fr",low_confidence=True,confidence=.1)
        clear=dict(text="il répond",lang="fr",low_confidence=False,confidence=.9)
        with patch.object(voice,"_read",side_effect=[weak,clear]):
            result=voice.screen(voice.transcribe(audio(1)),lambda _:False)
        self.assertTrue(result["alert"] and result["needs_review"] and result["low_confidence"])

    def test_review_and_errors(self):
        client=TestClient(api.app)
        self.assertEqual(client.post("/stt",files={"audio":("x.wav",audio(61))}).status_code,413)
        self.assertEqual(client.post("/stt",files={"audio":("x.wav",b"invalid")}).status_code,422)
        self.assertEqual(client.post("/tts",json=dict(text="Hello",rate=2)).status_code,422)
        with patch.object(voice,"transcribe",return_value=dict(text="La metformine ?",lang="fr",low_confidence=False)) as stt, \
             patch.object(api.graph,"emergency_check",return_value=False):
            response=client.post("/stt",files={"audio":("x.wav",audio(1))},data={"language":"fr"})
            self.assertEqual(stt.call_args.kwargs["language"],"fr")
            self.assertTrue(response.json()["needs_review"])
            self.assertEqual(response.headers["cache-control"],"no-store")

    def test_pronunciation(self):
        self.assertEqual(voice.speakable("≥ 0,35 g/L [1]."),"supérieur ou égal à zéro virgule trois cinq grammes par litre.")
        self.assertEqual(voice.speakable("> 35 mg/dL"),"supérieur à 35 milligrammes par décilitre")
        self.assertIn("six point zero five millimoles per liter",voice.speakable("6.05 mmol/L","en"))
        self.assertIn("hémoglobine glyquée",voice.speakable("HbA1c [3]"))
        self.assertNotIn("https",voice.speakable("Texte [1, 2]. https://example.org"))

    @unittest.skipUnless((config.PIPER_VOICES_DIR / f"{config.PIPER_VOICE['fr']}.onnx").is_file(),"voice files are downloaded separately")
    def test_speaking_rate(self):
        durations=[]
        for rate in (.8,1.15):
            data=voice.synthesize("Comment le sommeil influence-t-il la glycémie ?","fr",rate)
            with wave.open(io.BytesIO(data)) as wav:
                self.assertEqual(wav.getnchannels(),1)
                durations.append(wav.getnframes()/wav.getframerate())
        self.assertGreater(durations[0],durations[1])

