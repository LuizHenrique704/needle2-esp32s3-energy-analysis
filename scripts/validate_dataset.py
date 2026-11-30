from pathlib import Path
import json
from collections import Counter
root = Path(__file__).resolve().parents[1]
cfg = json.loads((root / 'config/experiment.json').read_text())
cases = json.loads((root / cfg['dataset']['path']).read_text())['casos']
expected = {'diretos': 28, 'variacoes_fala': 36, 'parametro_implicito': 40, 'ambiguos': 40, 'fora_escopo': 36}
assert len(cases) == 180
assert len({c['id'] for c in cases}) == 180
assert Counter(c['categoria'] for c in cases) == expected
print('Dataset validado:', expected)
