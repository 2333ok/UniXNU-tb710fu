from pathlib import Path
import subprocess,re,sys
root=Path(Path('../../resolved-work.txt').read_text().strip())
kernel=root/'kernel/kernel.macho'
nm=subprocess.check_output(['llvm-nm','-n',kernel],text=True)
loc=int(next(l.split()[0] for l in nm.splitlines() if l.endswith(' __Block_copy')),16)
out=subprocess.check_output([sys.executable,str(Path(__file__).resolve().parent/'instructions.py'),kernel,'%x,160'%loc],text=True)
print(out)
head=out.split('bl\t')[0]
assert '#49339' in head and re.search(r'\bautda\b',head), 'descriptor access lacks authentication'
assert re.search(r'\bpacda\b',out), 'heap descriptor lacks re-signing'
