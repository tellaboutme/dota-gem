/* The slow loops of gems.py for this computer: refit.py builds this file once for the Python that runs it. Whatever is odd here gives None, and then the Python code
   beside it does the whole work and says what is wrong; it is also all there is on Windows, macOS and without gcc. Both must give the same bytes (test/test_skins.py). */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdint.h>
#include <string.h>

/* ---- a block of Valve's into a tree: gems.Tree.read() */
typedef struct { Py_ssize_t p[4], end[4]; } Half;      /* how far each size (1, 2, 4, 8 bytes) has been read, and where it ends */
typedef struct {
    const uint8_t *d; Py_ssize_t size, at, obj, objs; Half h[2]; int now, five, two, blobs, low, odd; PyObject *words, *flagged, *raw;
} In;

static PyObject *odd(In *s) { s->odd = 1; return NULL; }
static PyObject *flag_name;

static int kind(In *s, int *t, int *mark) {
    if (s->at >= s->size) { s->odd = 1; return -1; }
    int x = s->d[s->at++]; *mark = 0;
    if (x & 0x80) { if (s->at >= s->size) { s->odd = 1; return -1; } *mark = s->d[s->at++]; }
    *t = x & s->low; return 0;
}

static const uint8_t *take(In *s, int w, Py_ssize_t n) {      /* n numbers of 1 << w bytes */
    Half *h = &s->h[s->now]; Py_ssize_t at = h->p[w];
    if (n < 0 || n > (h->end[w] - at) >> w) { s->odd = 1; return NULL; }
    h->p[w] = at + (n << w); return s->d + at;
}

static int whole(In *s, int32_t *v) { const uint8_t *q = take(s, 2, 1); if (!q) return -1; memcpy(v, q, 4); return 0; }

static PyObject *fixed(int t) {
    switch (t) {
        case 1: Py_RETURN_NONE; case 13: Py_RETURN_TRUE; case 14: Py_RETURN_FALSE;
        case 15: case 26: return PyLong_FromLong(0); case 16: case 27: return PyLong_FromLong(1);
        case 17: return PyFloat_FromDouble(0.0); case 18: return PyFloat_FromDouble(1.0);
    }
    return NULL;
}
static int is_fixed(int t) { return t == 1 || (t >= 13 && t <= 18) || t == 26 || t == 27; }
static int width(In *s, int t) { switch (t) { case 19: case 11: case 12: return 2; case 5: case 3: case 4: return 3; case 2: case 22: case 23: return 0; case 20: case 21: return s->two ? 1 : 2; } return -1; }

static PyObject *number(In *s, int t, int w, const uint8_t *q) {
    int32_t i; uint32_t u; int64_t l; uint64_t ul; float f; double g; int16_t h; uint16_t uh;
    switch (t) {
        case 19: memcpy(&f, q, 4); return PyFloat_FromDouble(f);
        case 11: memcpy(&i, q, 4); return PyLong_FromLong(i);
        case 12: memcpy(&u, q, 4); return PyLong_FromUnsignedLong(u);
        case 5: memcpy(&g, q, 8); return PyFloat_FromDouble(g);
        case 3: memcpy(&l, q, 8); return PyLong_FromLongLong(l);
        case 4: memcpy(&ul, q, 8); return PyLong_FromUnsignedLongLong(ul);
        case 2: return PyBool_FromLong(*q != 0);
        case 22: return PyLong_FromLong((int8_t)*q);
        case 23: return PyLong_FromLong(*q);
        case 20: if (w == 1) { memcpy(&h, q, 2); return PyLong_FromLong(h); } memcpy(&i, q, 4); return PyLong_FromLong(i);
        case 21: if (w == 1) { memcpy(&uh, q, 2); return PyLong_FromLong(uh); } memcpy(&i, q, 4); return PyLong_FromLong(i);
    }
    return odd(s);
}

static PyObject *one(In *s, int t, int mark);

