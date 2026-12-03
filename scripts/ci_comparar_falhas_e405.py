"""Offline CI gate: fail only on failures that are NOT in the frozen list of
pre-existing failures of the reference commit (753eccc). Never edits tests."""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def falhas(xml_path):
    out = set()
    for tc in ET.parse(xml_path).getroot().iter('testcase'):
        if tc.find('failure') is not None or tc.find('error') is not None:
            cls = tc.get('classname', '').replace('.', '/')
            name = tc.get('name', '').split('[')[0]
            out.add(f'{cls}.py::{name}')
    return out


def main(xml_path, lista):
    pre = {l.strip() for l in Path(lista).read_text().splitlines() if l.strip()}
    atuais = falhas(xml_path)
    novas = sorted(atuais - pre)
    corrigidas = sorted(pre - atuais)
    print('FALHAS_ATUAIS', len(atuais), 'PREEXISTENTES', len(pre), 'NOVAS', len(novas), 'PREEXISTENTES_AGORA_OK', len(corrigidas))
    for n in novas:
        print('NOVA', n)
    return 1 if novas else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1], sys.argv[2]))
