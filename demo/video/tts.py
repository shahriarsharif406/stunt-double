import json, soundfile as sf
from kokoro_onnx import Kokoro
k = Kokoro("/tmp/tts/kokoro-v1.0.onnx", "/tmp/tts/voices-v1.0.bin")
total = 0
for name, text in json.load(open("/tmp/video/lines.json")):
    a, sr = k.create(text, voice="am_michael", speed=1.0, lang="en-us")
    sf.write(f"/tmp/video/{name}.wav", a, sr); total += len(a) / sr
    print(name, round(len(a) / sr, 2))
print("total", total)
