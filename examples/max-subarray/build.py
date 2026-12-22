import subprocess
from pathlib import Path
here = Path(__file__).resolve().parent
for name in ('reference', 'candidate'):
    subprocess.run(['g++','-std=c++17','-O2','-Wall','-Wextra',name+'.cpp','-o',name+'.exe'], cwd=here, check=True)
