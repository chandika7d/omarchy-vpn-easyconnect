#!/usr/bin/env python3
"""Forwarder DNS kecil untuk resolver Sangfor di container docker-easyconnect.

systemd-resolved menolak jawaban resolver Sangfor (ia menjawab query AAAA dengan record A, dan tidak meng-echo OPT).
Forwarder ini menerima query dari resolved di 127.0.0.1:5354, meneruskannya ke upstream (IP di --upstream-file,
dibaca ulang tiap query), lalu membangun jawaban bersih: hanya RR yang cocok dengan tipe pertanyaan (+ CNAME chain),
OPT dari klien di-echo, nama ditulis tanpa kompresi.

Pakai: dns-fwd.py --listen 127.0.0.1:5354 --upstream-file /run/user/1000/easyconnect-dns-upstream
"""
import argparse, os, socket, struct, sys, threading

TYPES = {1: "A", 2: "NS", 5: "CNAME", 6: "SOA", 12: "PTR", 15: "MX", 16: "TXT", 28: "AAAA", 33: "SRV", 41: "OPT", 46: "RRSIG", 48: "DNSKEY"}


def read_name(msg, off):
    """Return (labels list, next offset). Follows compression pointers."""
    labels, jumped, end = [], False, off
    while True:
        l = msg[off]
        if l == 0:
            off += 1
            break
        if l & 0xC0 == 0xC0:
            ptr = struct.unpack(">H", msg[off:off + 2])[0] & 0x3FFF
            if not jumped:
                end = off + 2
            jumped, off = True, ptr
            continue
        off += 1
        labels.append(msg[off:off + l])
        off += l
    return labels, (end if jumped else off)


def enc_name(labels):
    return b"".join(bytes([len(l)]) + l for l in labels) + b"\x00"


def parse_query(pkt):
    id_, flags, qd, an, ns, ar = struct.unpack(">HHHHHH", pkt[:12])
    off = 12
    qlabels, off = read_name(pkt, off)
    qtype, qclass = struct.unpack(">HH", pkt[off:off + 4])
    qend = off + 4
    opt = None
    # cari OPT di additional
    o = qend
    for _ in range(qd - 1):  # lewati question tambahan (jarang)
        _, o = read_name(pkt, o)
        o += 4
    for _ in range(an + ns):
        _, o = read_name(pkt, o)
        rdl = struct.unpack(">H", pkt[o + 8:o + 10])[0]
        o += 10 + rdl
    for _ in range(ar):
        _, o = read_name(pkt, o)
        t, c, ttl, rdl = struct.unpack(">HHIH", pkt[o:o + 10])
        rdata = pkt[o + 10:o + 10 + rdl]
        o += 10 + rdl
        if t == 41:
            opt = (c, ttl, rdata)
    return id_, flags, qlabels, qtype, qclass, opt


def sanitize_reply(req, upstream):
    """Bangun jawaban bersih untuk req berdasarkan upstream (byte mentah)."""
    rid, rflags, qd, an, ns, ar = struct.unpack(">HHHHHH", upstream[:12])
    rcode = rflags & 0xF
    # question dari request (persis seperti yang dikirim klien, termasuk case 0x20)
    qlabels, off = read_name(req, 12)
    qtype, qclass = struct.unpack(">HH", req[off:off + 4])
    question = enc_name(qlabels) + struct.pack(">HH", qtype, qclass)
    _, _, _, _, _, opt = parse_query(req)

    kept = b""
    n_kept = 0
    if rcode == 0:
        # posisi awal answer di upstream
        o = 12
        for _ in range(qd):
            _, o = read_name(upstream, o)
            o += 4
        for _ in range(an):
            owner, o = read_name(upstream, o)
            t, c, ttl, rdl = struct.unpack(">HHIH", upstream[o:o + 10])
            rdata = upstream[o + 10:o + 10 + rdl]
            o_end = o + 10 + rdl
            if t == qtype or (t == 5 and qtype in (1, 28)):
                if t in (5, 2, 12, 15):  # rdata berisi nama → decompress
                    if t == 15:
                        pref = rdata[:2]
                        nm, _ = read_name(upstream, o + 10 + 2)
                        rdata = pref + enc_name(nm)
                    else:
                        nm, _ = read_name(upstream, o + 10)
                        rdata = enc_name(nm)
                kept += enc_name(owner) + struct.pack(">HHIH", t, c, ttl, len(rdata)) + rdata
                n_kept += 1
            o = o_end
    flags = (rflags & 0x8400) | 0x8000 | (rcode & 0xF)  # QR + (AA|TC dari upstream) + RA + rcode; hapus AD
    additional = 0
    if opt is not None:
        additional = 1
    header = struct.pack(">HHHHHH", rid, flags, 1, n_kept, 0, additional)
    out = header + question + kept
    if opt is not None:
        payload = min(max(opt[1], 512), 4096)
        out += b"\x00" + struct.pack(">HHIH", 41, payload, 0, 0) + b"\x00"
    return out


def handle(sock, data, addr, upstream_file, log):
    try:
        with open(upstream_file) as f:
            upstream_ip = f.read().strip()
    except OSError:
        return
    if not upstream_ip:
        return
    upstream = (upstream_ip, 53)
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(3.5)
    try:
        s.sendto(data, upstream)
        reply, _ = s.recvfrom(4096)
    except (socket.timeout, OSError) as e:
        log(f"upstream {upstream_ip} gagal: {e}")
        return
    finally:
        s.close()
    try:
        clean = sanitize_reply(data, reply)
    except Exception as e:  # kalau parsing gagal, jangan bikin resolved menggantung
        log(f"sanitize gagal: {e}; teruskan mentah")
        clean = reply
    sock.sendto(clean, addr)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--listen", default="127.0.0.1:5354")
    ap.add_argument("--upstream-file", required=True)
    a = ap.parse_args()
    host, port = a.listen.rsplit(":", 1)

    def log(msg):
        print(f"dns-fwd: {msg}", file=sys.stderr, flush=True)

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((host, int(port)))
    log(f"mendengarkan {host}:{port}, upstream dari {a.upstream_file}")
    while True:
        data, addr = sock.recvfrom(4096)
        threading.Thread(target=handle, args=(sock, data, addr, a.upstream_file, log), daemon=True).start()


if __name__ == "__main__":
    main()
