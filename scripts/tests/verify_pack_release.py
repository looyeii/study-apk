import gzip,struct,json,hashlib,zipfile
from pathlib import Path
d=Path('release-246-code29')
info=json.loads((d/'latest.json').read_text('utf8'))
old=Path('D:/study/course-2.4.5.apk').read_bytes()
new=(d/'course-2.4.6.apk').read_bytes()
patch=next(d.glob('*.patch')).read_bytes()
for data,meta in [(new,info),(patch,info['delta'])]:
 assert len(data)==meta['size'] and hashlib.sha256(data).hexdigest().upper()==meta['sha256']
p=gzip.decompress(patch)
i=8
out=bytearray()
while i<len(p):
 start,size=struct.unpack_from('>iI',p,i)
 i+=8
 if start<0:
  out+=p[i:i+size]
  i+=size
 else:out+=old[start:start+size]
assert out==new
print('delta OK',len(new))
z=zipfile.ZipFile(d/'course-2.4.6.apk')
allfiles={n:z.read(n) for n in z.namelist()}
for f in d.glob('*.zip'):
 with zipfile.ZipFile(f) as r:
  for n in r.namelist():
   assert 'assets/'+n not in allfiles
   allfiles['assets/'+n]=r.read(n)
for f in Path('pack-check/assets').rglob('*'):
 if f.is_file():assert f.read_bytes()==allfiles[f.relative_to('pack-check').as_posix()],f
print('all tested assets match')
