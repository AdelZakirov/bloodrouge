// The Python side of the Blood core: text in, Score objects out. Python's stable ABI, from 3.10 on.
#define PY_SSIZE_T_CLEAN
#define Py_LIMITED_API 0x030a0000
#include <Python.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdlib.h>
#include "bloodrouge.h"

#define KINDS 64  // more types than that are left to the Python path

typedef struct {
    PyObject_HEAD
    uint64_t core;
    int stemmer;
    Py_ssize_t kinds;
    uint8_t codes[KINDS];
    PyObject *names;  // a tuple, the keys of the answers
    PyTypeObject *score;
    allocfunc make;
    PyObject *zero;
} Scorer;

static PyObject *trapped(void) {
    return PyErr_Format(PyExc_RuntimeError, "bloodrouge: the core stopped (trap %d); please report this", (int)bloodrouge_last_trap_code());
}

// Tells the core of a thread that Python made, so that it can give its memory back when the thread ends.
static void entered(void) {
    static __thread int known;
    if (!known) bloodrouge_thread_enter();
    known = 1;
}

static int opened(Scorer *s) {
    entered();
    if (s->core == 0) s->core = bloodrouge_open(s->stemmer);
    if (s->core == 0) trapped();
    return s->core != 0;
}

// After a trap the core's tables may be half written: the next call gets new ones.
static PyObject *broken(Scorer *s) {
    trapped();
    s->core = 0;
    return NULL;
}

typedef struct {
    const char *at;
    Py_ssize_t size;
    PyObject *hold;  // what to let go of afterwards, or NULL
} Text;

// 1: here it is; 0: not a plain str, for the Python path; -1: an error.
static int read_text(PyObject *o, Text *t) {
    t->hold = NULL;
    if (!PyUnicode_CheckExact(o)) return 0;
    t->at = PyUnicode_AsUTF8AndSize(o, &t->size);
    if (!t->at) {
        // half a surrogate pair is no UTF-8, but it stands between words like any other sign
        if (!PyErr_ExceptionMatches(PyExc_UnicodeEncodeError)) return -1;
        PyErr_Clear();
        t->hold = PyUnicode_AsEncodedString(o, "utf-8", "surrogatepass");
        if (!t->hold) return -1;
        char *at;
        if (PyBytes_AsStringAndSize(t->hold, &at, &t->size) < 0) return -1;
        t->at = at;
    }
    if ((uint64_t)t->size >= UINT32_MAX) {
        Py_CLEAR(t->hold);
        PyErr_SetString(PyExc_OverflowError, "bloodrouge: a text of 4 GiB or more");
        return -1;
    }
    return 1;
}

static const uint8_t *bytes(const Text *t) { return (const uint8_t *)t->at; }

// {name: Score(precision, recall, fmeasure)}. A rougeL of a text without words is made of ints, as Google's is.
static PyObject *answer(Scorer *s, const double *v, int empty) {
    PyObject *d = PyDict_New();
    if (!d) return NULL;
    for (Py_ssize_t i = 0; i < s->kinds; i++) {
        PyObject *score = s->make(s->score, 3);
        if (!score) goto fail;
        int ints = empty && s->codes[i] >= 10;
        for (int k = 0; k < 3; k++) {
            PyObject *x = ints ? Py_NewRef(s->zero) : PyFloat_FromDouble(v[3 * i + k]);
            if (!x || PyTuple_SetItem(score, k, x) < 0) {
                Py_DECREF(score);
                goto fail;
            }
        }
        int bad = PyDict_SetItem(d, PyTuple_GetItem(s->names, i), score);
        Py_DECREF(score);
        if (bad) goto fail;
    }
    return d;
fail:
    Py_DECREF(d);
    return NULL;
}

static PyObject *Scorer_score(Scorer *s, PyObject *args) {
    PyObject *target, *prediction;
    if (!PyArg_ParseTuple(args, "OO", &target, &prediction)) return NULL;
    Text t, p;
    int got = read_text(target, &t);
    if (got < 0) return NULL;
    if (got == 0) Py_RETURN_NONE;
    got = read_text(prediction, &p);
    if (got <= 0) {
        Py_XDECREF(t.hold);
        if (got < 0) return NULL;
        Py_RETURN_NONE;
    }
    PyObject *out = NULL;
    if (opened(s)) {
        double v[3 * KINDS];
        uint32_t r = bloodrouge_score(s->core, s->codes, s->kinds, bytes(&t), t.size, bytes(&p), p.size, v, 3 * s->kinds);
        out = r ? answer(s, v, r == 2) : broken(s);
    }
    Py_XDECREF(t.hold);
    Py_XDECREF(p.hold);
    return out;
}

typedef struct {
    const uint8_t *codes;
    Py_ssize_t kinds, pairs, step;
    int stemmer;
    const Text *texts;  // target, prediction, target, ...
    double *values;
    uint8_t *results;
    atomic_llong next;
    atomic_int failed;
} Batch;

