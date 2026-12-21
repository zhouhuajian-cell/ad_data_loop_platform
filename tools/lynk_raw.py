"""Decoders for the LYNK 2M vehicle-recorder bundle.

Formats seen in /mnt/logs_new/018_LYNK01-001/Overseas_verify:
  .pack  Vector "LOGG" BLF container, 600 ParamServer/cams_param snapshots
  .blf   same container, small type-65 records (vehicle bus/log records)
  .lid   same container, large type-65 records (Ibeo radar/lidar payloads)
  .pcap  AP18 GNSS/INS Ethernet capture; GGA sentences in UDP payloads

The BLF variant uses LOBJ type 0x41 (65) for a generic record:
  header 32 bytes; payload = 8 zero bytes + uint64 data_len + data.
Inner records are 4-byte aligned.  This module exposes lossless record
extraction; semantic point-cloud parsing of the Ibeo payload still needs the
Ibeo message table.
"""
import struct, zlib

BLF_HEADER_SIZE = 0x90  # seen in these recorder files
INNER_BASE = struct.Struct('<4sHHLL')


def iter_blf_records(path):
    """Yield (timestamp_ms, payload_bytes) for LOBJ type-65 records."""
    carry = b''
    with open(path, 'rb') as f:
        header = f.read(BLF_HEADER_SIZE)
        if len(header) != BLF_HEADER_SIZE or not header.startswith(b'LOGG'):
            raise ValueError('not a recorder LOGG/BLF container: ' + str(path))
        while True:
            raw = f.read(16)
            if not raw:
                break
            if len(raw) != 16:
                raise ValueError('truncated outer BLF object header')
            sig, hsize, hver, size, typ = struct.unpack('<4sHHLL', raw)
            if sig != b'LOBJ' or size < 16:
                raise ValueError('invalid outer BLF object header')
            body = f.read(size - 16)
            if len(body) != size - 16:
                raise ValueError('truncated outer BLF object body')
            pad = size % 4
            if pad:
                f.read(pad)
            if typ != 10:  # LOG_CONTAINER
                continue
            if len(body) < 16:
                continue
            method, = struct.unpack_from('<H', body, 0)
            compressed = body[16:]
            data = carry + (zlib.decompress(compressed) if method == 2 else compressed)
            pos = 0
            while pos + 16 <= len(data):
                sig, hsize, hver, size, ityp = INNER_BASE.unpack_from(data, pos)
                if sig != b'LOBJ':
                    raise ValueError('invalid inner LOBJ at byte %d' % pos)
                if pos + size > len(data):
                    break
                if ityp == 65 and size >= 48:
                    ts_ms, = struct.unpack_from('<Q', data, pos + 24)
                    dlen, = struct.unpack_from('<Q', data, pos + 40)
                    if pos + 48 + dlen <= len(data):
                        yield ts_ms, data[pos + 48:pos + 48 + dlen]
                # inner LOBJ records are padded to 2-byte alignment (e.g.
                # a 909-byte Ibeo payload is followed by one zero pad byte)
                pos += size + (size % 2)
            carry = data[pos:]
        if carry and any(carry):
            raise ValueError('unfinished inner record at end of file')


def parse_gga_pcap(path):
    """Extract NMEA GGA fixes (lat/lon/alt/time/quality) from AP18 pcap."""
    import re
    raw = open(path, 'rb').read()
    out = []
    for m in re.finditer(rb'\$([A-Z]{2})GGA,([^*\r\n$]+)\*([0-9A-Fa-f]{2})', raw):
        parts = m.group(2).decode('ascii', 'ignore').split(',')
        if len(parts) < 9:
            continue
        try:
            utc = parts[0]
            lat_raw, ns = float(parts[1]), parts[2]
            lon_raw, ew = float(parts[3]), parts[4]
            lat = int(lat_raw / 100) + (lat_raw % 100) / 60.0
            lon = int(lon_raw / 100) + (lon_raw % 100) / 60.0
            if ns == 'S': lat = -lat
            if ew == 'W': lon = -lon
            out.append(dict(system=m.group(1).decode(), utc=utc, lat=lat, lon=lon,
                            quality=int(parts[5] or 0), satellites=int(parts[6] or 0),
                            hdop=float(parts[7] or 0), altitude=float(parts[8] or 0)))
        except (ValueError, IndexError):
            continue
    return out


def parse_pack(path):
    """Read cams_param snapshots: record count/length/topic plus raw float hints."""
    data = open(path, 'rb').read()
    # observed file: 4-byte size prefix followed by fixed 9672-byte records
    rec_len = 9672
    count = (len(data) - 4) // rec_len if len(data) > 4 else 0
    topics = set()
    for i in range(count):
        rec = data[4 + i * rec_len:4 + (i + 1) * rec_len]
        if len(rec) >= 100 and b'ParamServer/cams_param' in rec[:64]:
            topics.add('ParamServer/cams_param')
    return dict(record_count=count, record_size=rec_len, topics=sorted(topics))


def pack_matrix_hint(path):
    """Return the clearly readable focal/principal values in first cams record (if present).

    These are diagnostic values, not a full vendor struct schema.
    """
    import struct
    d = open(path, 'rb').read(512)
    if len(d) < 512:
        return {}
    vals = struct.unpack_from('<8f', d, 480)
    return dict(fx=vals[0], fy=vals[1], cx=vals[6], cy=vals[7])
