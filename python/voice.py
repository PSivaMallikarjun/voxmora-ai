"""Optional local faster-whisper speech-to-text. No audio is retained."""
import os,tempfile,threading
from pathlib import Path
class Transcriber:
    def __init__(self,model_path):
        self.model_path=model_path; self.model=None; self.lock=threading.Lock()
    def transcribe(self,audio:bytes,language=None):
        if not self.model_path or not Path(self.model_path).is_dir(): raise RuntimeError("Configure a local WHISPER_MODEL_PATH and install requirements-voice.txt.")
        if not audio or len(audio)>5*1024*1024: raise ValueError("Audio must be between 1 byte and 5 MB.")
        try: from faster_whisper import WhisperModel
        except ImportError: raise RuntimeError("Install requirements-voice.txt to enable local Whisper.") from None
        with self.lock:
            if self.model is None:self.model=WhisperModel(self.model_path,device="cpu",compute_type="int8",local_files_only=True)
            with tempfile.NamedTemporaryFile(suffix=".audio",delete=False) as f: f.write(audio); path=f.name
            try:
                segments,_=self.model.transcribe(path,language=language if language in ("en","hi","te") else None,beam_size=1,vad_filter=True)
                return " ".join(x.text.strip() for x in segments)[:500]
            finally: os.unlink(path)