static void work(Batch *b) {
    uint64_t core = bloodrouge_open(b->stemmer);
    if (!core) atomic_store(&b->failed, 1);
    while (!atomic_load_explicit(&b->failed, memory_order_relaxed)) {
        long long from = atomic_fetch_add(&b->next, b->step);
        if (from >= b->pairs) break;
        long long to = from + b->step < b->pairs ? from + b->step : b->pairs;
        for (long long i = from; i < to; i++) {
            const Text *t = b->texts + 2 * i;
            uint32_t r = bloodrouge_score(core, b->codes, b->kinds, bytes(t), t->size, bytes(t + 1), t[1].size, b->values + 3 * b->kinds * i, 3 * b->kinds);
            if (!r) {
                atomic_store(&b->failed, 1);
                core = 0;
                break;
            }
            b->results[i] = r == 2;
        }
    }
    if (core) bloodrouge_close(core);
}

static void *helper(void *batch) {
    bloodrouge_thread_enter();
    work(batch);
    bloodrouge_thread_leave();
    return NULL;
}

// score_batch(targets, predictions, threads): two tuples of the same length. None if a text is not a plain str.
static PyObject *Scorer_score_batch(Scorer *s, PyObject *args) {
    PyObject *targets, *predictions, *out = NULL;
    Py_ssize_t threads;
    if (!PyArg_ParseTuple(args, "O!O!n", &PyTuple_Type, &targets, &PyTuple_Type, &predictions, &threads)) return NULL;
    Py_ssize_t n = PyTuple_Size(targets), got = 0;
    if (PyTuple_Size(predictions) != n) return PyErr_Format(PyExc_ValueError, "two tuples of one length");
    Text *texts = calloc(2 * n + 1, sizeof(Text));
    double *values = malloc((3 * s->kinds * n + 1) * sizeof(double));
    uint8_t *results = calloc(n + 1, 1);
    pthread_t *ids = NULL;
    if (!texts || !values || !results) {
        PyErr_NoMemory();
        goto done;
    }
    for (; got < 2 * n; got++) {
        int r = read_text(PyTuple_GetItem(got % 2 ? predictions : targets, got / 2), texts + got);
        if (r == 0) out = Py_NewRef(Py_None);
        if (r <= 0) goto done;
    }
    // a thread is worth starting for some dozens of pairs
    if (threads > n / 16 + 1) threads = n / 16 + 1;
    if (threads < 1) threads = 1;
    Batch b = {.codes = s->codes, .kinds = s->kinds, .pairs = n, .stemmer = s->stemmer, .texts = texts, .values = values, .results = results};
    b.step = n / (threads * 16) + 1;
    if (b.step > 64) b.step = 64;
    ids = calloc(threads, sizeof(pthread_t));
    if (!ids) {
        PyErr_NoMemory();
        goto done;
    }
    entered();
    Py_BEGIN_ALLOW_THREADS
    Py_ssize_t started = 1;
    while (started < threads && pthread_create(&ids[started], NULL, helper, &b) == 0) started++;
    // with a scorer of its own, for another Python thread may be using this one
    work(&b);
    for (Py_ssize_t i = 1; i < started; i++) pthread_join(ids[i], NULL);
    Py_END_ALLOW_THREADS
    if (atomic_load(&b.failed)) {
        PyErr_SetString(PyExc_RuntimeError, "bloodrouge: the core stopped in a batch; please report this");
        goto done;
    }
    out = PyList_New(n);
    for (Py_ssize_t i = 0; out && i < n; i++) {
        PyObject *d = answer(s, values + 3 * s->kinds * i, results[i]);
        if (!d || PyList_SetItem(out, i, d) < 0) Py_CLEAR(out);
    }
done:
    if (texts) for (Py_ssize_t i = 0; i < got; i++) Py_XDECREF(texts[i].hold);
    free(texts);
    free(values);
    free(results);
    free(ids);
    return out;
}

// score_ids(size, target, target_ends, prediction, prediction_ends): bytes of 32-bit numbers, see core/ffi.blood.
static PyObject *Scorer_score_ids(Scorer *s, PyObject *args) {
    const char *at[4];
    Py_ssize_t n[4];
    unsigned int size;
    if (!PyArg_ParseTuple(args, "Iy#y#y#y#", &size, at, n, at + 1, n + 1, at + 2, n + 2, at + 3, n + 3)) return NULL;
    if (!opened(s)) return NULL;
    double v[3 * KINDS];
#define NUMBERS(i) (const uint32_t *)at[i], n[i] / 4
    uint32_t r = bloodrouge_ids(s->core, s->codes, s->kinds, size, NUMBERS(0), NUMBERS(1), NUMBERS(2), NUMBERS(3), v, 3 * s->kinds);
    return r ? answer(s, v, r == 2) : broken(s);
}