static PyObject *many(In *s, Py_ssize_t n, int t, int mark) {
    int w = is_fixed(t) ? -1 : width(s, t); const uint8_t *q = NULL;
    if (n < 0) return odd(s);
    if (w >= 0) { if (mark) return odd(s); if (!(q = take(s, w, n))) return NULL; }
    else if (n > s->size) return odd(s);
    PyObject *l = PyList_New(n); if (!l) return NULL;
    for (Py_ssize_t i = 0; i < n; i++) {
        PyObject *v = q ? number(s, t, w, q + (i << w)) : one(s, t, mark);
        if (!v) { Py_DECREF(l); return NULL; }
        PyList_SET_ITEM(l, i, v);
    }
    return l;
}

static PyObject *one(In *s, int t, int mark) {
    int32_t n;
    if (is_fixed(t)) return fixed(t);
    if (t == 6) {
        if (whole(s, &n)) return NULL;
        if (n >= PyList_GET_SIZE(s->words)) return odd(s);
        PyObject *v = n >= 0 ? Py_NewRef(PyList_GET_ITEM(s->words, n)) : PyUnicode_FromStringAndSize("", 0);
        if (v && mark) {
            if (mark != 1 && mark != 2 && !s->blobs) { Py_DECREF(v); return odd(s); }
            PyObject *f = PyObject_CallOneArg(s->flagged, v), *m = PyLong_FromLong(mark); Py_DECREF(v); v = f;
            if (!v || !m || PyObject_SetAttr(v, flag_name, m)) { Py_XDECREF(m); Py_XDECREF(v); return NULL; }
            Py_DECREF(m);
        }
        return v;
    }
    if (t == 9) {
        if (mark) return odd(s);
        if (s->five) { if (!s->objs) return odd(s); uint32_t u; memcpy(&u, s->d + s->obj, 4); s->obj += 4; s->objs--; if (u > INT32_MAX) return odd(s); n = (int32_t)u; }
        else if (whole(s, &n)) return NULL;
        PyObject *o = PyDict_New(); if (!o) return NULL;
        if (Py_EnterRecursiveCall("")) { Py_DECREF(o); return NULL; }
        for (; n > 0; n--) {
            int32_t k; PyObject *v; int bad;
            if (whole(s, &k)) goto out;
            if (k < 0 || k >= PyList_GET_SIZE(s->words)) { s->odd = 1; goto out; }
            if (kind(s, &t, &mark) || !(v = one(s, t, mark))) goto out;
            bad = PyDict_SetItem(o, PyList_GET_ITEM(s->words, k), v); Py_DECREF(v);
            if (bad) goto out;
        }
        Py_LeaveRecursiveCall(); return o;
        out: Py_LeaveRecursiveCall(); Py_DECREF(o); return NULL;
    }
    if (t == 8 || t == 10 || t == 24 || t == 25) {
        if (mark) return odd(s);
        if (t == 8 || t == 10) { if (whole(s, &n)) return NULL; }
        else { const uint8_t *q = take(s, 0, 1); if (!q) return NULL; n = *q; }
        if (Py_EnterRecursiveCall("")) return NULL;
        PyObject *l = NULL; int k;
        if (t == 8) {
            if (n > s->size) { s->odd = 1; goto end; }
            if (!(l = PyList_New(0))) goto end;
            for (; n > 0; n--) {
                PyObject *v; int bad;
                if (kind(s, &k, &mark) || !(v = one(s, k, mark))) { Py_CLEAR(l); goto end; }
                bad = PyList_Append(l, v); Py_DECREF(v);
                if (bad) { Py_CLEAR(l); goto end; }
            }
        } else if (!kind(s, &k, &mark)) {
            if (t == 25 && s->five) { s->now ^= 1; l = many(s, n, k, mark); s->now ^= 1; }
            else l = many(s, n, k, mark);
        }
        end: Py_LeaveRecursiveCall(); return l;
    }
    if (t == 7) {
        if (s->blobs) return Py_NewRef(s->raw);
        if (whole(s, &n)) return NULL;
        const uint8_t *q = take(s, 0, n); return q ? PyBytes_FromStringAndSize((const char *)q, n) : NULL;
    }
    int w = width(s, t);
    if (w < 0 || mark) return odd(s);
    const uint8_t *q = take(s, w, 1); return q ? number(s, t, w, q) : NULL;
}

