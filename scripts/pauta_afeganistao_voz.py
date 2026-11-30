"""Existing Gemini voice and measured subtitle path; no paid or silent fallback."""
import hashlib,json
from pathlib import Path
from src import voz
ROOT=Path('qa_afeganistao_voice')
def main():
    ROOT.mkdir(exist_ok=True)
    p=Path('docs/pautas/2026-11-30-afeganistao-voz.json');s=json.loads(p.read_text())
    wav,tempos,caps,dur=voz.narrar([{'fala':t} for t in s['speech']],ROOT,exigir_gemini=True)
    report={'publish':False,'script_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'audio_sha256':hashlib.sha256(wav.read_bytes()).hexdigest(),'duration_s':dur,'tempos':tempos,'captions':caps,'voice':'Gemini configured preset','voice_approval':'PENDING'}
    (ROOT/'voice.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    assert 60<=dur<=100,'VOICE_DURATION_REVIEW_REQUIRED'
if __name__=='__main__':main()