// words(text): the words of a str as they are compared, in one str with a space after each.
static PyObject *Scorer_words(Scorer *s, PyObject *text) {
    Text t;
    int got = read_text(text, &t);
    if (got < 0) return NULL;
    if (got == 0) return PyErr_Format(PyExc_TypeError, "a str, please");
    PyObject *out = NULL;
    uint8_t *room = malloc(t.size + 1);
    if (!room) PyErr_NoMemory();
    else if (opened(s)) {
        uint64_t n = bloodrouge_words(s->core, bytes(&t), t.size, room, t.size + 1);
        out = n ? PyUnicode_FromStringAndSize((char *)room, n - 1) : broken(s);
    }
    free(room);
    Py_XDECREF(t.hold);
    return out;
}

static PyObject *Scorer_new(PyTypeObject *type, PyObject *args, PyObject *kw) {
    (void)kw;
    PyObject *names, *score;
    const char *codes;
    Py_ssize_t kinds;
    int stemmer;
    if (!PyArg_ParseTuple(args, "O!y#pO!", &PyTuple_Type, &names, &codes, &kinds, &stemmer, &PyType_Type, &score)) return NULL;
    Scorer *s = NULL;
    if (kinds > KINDS || kinds != PyTuple_Size(names) || !PyType_IsSubtype((PyTypeObject *)score, &PyTuple_Type)) PyErr_SetString(PyExc_ValueError, "names, codes and a kind of tuple");
    else s = (Scorer *)((allocfunc)PyType_GetSlot(type, Py_tp_alloc))(type, 0);
    if (s) {
        memcpy(s->codes, codes, kinds);
        s->kinds = kinds;
        s->stemmer = stemmer;
        s->names = Py_NewRef(names);
        s->score = (PyTypeObject *)Py_NewRef(score);
        s->make = (allocfunc)PyType_GetSlot(s->score, Py_tp_alloc);
        s->zero = PyLong_FromLong(0);
    }
    return (PyObject *)s;
}

static void Scorer_dealloc(Scorer *s) {
    PyTypeObject *type = Py_TYPE(s);
    if (s->core) bloodrouge_close(s->core);
    Py_XDECREF(s->names);
    Py_XDECREF(s->score);
    Py_XDECREF(s->zero);
    ((freefunc)PyType_GetSlot(type, Py_tp_free))(s);
    Py_DECREF(type);
}

// resample(rows, chosen, n, sums, samples): the addresses of arrays of n by 3 doubles, samples by n int64 below n, and
// samples by 3 doubles. Only scoring.py calls it, with arrays it has just made.
static PyObject *resample(PyObject *module, PyObject *args) {
    (void)module;
    unsigned long long rows, chosen, sums;
    Py_ssize_t n, samples;
    if (!PyArg_ParseTuple(args, "KKnKn", &rows, &chosen, &n, &sums, &samples)) return NULL;
    entered();
    uint32_t r;
    Py_BEGIN_ALLOW_THREADS
    r = bloodrouge_resample((const double *)rows, 3 * n, (const int64_t *)chosen, samples * n, n, (double *)sums, 3 * samples);
    Py_END_ALLOW_THREADS
    if (!r) return trapped();
    Py_RETURN_NONE;
}

static PyMethodDef scorer_methods[] = {
    {"score", (PyCFunction)Scorer_score, METH_VARARGS, NULL},
    {"score_batch", (PyCFunction)Scorer_score_batch, METH_VARARGS, NULL},
    {"score_ids", (PyCFunction)Scorer_score_ids, METH_VARARGS, NULL},
    {"words", (PyCFunction)Scorer_words, METH_O, NULL},
    {0},
};
static PyType_Slot scorer_slots[] = {{Py_tp_new, Scorer_new}, {Py_tp_dealloc, Scorer_dealloc}, {Py_tp_methods, scorer_methods}, {0}};
static PyType_Spec scorer_spec = {"bloodrouge._core.Scorer", sizeof(Scorer), 0, Py_TPFLAGS_DEFAULT, scorer_slots};

static int start(PyObject *m) {
    __builtin_cpu_init();
    if (!__builtin_cpu_supports("avx2") || !__builtin_cpu_supports("bmi2") || !__builtin_cpu_supports("fma")) {
        PyErr_SetString(PyExc_ImportError, "bloodrouge needs a processor with AVX2, BMI2 and FMA (x86-64-v3, from about 2013 on)");
        return -1;
    }
    PyObject *type = PyType_FromSpec(&scorer_spec);
    int bad = !type || PyModule_AddObjectRef(m, "Scorer", type) < 0;
    Py_XDECREF(type);
    return bad ? -1 : 0;
}

static PyMethodDef methods[] = {{"resample", resample, METH_VARARGS, NULL}, {0}};
static PyModuleDef_Slot slots[] = {{Py_mod_exec, start}, {0}};
static PyModuleDef module = {PyModuleDef_HEAD_INIT, "bloodrouge._core", NULL, 0, methods, slots, NULL, NULL, NULL};
PyMODINIT_FUNC PyInit__core(void) { return PyModuleDef_Init(&module); }