static int half(In *s, Half *h, Py_ssize_t c1, Py_ssize_t c2, Py_ssize_t c4, Py_ssize_t c8, Py_ssize_t end) {      /* the same lists as part() of the Python code */
    Py_ssize_t n[4] = {0, (c4 - c2) >> 1, (c8 - c4) >> 2, (end - c8) >> 3}, at[4] = {c1, c2, c4, c8};
    for (int w = 0; w < 4; w++) {
        if (at[w] < 0) return -1;
        h->p[w] = at[w]; h->end[w] = w ? at[w] + ((n[w] > 0 ? n[w] : 0) << w) : s->size;
        if (h->end[w] > s->size && (!w || n[w] > 0)) return -1;
    }
    return 0;
}

/* read(block, words, low, blobs, two, (c1, c2, c4, c8, end), the other half or None, t, obj, objs, Flagged, RAW) -> (tree, where the types end) or None */
static PyObject *f_read(PyObject *self, PyObject *args) {
    Py_buffer b; In s = {0}; Py_ssize_t a[5], c[5] = {0}; PyObject *more, *tree = NULL, *out = NULL; int t, mark;
    if (!PyArg_ParseTuple(args, "y*O!iii(nnnnn)OnnnOO", &b, &PyList_Type, &s.words, &s.low, &s.blobs, &s.two, a, a + 1, a + 2, a + 3, a + 4, &more, &s.at, &s.obj, &s.objs, &s.flagged, &s.raw)) return NULL;
    s.d = b.buf; s.size = b.len; s.five = more != Py_None;
    if (s.five && !PyArg_ParseTuple(more, "nnnnn", c, c + 1, c + 2, c + 3, c + 4)) goto done;
    if (s.at < 0 || half(&s, &s.h[0], a[0], a[1], a[2], a[3], a[4]) || (s.five && (half(&s, &s.h[1], c[0], c[1], c[2], c[3], c[4]) || s.obj < 0 || s.objs < 0 || s.obj > s.size || s.objs > (s.size - s.obj) / 4))) s.odd = 1;
    else if (!kind(&s, &t, &mark)) tree = one(&s, t, mark);
    if (tree) { out = Py_BuildValue("On", tree, s.at); Py_DECREF(tree); }
    else if (s.odd && !PyErr_Occurred()) out = Py_NewRef(Py_None);
    done: PyBuffer_Release(&b); return out;
}

/* ---- a tree into the lists of a block: gems.write() */
typedef struct { uint8_t *b; size_t n, room; } Buf;
static int add(Buf *o, const void *q, size_t n) {
    if (o->n + n > o->room) { size_t r = (o->n + n) * 2 + 1024; uint8_t *b = PyMem_Realloc(o->b, r); if (!b) { PyErr_NoMemory(); return -1; } o->b = b; o->room = r; }
    memcpy(o->b + o->n, q, n); o->n += n; return 0;
}
typedef struct { Buf ints, eight, types; PyObject *names, *lumps, *flagged, *raw; Py_ssize_t dicts, lists; int odd; } Out;
static int put_kind(Out *o, int t) { uint8_t c = t; return add(&o->types, &c, 1); }
static int put_whole(Out *o, Py_ssize_t v) { int32_t i = (int32_t)v; if (v > INT32_MAX) { o->odd = 1; return -1; } return add(&o->ints, &i, 4); }
static int put_name(Out *o, PyObject *k) {
    PyObject *v = PyDict_GetItemWithError(o->names, k);
    if (v) return put_whole(o, PyLong_AsSsize_t(v));
    if (PyErr_Occurred()) return -1;
    Py_ssize_t n = PyDict_GET_SIZE(o->names); PyObject *i = PyLong_FromSsize_t(n); int bad = !i || PyDict_SetItem(o->names, k, i); Py_XDECREF(i); return bad ? -1 : put_whole(o, n);
}
static int put_text(Out *o, PyObject *v) { return PyUnicode_GET_LENGTH(v) ? put_name(o, v) : put_whole(o, -1); }
#define strange(o) ((o)->odd = 1, -1)

