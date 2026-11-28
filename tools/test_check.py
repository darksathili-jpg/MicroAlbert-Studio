import unittest, tempfile, shutil, subprocess, sys
from pathlib import Path
class Integrity(unittest.TestCase):
 def test_tamper(self):
  root=Path(__file__).resolve().parents[1]
  with tempfile.TemporaryDirectory() as tmp:
   copy=Path(tmp)/'kit'; shutil.copytree(root,copy)
   cmd=[sys.executable,str(copy/'tools/check.py')]
   self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,0)
   with (copy/'references/A01-validee.png').open('ab') as f: f.write(b'changed')
   self.assertNotEqual(subprocess.run(cmd,capture_output=True).returncode,0)
if __name__=='__main__': unittest.main()
