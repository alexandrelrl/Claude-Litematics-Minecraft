"""NBT minimal, sans dependance. Les types sont conserves pour relire puis reecrire un fichier a l'identique."""
import gzip
import struct
import sys
from array import array


class Byte(int): pass
class Short(int): pass
class Int(int): pass
class Long(int): pass
class Float(float): pass
class Double(float): pass
class ByteArray(bytes): pass
class IntArray(list): pass
class LongArray(list): pass


class List(list):
    def __init__(s, items=(), tag=None):
        super().__init__(items)
        s.tag = tag


_NUM = {1: (Byte, ">b"), 2: (Short, ">h"), 3: (Int, ">i"), 4: (Long, ">q"), 5: (Float, ">f"), 6: (Double, ">d")}
_IDS = {Byte: 1, Short: 2, Int: 3, Long: 4, Float: 5, Double: 6, ByteArray: 7, str: 8, List: 9, dict: 10, IntArray: 11, LongArray: 12}


def _tag(v):
    t = _IDS.get(type(v))
    if t is None:
        if isinstance(v, bool):
            return 1
        if isinstance(v, int):
            return 3
        if isinstance(v, float):
            return 6
        if isinstance(v, list):
            return 9
        raise TypeError(f"type NBT non gere : {type(v)}")
    return t


def _bulk(code, seq):
    a = array(code, seq)
    if sys.byteorder == "little":
        a.byteswap()
    return a.tobytes()


def _write(o, v, t):
    if t in _NUM:
        o.append(struct.pack(_NUM[t][1], v))
    elif t == 7:
        o.append(struct.pack(">i", len(v)) + v)
    elif t == 8:
        b = v.encode("utf-8")
        o.append(struct.pack(">H", len(b)) + b)
    elif t == 9:
        et = getattr(v, "tag", None) or (_tag(v[0]) if v else 0)
        o.append(struct.pack(">bi", et if v else 0, len(v)))
        for x in v:
            _write(o, x, et)
    elif t == 10:
        for k, x in v.items():
            b = k.encode("utf-8")
            xt = _tag(x)
            o.append(struct.pack(">bH", xt, len(b)) + b)
            _write(o, x, xt)
        o.append(b"\0")
    elif t == 11:
        o.append(struct.pack(">i", len(v)) + _bulk("i", v))
    elif t == 12:
        o.append(struct.pack(">i", len(v)) + (v.raw if hasattr(v, "raw") else _bulk("q", v)))


def dumps(root):
    o = [b"\x0a\0\0"]
    _write(o, root, 10)
    return gzip.compress(b"".join(o), 9)


def loads(raw):
    buf = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw
    pos = 0

    def num(f):
        nonlocal pos
        v = struct.unpack_from(f, buf, pos)[0]
        pos += struct.calcsize(f)
        return v

    def text():
        nonlocal pos
        n = num(">H")
        s = buf[pos:pos + n].decode("utf-8", "replace")
        pos += n
        return s

    def read(t):
        nonlocal pos
        if t in _NUM:
            return _NUM[t][0](num(_NUM[t][1]))
        if t == 8:
            return text()
        if t == 9:
            et, n = num(">b"), num(">i")
            return List([read(et) for _ in range(n)], et)
        if t == 10:
            d = {}
            while True:
                k = num(">b")
                if not k:
                    return d
                name = text()
                d[name] = read(k)
        n = num(">i")
        if t == 7:
            pos += n
            return ByteArray(buf[pos - n:pos])
        code, size, cls = ("i", 4, IntArray) if t == 11 else ("q", 8, LongArray)
        a = array(code)
        a.frombytes(buf[pos:pos + n * size])
        if sys.byteorder == "little":
            a.byteswap()
        pos += n * size
        return cls(a)

    if num(">b") != 10:
        raise ValueError("Ce fichier n'est pas du NBT valide.")
    text()
    return read(10)