static int put(Out *o, PyObject *v) {
    PyTypeObject *c = Py_TYPE(v);
    if (c == &PyFloat_Type) { double g = PyFloat_AS_DOUBLE(v); return g == 0.0 ? put_kind(o, 17) : g == 1.0 ? put_kind(o, 18) : put_kind(o, 5) || add(&o->eight, &g, 8) ? -1 : 0; }
    if (c == &PyUnicode_Type) return put_kind(o, 6) || put_text(o, v) ? -1 : 0;
    if (c == &PyLong_Type) {
        int over; long long i = PyLong_AsLongLongAndOverflow(v, &over);
        if (over < 0) return strange(o);
        if (over) { unsigned long long u = PyLong_AsUnsignedLongLong(v); if (PyErr_Occurred()) { PyErr_Clear(); return strange(o); } return put_kind(o, 4) || add(&o->eight, &u, 8) ? -1 : 0; }
        return i == 0 || i == 1 ? put_kind(o, 15 + (int)i) : put_kind(o, 3) || add(&o->eight, &i, 8) ? -1 : 0;
    }
    if (c == &PyDict_Type) {
        Py_ssize_t at = 0; PyObject *k, *x; o->dicts++;
        if (put_kind(o, 9) || put_whole(o, PyDict_GET_SIZE(v)) || Py_EnterRecursiveCall("")) return -1;
        while (PyDict_Next(v, &at, &k, &x)) {
            if (Py_TYPE(k) != &PyUnicode_Type) { Py_LeaveRecursiveCall(); return strange(o); }
            if (put_name(o, k) || put(o, x)) { Py_LeaveRecursiveCall(); return -1; }
        }
        Py_LeaveRecursiveCall(); return 0;
    }
    if (c == &PyList_Type) {
        o->lists++;
        if (put_kind(o, 8) || put_whole(o, PyList_GET_SIZE(v)) || Py_EnterRecursiveCall("")) return -1;
        for (Py_ssize_t i = 0; i < PyList_GET_SIZE(v); i++) if (put(o, PyList_GET_ITEM(v, i))) { Py_LeaveRecursiveCall(); return -1; }
        Py_LeaveRecursiveCall(); return 0;
    }
    if (v == Py_True || v == Py_False) return put_kind(o, v == Py_True ? 13 : 14);
    if (v == Py_None) return put_kind(o, 1);
    if (v == o->raw) return put_kind(o, 7);
    if ((PyObject *)c == o->flagged) {
        PyObject *f = PyObject_GetAttr(v, flag_name); if (!f) return -1;
        long m = PyLong_CheckExact(f) ? PyLong_AsLong(f) : -1; Py_DECREF(f);
        if (m < 0 || m > 255) { PyErr_Clear(); return strange(o); }
        if (m ? put_kind(o, 0x86) || put_kind(o, (int)m) : put_kind(o, 6)) return -1;
        PyObject *plain = PyObject_Str(v); if (!plain) return -1;
        int bad = put_text(o, plain); Py_DECREF(plain); return bad;
    }
    if (c == &PyBytes_Type) return put_kind(o, 7) || PyList_Append(o->lumps, v) ? -1 : 0;
    return strange(o);
}

/* write(tree, Flagged, RAW or None when no raw bytes are there) -> (the whole numbers, the wide ones, names and types, how many names, how many wide ones, {..}, [..], raw bytes) or None */
static PyObject *f_write(PyObject *self, PyObject *args) {
    PyObject *tree, *res = NULL, *k, *x; Out o = {0}; Py_ssize_t at = 0; Buf text = {0}; uint32_t n = 0;
    if (!PyArg_ParseTuple(args, "OOO", &tree, &o.flagged, &o.raw)) return NULL;
    if (o.raw == Py_None) o.raw = NULL;
    if (!(o.names = PyDict_New()) || !(o.lumps = PyList_New(0)) || add(&o.ints, &n, 4)) goto done;
    if (put(&o, tree)) { if (o.odd && !PyErr_Occurred()) res = Py_NewRef(Py_None); goto done; }
    n = (uint32_t)PyDict_GET_SIZE(o.names); memcpy(o.ints.b, &n, 4);
    while (PyDict_Next(o.names, &at, &k, &x)) {
        Py_ssize_t z; const char *q = PyUnicode_AsUTF8AndSize(k, &z); int bad;
        if (q) bad = add(&text, q, z + 1);
        else { PyErr_Clear(); PyObject *e = PyUnicode_AsEncodedString(k, "utf-8", "surrogateescape"); if (!e) goto done; bad = add(&text, PyBytes_AS_STRING(e), PyBytes_GET_SIZE(e) + 1); Py_DECREF(e); }
        if (bad) goto done;
    }
    if (add(&text, o.types.b, o.types.n)) goto done;
    res = Py_BuildValue("y#y#y#nnnnO", o.ints.b, (Py_ssize_t)o.ints.n, o.eight.b ? (char *)o.eight.b : "", (Py_ssize_t)o.eight.n, text.b, (Py_ssize_t)text.n, (Py_ssize_t)n, (Py_ssize_t)(o.eight.n / 8), o.dicts, o.lists, o.lumps);
    done: PyMem_Free(o.ints.b); PyMem_Free(o.eight.b); PyMem_Free(o.types.b); PyMem_Free(text.b); Py_XDECREF(o.names); Py_XDECREF(o.lumps); return res;
}

