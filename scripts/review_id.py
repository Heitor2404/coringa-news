"""Canonical IDs shared by private release and review mirror contracts."""
import re

def review_id(prefix, case, run, attempt):
    if not isinstance(prefix,str) or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*',prefix):
        raise ValueError('COFRE_PREFIXO')
    if not isinstance(case,str) or not re.fullmatch(r'[a-z0-9]+(?:[_-][a-z0-9]+)*',case):
        raise ValueError('COFRE_CASO')
    if not re.fullmatch(r'[1-9][0-9]*',str(run)) or not re.fullmatch(r'[1-9][0-9]*',str(attempt)):
        raise ValueError('COFRE_EXECUCAO')
    result=f'{prefix}-{case.replace("_","-")}-{run}-{attempt}'
    if len(result)>100 or not re.fullmatch(r'[a-z0-9-]{1,100}',result):
        raise ValueError('COFRE_ID')
    return result
