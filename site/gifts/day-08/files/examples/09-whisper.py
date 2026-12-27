import whisper

model = whisper.load_model("base")
result = model.transcribe("audio.mp3", language="ru")

print(result["text"])
for segment in result["segments"]:
    print(f'{segment["start"]:.1f}–{segment["end"]:.1f}: {segment["text"]}')