/* nodes(o) -> every {..} inside o, from the outside in: gems.nodes() */
static int walk(PyObject *o, PyObject *l) {
    int bad = 0;
    if (Py_TYPE(o) == &PyDict_Type) {
        Py_ssize_t at = 0; PyObject *k, *x;
        if (PyList_Append(l, o) || Py_EnterRecursiveCall("")) return -1;
        while (!bad && PyDict_Next(o, &at, &k, &x)) if (Py_TYPE(x) == &PyDict_Type || Py_TYPE(x) == &PyList_Type) bad = walk(x, l);
        Py_LeaveRecursiveCall();
    } else if (Py_TYPE(o) == &PyList_Type) {
        if (Py_EnterRecursiveCall("")) return -1;
        for (Py_ssize_t i = 0; !bad && i < PyList_GET_SIZE(o); i++) { PyObject *x = PyList_GET_ITEM(o, i); if (Py_TYPE(x) == &PyDict_Type || Py_TYPE(x) == &PyList_Type) bad = walk(x, l); }
        Py_LeaveRecursiveCall();
    }
    return bad;
}
static PyObject *f_nodes(PyObject *self, PyObject *o) { PyObject *l = PyList_New(0); if (l && walk(o, l)) Py_CLEAR(l); return l; }

/* folders(list of a package) -> {ending: numbers of 64 bits, check sum of a folder << 32 | where its files begin}: skins.folders() */
static uint32_t crcs[256];
static PyObject *f_folders(PyObject *self, PyObject *o) {
    Py_buffer b; Buf l = {0}; PyObject *out = NULL; size_t i = 0, e;
    if (PyObject_GetBuffer(o, &b, PyBUF_SIMPLE)) return NULL;
    const uint8_t *t = b.buf, *q; size_t z = b.len;
#define END if (i >= z || !(q = memchr(t + i, 0, z - i))) { PyErr_SetString(PyExc_ValueError, "the list ends too early"); goto done; } e = q - t
    if (!(out = PyDict_New())) goto done;
    for (;;) {
        END; if (e == i) break;
        size_t ext = i, extn = e - i; l.n = 0;
        for (i = e + 1;;) {
            END; if (e == i) break;
            uint32_t c = 0xffffffff; for (; i < e; i++) c = crcs[(c ^ t[i]) & 255] ^ c >> 8;
            i = e + 1; uint64_t v = (uint64_t)(c ^ 0xffffffff) << 32 | i;
            if (add(&l, &v, 8)) goto done;
            for (;;) { END; if (e == i) break; if (e + 7 > z) { PyErr_SetString(PyExc_ValueError, "the list ends too early"); goto done; } i = e + 19 + (t[e + 5] | t[e + 6] << 8); }
            i++;
        }
        i++;
        PyObject *k = PyUnicode_DecodeUTF8((const char *)t + ext, extn, "replace"), *v = PyBytes_FromStringAndSize((char *)l.b, l.n); int bad = !k || !v || PyDict_SetItem(out, k, v); Py_XDECREF(k); Py_XDECREF(v);
        if (bad) goto done;
    }
    done: PyMem_Free(l.b); PyBuffer_Release(&b); if (PyErr_Occurred()) Py_CLEAR(out); return out;
}

