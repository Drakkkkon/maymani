"""Common release contract. Validate candidate artifacts; never publishes by itself."""
import argparse
import hashlib
import json
import re
from pathlib import Path
import sys

def digest(path):
 with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def validate(artifact,version,shots,changes):
 artifact=Path(artifact)
 if not re.fullmatch(r'\d+\.\d+\.\d+(?:-(?:alpha|beta|rc)[.0-9]*)?',version):
  raise ValueError('Invalid release version')
 if not artifact.is_file() or artifact.stat().st_size<=0:raise ValueError('Missing/empty installer')
 if artifact.suffix.lower() not in ('.exe','.zip','.apk','.ipa','.deb'):raise ValueError('Unsupported release artifact')
 with artifact.open('rb') as f:signature=f.read(8)
 if artifact.suffix.lower()=='.exe' and signature[:2]!=b'MZ':raise ValueError('Not a Windows PE file')
 if artifact.suffix.lower() in ('.zip','.apk','.ipa') and signature[:4]!=b'PK\x03\x04':raise ValueError('Not a ZIP-based package')
 if artifact.suffix.lower()=='.deb' and signature!=b'!<arch>\n':raise ValueError('Not a Debian package')
 changes=Path(changes)
 if not changes.is_file() or not changes.read_text('utf8').strip() or version not in changes.read_text('utf8'):
  raise ValueError('Changelog does not include release version')
 pictures=[]
 for path in map(Path,shots):
  if path.is_file():
   with path.open('rb') as f:header=f.read(8)
   if header==b'\x89PNG\r\n\x1a\n' or header[:3]==b'\xff\xd8\xff':pictures.append((path,digest(path)))
 if len({h for _,h in pictures})<2:raise ValueError('Need two distinct screenshots from the actual application')
 return dict(version=version,file=artifact.name,size=artifact.stat().st_size,sha256=digest(artifact))

if __name__=='__main__':
 parser=argparse.ArgumentParser()
 parser.add_argument('--artifact',required=True)
 parser.add_argument('--version',required=True)
 parser.add_argument('--changelog',required=True)
 parser.add_argument('--screenshots',nargs='+',required=True)
 parser.add_argument('--output')
 args=parser.parse_args()
 try:
  result=validate(args.artifact,args.version,args.screenshots,args.changelog)
  data=json.dumps(result,indent=2)
  if args.output:Path(args.output).write_text(data+'\n','utf8')
  print(data)
 except (OSError,ValueError) as e:
  print('Release quality gate failed: '+str(e),file=sys.stderr);sys.exit(1)
