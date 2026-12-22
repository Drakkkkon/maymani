import io,zipfile,struct,plistlib,hashlib
# Every library the packer may reference exists in iOS 5.1.1.
ALLOWED={'/usr/lib/libSystem.B.dylib','/usr/lib/libobjc.A.dylib',*('/System/Library/Frameworks/%s.framework/%s'%(n,n) for n in ('Foundation','UIKit','ImageIO','CoreFoundation'))}

def verify_ipa(data,bundle_id="kz.classic.photopost"):
    if len(data)>8*1024*1024:raise ValueError("IPA too large")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if z.testzip() is not None:raise ValueError("Damaged archive")
        expected={"Payload/Button.app/Button","Payload/Button.app/Info.plist"}
        if set(z.namelist())!=expected or len(z.infolist())!=2:raise ValueError("Unexpected archive layout")
        if any(i.file_size>8*1024*1024 or i.flag_bits&1 for i in z.infolist()):raise ValueError("Unexpected entry")
        m=z.read("Payload/Button.app/Button"); raw=z.read("Payload/Button.app/Info.plist")
        p=plistlib.loads(raw)
    if p.get("CFBundleIdentifier")!=bundle_id or p.get("CFBundleExecutable")!="Button" or p.get("MinimumOSVersion")!="5.1" or p.get("UIDeviceFamily")!=[2]:raise ValueError("Invalid plist")
    magic,cpu,sub,filetype,n,sz,flags=struct.unpack_from("<7I",m)
    if (magic,cpu,sub,filetype)!=(0xfeedface,12,9,2) or n>100 or sz>4096-28:raise ValueError("Incorrect Mach-O")
    off=28;sig=None;minimum=False;libs=[]
    for _ in range(n):
        cmd,size=struct.unpack_from("<2I",m,off)
        if size<8 or off+size>28+sz:raise ValueError("Invalid load command")
        if cmd==12:libs.append(m[off+struct.unpack_from('<I',m,off+8)[0]:off+size].split(b'\0')[0].decode('ascii'))
        if cmd==0x1d:sig=struct.unpack_from("<2I",m,off+8)
        if cmd==0x25:minimum=struct.unpack_from("<I",m,off+8)[0]==0x50100
        off+=size
    if off!=28+sz or not minimum or not sig:raise ValueError("Missing load commands")
    if not libs or set(libs)-ALLOWED:raise ValueError("Library is not in iOS 5.1.1 set")
    o,l=sig
    if o+l!=len(m):raise ValueError("Invalid signature extent")
    magic,total,count,kind,cd_off=struct.unpack_from(">5I",m,o)
    if (magic,total,count,kind)!=(0xfade0cc0,l,1,0):raise ValueError("Invalid signature superblob")
    c=o+cd_off
    magic,length,version,flags,hashoff,identoff,special,pages,limit=struct.unpack_from(">9I",m,c)
    if magic!=0xfade0c02 or c+length!=len(m) or limit!=o or special!=1 or pages!=(o+4095)//4096:raise ValueError("Invalid CodeDirectory")
    if m[c+hashoff-20:c+hashoff]!=hashlib.sha1(raw).digest():raise ValueError("Plist hash mismatch")
    for i in range(pages):
        h=hashlib.sha1(m[i*4096:min(o,(i+1)*4096)]).digest()
        if m[c+hashoff+20*i:c+hashoff+20*(i+1)]!=h:raise ValueError("Executable page hash mismatch")
    return hashlib.sha256(data).hexdigest()