/* dyed(picture, where its blocks begin, bytes in a block, the new colours, two numbers of 16 bits for each block; or one for each of the 65536 colours there are, and True) -> the picture: gems.dyed() */
static PyObject *f_dyed(PyObject *self, PyObject *args) {
    Py_buffer b, c; Py_ssize_t from, step; int all = 0; PyObject *out = NULL;
    if (!PyArg_ParseTuple(args, "y*nny*|p", &b, &from, &step, &c, &all)) return NULL;
    Py_ssize_t n = (step == 8 || step == 16) && from >= 0 && from <= b.len ? (b.len - from) / step : -1;
    if (n < 0 || (b.len - from) % step || c.len != (all ? 131072 : n * 4)) { PyErr_SetString(PyExc_ValueError, "the colours do not fit the picture"); goto done; }
    if (!(out = PyBytes_FromStringAndSize(b.buf, b.len))) goto done;
    uint8_t *q = (uint8_t *)PyBytes_AS_STRING(out) + from + step - 8; const uint16_t *w = c.buf;
    for (; n--; q += step) {
        uint16_t old[2], new[2]; uint32_t pick;
        memcpy(old, q, 4);
        if (all) { new[0] = w[old[0]]; new[1] = w[old[1]]; } else { new[0] = *w++; new[1] = *w++; }
        if (step == 8) {                                 /* here the order of the two colours says whether the block can be transparent */
            memcpy(&pick, q + 4, 4);
            int solid = old[0] > old[1], turn = solid ? new[0] < new[1] : new[0] > new[1];
            if (solid && new[0] == new[1]) pick = 0;
            else if (turn) { uint16_t x = new[0]; new[0] = new[1]; new[1] = x; pick = solid ? pick ^ 0x55555555 : pick ^ (~pick >> 1 & 0x55555555); }
            memcpy(q + 4, &pick, 4);
        }
        memcpy(q, new, 4);
    }
    done: PyBuffer_Release(&b); PyBuffer_Release(&c); return out;
}

/* alpha(blocks of DXT5) -> for each block how much light its alpha gives, the mean of its 16 points and the brightest one in halves, as numbers of 64 bits. Added up in the order numpy does it: gems.light() */
static PyObject *f_alpha(PyObject *self, PyObject *o) {
    Py_buffer b; if (PyObject_GetBuffer(o, &b, PyBUF_SIMPLE)) return NULL;
    Py_ssize_t n = b.len / 16; PyObject *out = PyBytes_FromStringAndSize(NULL, n * 8); const uint8_t *q = b.buf; uint64_t was = 0, x; double got = 0, v[8], r[8];
    if (out) for (Py_ssize_t i = 0; i < n; i++, q += 16) {
        memcpy(&x, q, 8);
        if (!i || x != was) {
            int a = x & 255, z = x >> 8 & 255; uint64_t bits = x >> 16; double most = 0; was = x;
            v[0] = a; v[1] = z;
            for (int k = 2; k < 8; k++) v[k] = a > z ? ((8 - k) * a + (k - 1) * z) / 7.0 : k < 6 ? ((6 - k) * a + (k - 1) * z) / 5.0 : k == 7 ? 255 : 0;
            for (int k = 0; k < 8; k++) v[k] /= 255;
            for (int k = 0; k < 16; k++, bits >>= 3) { double y = v[bits & 7]; if (k < 8) r[k] = y; else r[k - 8] += y; if (y > most) most = y; }
            got = ((((r[0] + r[1]) + (r[2] + r[3])) + ((r[4] + r[5]) + (r[6] + r[7]))) / 16 + most) / 2;
        }
        memcpy(PyBytes_AS_STRING(out) + 8 * i, &got, 8);
    }
    PyBuffer_Release(&b); return out;
}

static PyMethodDef how[] = {{"read", f_read, METH_VARARGS, NULL}, {"write", f_write, METH_VARARGS, NULL}, {"nodes", f_nodes, METH_O, NULL}, {"folders", f_folders, METH_O, NULL}, {"dyed", f_dyed, METH_VARARGS, NULL}, {"alpha", f_alpha, METH_O, NULL}, {NULL}};
static struct PyModuleDef def = {PyModuleDef_HEAD_INIT, "fast", NULL, -1, how};
PyMODINIT_FUNC PyInit_fast(void) {
    for (uint32_t i = 0; i < 256; i++) { uint32_t c = i; for (int k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ c >> 1 : c >> 1; crcs[i] = c; }
    flag_name = PyUnicode_InternFromString("flag"); return PyModule_Create(&def);
}
