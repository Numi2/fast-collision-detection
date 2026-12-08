from pathlib import Path
import subprocess as sp,shutil
p=Path('production/Package.swift');s=p.read_text();k='swiftLanguageVersions:'
if 'name:"Overlap"' not in s:s=s.replace('])],'+k,']),.executableTarget(name:"Overlap",dependencies:["Original"])],'+k);p.write_text(s)
dest=Path('production/Sources/Overlap');dest.mkdir(exist_ok=True)
src=Path('production/Sources/ScoreOriginal')
(dest/'main.swift').write_text((src/'main.swift').read_text().split('let scenarios = makeScenarios()')[0]+Path('overlap.swift').read_text())
shutil.copy2(src/'Oracle.swift',dest/'Oracle.swift')
sp.run(['swift','build','-c','release','--package-path','production','--product','Overlap'],check=True)
shutil.copy2('production/.build/release/Overlap','bin/Overlap')
sp.run(['xcrun','-sdk','macosx','metal','-std=metal3.0','-ffast-math','-DBVH8_TOP_K=8','-DBVH8_SWEPT=0','production/Sources/Original/Resources/Bvh8.metal','-o','bin/current-8-0.metallib'],check=True)
