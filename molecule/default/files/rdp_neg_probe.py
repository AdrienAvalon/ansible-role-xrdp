#!/usr/bin/env python3
"""Sonde de négociation RDP (MS-RDPBCGR 2.2.1.1 et 2.2.1.2).

Envoie deux X.224 Connection Request :
1. sécurité RDP historique seule (requestedProtocols = 0) : doit être refusée ;
2. TLS seul (requestedProtocols = 1) : doit être acceptée, puis la poignée de
   main TLS est menée pour relever la version négociée.
"""
import socket
import ssl
import struct
import sys

PROTOCOL_RDP = 0x0
PROTOCOL_SSL = 0x1


def connection_request(protocols):
    neg_req = struct.pack("<BBHI", 0x01, 0x00, 8, protocols)
    x224 = bytes([6 + len(neg_req), 0xE0, 0, 0, 0, 0, 0]) + neg_req
    return struct.pack(">BBH", 3, 0, 4 + len(x224)) + x224


def negotiate(host, port, protocols):
    sock = socket.create_connection((host, port), timeout=10)
    sock.sendall(connection_request(protocols))
    data = b""
    while len(data) < 4:
        chunk = sock.recv(4 - len(data))
        if not chunk:
            sock.close()
            return None, None, None
        data += chunk
    length = struct.unpack(">H", data[2:4])[0]
    while len(data) < length:
        chunk = sock.recv(length - len(data))
        if not chunk:
            break
        data += chunk
    if len(data) < 19:
        sock.close()
        return None, None, None
    neg_type = data[11]
    value = struct.unpack("<I", data[15:19])[0]
    return sock, neg_type, value


def main():
    host, port = sys.argv[1], int(sys.argv[2])

    sock, neg_type, value = negotiate(host, port, PROTOCOL_RDP)
    if sock:
        sock.close()
    if neg_type == 0x02 and value == PROTOCOL_RDP:
        print("legacy-rdp: accepted")
    else:
        print("legacy-rdp: refused (type=%s, code=%s)" % (neg_type, value))

    sock, neg_type, value = negotiate(host, port, PROTOCOL_SSL)
    if sock is None or neg_type != 0x02 or value != PROTOCOL_SSL:
        print("tls: refused (type=%s, code=%s)" % (neg_type, value))
        return 1
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    # Certificat auto-signé en test : seule la négociation est vérifiée ici.
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    with context.wrap_socket(sock, server_hostname=host) as tls:
        print("tls: accepted")
        print("tls-version: %s" % tls.version())
        print("tls-cipher: %s" % tls.cipher()[0])
    return 0


if __name__ == "__main__":
    sys.exit(main())
