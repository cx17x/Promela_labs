"""Export actual bounded SPIN simulations; instrument a temporary copy only."""
from pathlib import Path
import hashlib, json, re, subprocess, tempfile
ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent
model = (ROOT / 'model.pml').read_text()
snapshot = 'printf("@FRAME|%e|%e|%d|%d|%d|%d|%d\\n", phase[0], phase[1], flag[0], flag[1], turn, inside[0], inside[1]);'
lines = []
for line in model.splitlines():
    lines.append(line)
    if re.search(r'phase\[me\]\s*=', line) or 'phase[1] = OUTSIDE;' in line:
        lines.append('       ' + snapshot)
scenarios = []
with tempfile.TemporaryDirectory(prefix='promela-viz-') as folder:
    work = Path(folder)
    (work / 'model.pml').write_text('\n'.join(lines))
    (work / 'properties.pml').write_text((ROOT / 'properties.pml').read_text())
    for seed in range(1, 201):
        result = subprocess.run(['spin', '-n'+str(seed), '-u900', 'model.pml'], cwd=work, check=True, capture_output=True, text=True)
        frames = []
        for match in re.finditer(r'@FRAME\|([A-Z]+)\|([A-Z]+)\|([01])\|([01])\|([01])\|([01])\|([01])', result.stdout):
            a,b,f0,f1,turn,i0,i1 = match.groups()
            frame = dict(phase=[a,b], flag=[int(f0),int(f1)], turn=int(turn), inside=[int(i0),int(i1)])
            assert sum(frame['inside']) <= 1
            assert all(not frame['inside'][i] or frame['flag'][i] for i in (0,1))
            if not frames or frame != frames[-1]: frames.append(frame)
        assert len(frames) > 30
        first = next(i for f in frames for i in (0,1) if f['phase'][i] == 'ENTERED')
        if len(scenarios) == 1 and first == 1: continue
        (OUT / f'spin_seed_{seed}.txt').write_text(result.stdout)
        scenarios.append(dict(name=f'Сценарий {len(scenarios)+1} · первым входит {first}', seed=seed, frames=frames[:100]))
        if len(scenarios) == 3: break
data = dict(source='SPIN simulation of instrumented temporary model.pml', model_sha256=hashlib.sha256(model.encode()).hexdigest(), bounded=True, scenarios=scenarios)
(OUT/'scenarios.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
(OUT/'scenarios.js').write_text('window.SCENARIOS = '+json.dumps(data,ensure_ascii=False)+';\n')
print('Exported',len(scenarios),'SPIN scenarios:',[len(s['frames']) for s in scenarios])
