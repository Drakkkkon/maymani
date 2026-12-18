#!/usr/bin/env python3
"""Псевдоподпись (ad-hoc, как делает `ldid -S`) для 32-битного Mach-O armv7.
Добавляет LC_CODE_SIGNATURE с CodeDirectory (SHA-1 страниц по 4096 байт).
Для iPad с джейлбрейком: подпись не проверяется по существу, но структура нужна."""
import hashlib, struct, sys

LC_CODE_SIGNATURE = 0x1D
LC_SEGMENT = 0x1

def fakesign(path, ident):
    d = bytearray(open(path, "rb").read())
    magic, cputype, cpusub, ftype, ncmds, sizeofcmds, flags = struct.unpack_from("<IiiIIII", d, 0)
    assert magic == 0xFEEDFACE, "нужен 32-битный little-endian Mach-O (thin armv7)"
    hdr = 28
    off = hdr
    first_data = 1 << 62
    linkedit = None
    cs_cmd = None
    for _ in range(ncmds):
        cmd, size = struct.unpack_from("<II", d, off)
        if cmd == LC_SEGMENT:
            segname = bytes(d[off + 8:off + 24]).split(b"\0")[0]
            vmaddr, vmsize, fileoff, filesize = struct.unpack_from("<IIII", d, off + 24)
            if segname == b"__LINKEDIT":
                linkedit = (off, vmaddr, fileoff)
            nsects = struct.unpack_from("<I", d, off + 48)[0]
            so = off + 56
            for _ in range(nsects):
                sz, sofs = struct.unpack_from("<II", d, so + 36)
                if sofs and sz:
                    first_data = min(first_data, sofs)
                so += 68
        elif cmd == LC_CODE_SIGNATURE:
            cs_cmd = off
        off += size
    assert linkedit, "нет __LINKEDIT"
    cmds_end = hdr + sizeofcmds

    # 1) убрать старую подпись (если есть) — обрезаем файл
    if cs_cmd is not None:
        dataoff = struct.unpack_from("<I", d, cs_cmd + 8)[0]
        del d[dataoff:]
    # 2) место под load command
    if cs_cmd is None:
        assert cmds_end + 16 <= first_data, "мало места в заголовке: добавьте -headerpad при линковке"
        cs_cmd = cmds_end
        struct.pack_into("<IIII", d, cs_cmd, LC_CODE_SIGNATURE, 16, 0, 0)
        ncmds += 1
        sizeofcmds += 16
        struct.pack_into("<II", d, 16, ncmds, sizeofcmds)
    # 3) выровнять конец файла по 16 байт
    while len(d) % 16:
        d.append(0)
    code_limit = len(d)

    # 4) CodeDirectory
    ident_b = ident.encode() + b"\0"
    n_special = 2
    n_code = (code_limit + 4095) // 4096
    cd_hdr = 48
    ident_off = cd_hdr
    hash_off = ident_off + len(ident_b) + n_special * 20
    cd_len = hash_off + n_code * 20
    reqs = struct.pack(">III", 0xFADE0C01, 12, 0)          # пустые Requirements
    special = [b"\0" * 20, hashlib.sha1(reqs).digest()]    # слот -1 (Info.plist) пуст, слот -2 = requirements
    sb_total = 12 + 2 * 8 + cd_len + 12
    # заголовки обновляем ДО хэширования (хэш страницы 0 включает заголовок)
    total_len = code_limit + sb_total
    struct.pack_into("<II", d, cs_cmd + 8, code_limit, sb_total)
    le_off, le_vmaddr, le_fileoff = linkedit
    new_filesize = total_len - le_fileoff
    new_vmsize = (new_filesize + 0xFFF) & ~0xFFF
    struct.pack_into("<I", d, le_off + 28, new_vmsize)       # vmsize
    struct.pack_into("<I", d, le_off + 36, new_filesize)     # filesize

    cd = bytearray()
    cd += struct.pack(">IIIIIIIII", 0xFADE0C02, cd_len, 0x20100, 0, hash_off, ident_off, n_special, n_code, code_limit)
    cd += struct.pack(">BBBB", 20, 1, 0, 12)               # hashSize, SHA1, spare1, pageSize=2^12
    cd += struct.pack(">II", 0, 0)                          # spare2, scatterOffset
    cd += ident_b
    cd += special[1] + special[0]                           # слоты -2, -1
    for i in range(n_code):
        cd += hashlib.sha1(bytes(d[i * 4096:min((i + 1) * 4096, code_limit)])).digest()
    assert len(cd) == cd_len

    # 5) SuperBlob: CodeDirectory (слот 0) + Requirements (слот 2)
    sb_hdr = 12 + 2 * 8
    cd_pos = sb_hdr
    rq_pos = cd_pos + len(cd)
    sb = struct.pack(">III", 0xFADE0CC0, rq_pos + len(reqs), 2)
    sb += struct.pack(">II", 0, cd_pos) + struct.pack(">II", 2, rq_pos)
    sb += cd + reqs
    assert len(sb) == sb_total
    d += sb

    open(path, "wb").write(d)
    print("подписано: %s (страниц %d, подпись %d байт)" % (path, n_code, len(sb)))

if __name__ == "__main__":
    fakesign(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "com.moe.youtube")
