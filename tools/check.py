from pathlib import Path
import hashlib, json, sys
root=Path(__file__).resolve().parents[1]
manifest=json.loads((root/'reference-lock.json').read_text(encoding='utf-8'))
def check():
 errors=[]
 for name,digest in manifest.items():
  path=root/name
  if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=digest: errors.append(name)
 for name in ['AGENTS.md','GOALS.md','PLANS.md','START.txt','contracts/ART.md','contracts/ENGINE.md','contracts/RECIPE.md','contracts/REVIEW.md']:
  if not (root/name).is_file(): errors.append(name)
 return errors
if __name__=='__main__':
 errors=check(); print('FAIL: '+', '.join(errors) if errors else 'PASS: kit integrity only (not application)'); sys.exit(bool(errors))
