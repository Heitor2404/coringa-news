"""Pure standard-library authorization for one private E408 recovery.
No provider, media access or secret required to validate a launch.
"""
import json,os,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
REF='refs/heads/chatgpt-e408-visual-integrado-20261211'
EXPECTED={'schema':'coringa.e408.recovery.private.v1','case':'tibete_avioes','source_run':48637421190,'source_commit':'33a6ceeb21a3','new_voice':False,'acquisition':False,'render_movie':False,'publish':False,'max_vision_calls':18}

def authorize(root=ROOT,env=None):
    env=os.environ if env is None else env
    if env.get('GITHUB_REF')!=REF or env.get('GITHUB_RUN_ATTEMPT')!='1' or env.get('GITHUB_EVENT_NAME')!='push':
        raise ValueError('E408-RECOVERY-LAUNCH')
    def git(*args):return subprocess.check_output(['git',*args],cwd=root,text=True).strip()
    sha=git('rev-parse','HEAD');parent=git('rev-parse','HEAD^')
    if sha!=env.get('GITHUB_SHA'):raise ValueError('E408-RECOVERY-CHECKOUT')
    event=json.loads(Path(env['GITHUB_EVENT_PATH']).read_text())
    if event.get('forced') or event.get('created') or event.get('deleted') or event.get('ref')!=REF or event.get('before')!=parent or event.get('after')!=sha:
        raise ValueError('E408-RECOVERY-PUSH')
    changed=git('diff','--name-status',parent,sha)
    status,sep,path=changed.partition(chr(9))
    if status!='A' or not sep or not re.fullmatch(r'docs/arquitetura/execucoes/E408_RECUPERACAO_[0-9]{8}_[0-9]+\.json',path):
        raise ValueError('E408-RECOVERY-CHANGE')
    if json.loads((root/path).read_text())!=EXPECTED:raise ValueError('E408-RECOVERY-REQUEST')
    return path
if __name__=='__main__':authorize()
