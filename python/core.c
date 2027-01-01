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
#define LONG 100000  // from so many bytes on a pair takes long enough to let other threads of Python run

// What must be in a dict for the words still to be those of the core; `was` is None for nothing.
#define PARTS 6
typedef struct {
    PyObject *at, *name, *was;
} Part;

typedef struct {
    PyObject_HEAD
    uint64_t core;
    int stemmer;
    Py_ssize_t kinds;
    uint8_t codes[KINDS];
    PyObject *names;  // a tuple, the keys of the answers
    PyObject *tokenizer, *split;  // what the scorer was made for, besides the names
    PyObject *parts;  // a tuple of PARTS tuples, from tokenizers.py
    Part part[PARTS];  // the same, unpacked
    PyObject *name, *tokenize;  // and the same for this method of the tokenizer's class
    PyTypeObject *score;
    newfunc make;
    PyObject *zero;
} Scorer;

#define NO_MEMORY 7  // the code of Blood's trap for that

static PyObject *stopped(int code) {
    if (code == NO_MEMORY) return PyErr_NoMemory();
    return PyErr_Format(PyExc_RuntimeError, "bloodrouge: the core stopped (trap %d); please report this", code);
}

static PyObject *trapped(void) { return stopped((int)bloodrouge_last_trap_code()); }

// Tells the core of a thread that Python made, so that it can give its memory back when the thread ends.
static void entered(void) {
    static __thread int known;
    if (!known) bloodrouge_thread_enter();
    known = 1;
}

// The scorer's core, or a new one if another thread has it; 0 if there is no memory. Who takes it gives it back, but not
// after a trap, for then its tables may be half written.
static uint64_t take(Scorer *s) {
    entered();
    uint64_t core = s->core;
    s->core = 0;
    return core ? core : bloodrouge_open(s->stemmer);
}

static void give_back(Scorer *s, uint64_t core, int grown) {
    if (!core) return;
    if (s->core || grown) bloodrouge_close(core);
    else s->core = core;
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

// Whether a pair leaves a core with tables of some tens of megabytes, which are not worth keeping: they grow with the
// text, and those for rougeLsum with the product of both.
static int grows(const Text *t, const Text *p) { return t->size + p->size > 1 << 22 || (double)t->size * p->size > 1e10; }

static const uint8_t *bytes(const Text *t) { return (const uint8_t *)t->at; }

// {name: Score(precision, recall, fmeasure)}. A rougeL of a text without words is made of ints, as Google's is. Scores are
// made by tuple.__new__, for a tuple has fields of its own to set, from Python 3.14 on that of its hash. It copies the
// three numbers, so one tuple can hold them for all types.
static PyObject *answer(Scorer *s, const double *v, int empty) {
    PyObject *d = PyDict_New(), *args = PyTuple_New(1), *three = PyTuple_New(3);
    if (!d || !args || !three) {
        Py_XDECREF(three);
        goto fail;
    }
    PyTuple_SetItem(args, 0, three);  // which now has the only reference
    int ints = 0;
    for (Py_ssize_t i = 0; i < s->kinds; i++, v += 3) {
        int these = empty && s->codes[i] >= 10;
        for (int k = 0; k < 3; k++) {
            // a number often is that of the type before, as with rougeL and rougeLsum of single lines
            if (i && these == ints && !memcmp(v + k, v + k - 3, sizeof(double))) continue;
            PyObject *x = these ? Py_NewRef(s->zero) : PyFloat_FromDouble(v[k]);
            if (!x || PyTuple_SetItem(three, k, x) < 0) goto fail;
        }
        ints = these;
        PyObject *score = s->make(s->score, args, NULL);
        if (!score) goto fail;
        int bad = PyDict_SetItem(d, PyTuple_GetItem(s->names, i), score);
        Py_DECREF(score);
        if (bad) goto fail;
    }
    Py_DECREF(args);
    return d;
fail:
    Py_XDECREF(args);
    Py_XDECREF(d);
    return NULL;
}

// Whether the tokenizer still does as the core does, and nobody has put other functions or patterns into it.
static int as_made(Scorer *s) {
    for (const Part *p = s->part; p < s->part + PARTS; p++) {
        PyObject *now = PyDict_GetItemWithError(p->at, p->name);
        if ((now ? now : Py_None) != p->was) return 0;
    }
    PyObject *tokenize = PyObject_GetAttr((PyObject *)Py_TYPE(s->tokenizer), s->name);
    if (!tokenize) PyErr_Clear();
    Py_XDECREF(tokenize);
    return tokenize == s->tokenize;
}

// Whether the settings are still those that the scorer was made for. Other objects that mean the same are for the
// Python path to compare.
static int same(Scorer *s, PyObject *types, PyObject *tokenizer, PyObject *split) {
    if (types == Py_None) return 1;  // who asks has compared them
    if (!s->tokenize) return 0;
    if (tokenizer != s->tokenizer || split != s->split) return 0;
    int list = PyList_CheckExact(types);
    if (!list && !PyTuple_CheckExact(types)) return 0;
    if ((list ? PyList_Size(types) : PyTuple_Size(types)) != s->kinds) return 0;
    for (Py_ssize_t i = 0; i < s->kinds; i++) {
        if ((list ? PyList_GetItem(types, i) : PyTuple_GetItem(types, i)) != PyTuple_GetItem(s->names, i)) return 0;
    }
    return as_made(s);
}

// score(target, prediction, types, tokenizer, split): None if the settings are others or a text is not a plain str.
static PyObject *Scorer_score(Scorer *s, PyObject *const *args, Py_ssize_t n) {
    if (n != 5) return PyErr_Format(PyExc_TypeError, "five arguments, please");
    if (!same(s, args[2], args[3], args[4])) Py_RETURN_NONE;
    Text t, p;
    int got = read_text(args[0], &t);
    if (got < 0) return NULL;
    if (got == 0) Py_RETURN_NONE;
    got = read_text(args[1], &p);
    if (got <= 0) {
        Py_XDECREF(t.hold);
        if (got < 0) return NULL;
        Py_RETURN_NONE;
    }
    PyObject *out = NULL;
    uint64_t core = take(s);
    double v[3 * KINDS];
    uint32_t r = 0;
    if (core && t.size + p.size < LONG) r = bloodrouge_score(core, s->codes, s->kinds, bytes(&t), t.size, bytes(&p), p.size, v, 3 * s->kinds);
    else if (core) {
        Py_BEGIN_ALLOW_THREADS
        r = bloodrouge_score(core, s->codes, s->kinds, bytes(&t), t.size, bytes(&p), p.size, v, 3 * s->kinds);
        Py_END_ALLOW_THREADS
    }
    if (r) {
        give_back(s, core, grows(&t, &p));
        out = answer(s, v, r == 2);
    } else trapped();
    Py_XDECREF(t.hold);
    Py_XDECREF(p.hold);
    return out;
}

typedef struct {
    const uint8_t *codes;
    Py_ssize_t kinds, pairs, step, steps;
    int stemmer;
    const Text *texts;  // target, prediction, target, ...
    double *values;
    uint8_t *results;
    atomic_llong next;
    atomic_int failed;  // the code of the trap, or -1 if the batch is given up
    // the helpers, from 1 on; 0 is the thread that makes the answers
    pthread_t *ids;
    Py_ssize_t threads, started;
    // for who waits for a step of pairs to be done
    atomic_uchar *done;
    pthread_mutex_t lock;
    pthread_cond_t news;
} Batch;

// Scores the next step of pairs: 0 if there is none left, or the core stopped.
static int next_step(Batch *b, uint64_t *core) {
    if (atomic_load(&b->failed)) return 0;
    long long k = atomic_fetch_add(&b->next, 1);
    if (k >= b->steps) return 0;
    if (!*core) *core = bloodrouge_open(b->stemmer);
    Py_ssize_t from = k * b->step, to = from + b->step < b->pairs ? from + b->step : b->pairs;
    int fine = *core != 0;
    for (Py_ssize_t i = from; fine && i < to; i++) {
        const Text *t = b->texts + 2 * i;
        if (!*core) *core = bloodrouge_open(b->stemmer);
        uint32_t r = *core ? bloodrouge_score(*core, b->codes, b->kinds, bytes(t), t->size, bytes(t + 1), t[1].size, b->values + 3 * b->kinds * i, 3 * b->kinds) : 0;
        if (r && grows(t, t + 1)) bloodrouge_close(*core);
        if (!r || grows(t, t + 1)) *core = 0;
        fine = r != 0;
        b->results[i] = r == 2;
    }
    int code = fine ? 0 : (int)bloodrouge_last_trap_code();
    pthread_mutex_lock(&b->lock);
    if (fine) atomic_store(&b->done[k], 1);
    else atomic_store(&b->failed, code ? code : -1);
    pthread_cond_signal(&b->news);
    pthread_mutex_unlock(&b->lock);
    return fine;
}

static void *helper(void *batch) {
    uint64_t core = 0;
    bloodrouge_thread_enter();
    while (next_step(batch, &core)) {}
    if (core) bloodrouge_close(core);
    bloodrouge_thread_leave();
    return NULL;
}

// Without the GIL: scores along until step k is done. 0 if the core stopped.
static int wait_for(Batch *b, Py_ssize_t k, uint64_t *core) {
    while (!atomic_load(&b->done[k]) && next_step(b, core)) {}
    pthread_mutex_lock(&b->lock);
    while (!atomic_load(&b->done[k]) && !atomic_load(&b->failed)) pthread_cond_wait(&b->news, &b->lock);
    pthread_mutex_unlock(&b->lock);
    return !atomic_load(&b->failed);
}

// Starts so many more helpers, if as many are allowed and the system gives them.
static void more_helpers(Batch *b, double n) {
    while (n-- > 0 && b->started < b->threads && pthread_create(&b->ids[b->started], NULL, helper, b) == 0) b->started++;
}

static double seconds(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec + t.tv_nsec * 1e-9;
}

// Makes the answers of the steps in turn, while other threads score the later ones. Only one thread can make answers, and
// it has a core of its own only if there are no more helpers than it takes to keep it busy. So helpers are started as
// they are needed: some after the first step, which shows how long scoring takes and how long the answers, and some more
// whenever there is nothing to do but to wait for them. Each must have HELPER_PAYS seconds of scoring left to do, for to start
// one and to make its tables takes time too.
#define HELPER_PAYS 2e-4
static PyObject *gather(Scorer *s, Batch *b) {
    PyObject *out = PyList_New(b->pairs);
    uint64_t core = take(s);
    double start = seconds(), scored = start, a_step = 0;
    for (Py_ssize_t k = 0; out && k < b->steps; k++) {
        if (!atomic_load(&b->done[k])) {
            int fine;
            if (k && (b->steps - k) * a_step > HELPER_PAYS * b->started) more_helpers(b, 1);
            Py_BEGIN_ALLOW_THREADS
            fine = wait_for(b, k, &core);
            Py_END_ALLOW_THREADS
            if (!fine) {
                stopped(atomic_load(&b->failed));
                Py_CLEAR(out);
                break;
            }
        }
        if (!k) scored = seconds();
        if (PyErr_CheckSignals() < 0) {
            Py_CLEAR(out);
            break;
        }
        // no cycle can come to be here, so looking for some amid so many new objects would be in vain
        int collecting = PyGC_Disable();
        for (Py_ssize_t i = k * b->step; out && i < b->pairs && i < (k + 1) * b->step; i++) {
            PyObject *d = answer(s, b->values + 3 * b->kinds * i, b->results[i]);
            if (!d || PyList_SetItem(out, i, d) < 0) Py_CLEAR(out);
        }
        if (collecting) PyGC_Enable();
        if (!k) {
            a_step = scored - start;
            double busy = 1 + a_step / (seconds() - scored + 1e-9) / 2, pays = (b->steps - 1) * a_step / HELPER_PAYS;
            more_helpers(b, busy < pays ? busy : pays - 1);
        }
    }
    give_back(s, core, 0);
    return out;
}

// score_batch(targets, predictions, threads): two tuples of the same length. None if a text is not a plain str.
static PyObject *Scorer_score_batch(Scorer *s, PyObject *args) {
    PyObject *targets, *predictions, *out = NULL;
    Py_ssize_t threads;
    if (!PyArg_ParseTuple(args, "O!O!n", &PyTuple_Type, &targets, &PyTuple_Type, &predictions, &threads)) return NULL;
    Py_ssize_t n = PyTuple_Size(targets), got = 0;
    if (PyTuple_Size(predictions) != n) return PyErr_Format(PyExc_ValueError, "two tuples of one length");
    // a thread is worth starting for some dozens of pairs
    if (threads > n / 16 + 1) threads = n / 16 + 1;
    if (threads < 1) threads = 1;
    Batch b = {.codes = s->codes, .kinds = s->kinds, .pairs = n, .stemmer = s->stemmer, .lock = PTHREAD_MUTEX_INITIALIZER, .news = PTHREAD_COND_INITIALIZER};
    b.step = n / (threads * 16) + 1;
    if (b.step > 64) b.step = 64;
    b.steps = (n + b.step - 1) / b.step;
    Text *texts = calloc(2 * n + 1, sizeof(Text));
    b.texts = texts;
    b.values = malloc((3 * s->kinds * n + 1) * sizeof(double));
    b.results = calloc(n + 1, 1);
    b.done = calloc(b.steps + 1, 1);
    pthread_t *ids = calloc(threads, sizeof(pthread_t));
    if (!texts || !b.values || !b.results || !b.done || !ids) {
        PyErr_NoMemory();
        goto done;
    }
    for (; got < 2 * n; got++) {
        int r = read_text(PyTuple_GetItem(got % 2 ? predictions : targets, got / 2), texts + got);
        if (r == 0) out = Py_NewRef(Py_None);
        if (r <= 0) goto done;
    }
    entered();
    b.ids = ids;
    b.threads = threads;
    b.started = 1;
    // this thread scores too
    out = gather(s, &b);
    if (!out) atomic_store(&b.failed, -1);
    Py_BEGIN_ALLOW_THREADS
    for (Py_ssize_t i = 1; i < b.started; i++) pthread_join(ids[i], NULL);
    Py_END_ALLOW_THREADS
done:
    if (texts) for (Py_ssize_t i = 0; i < got; i++) Py_XDECREF(texts[i].hold);
    free(texts);
    free(b.values);
    free(b.results);
    free((void *)b.done);
    free(ids);
    return out;
}

// score_ids(size, target, target_ends, prediction, prediction_ends): bytes of 32-bit numbers, see core/ffi.blood.
static PyObject *Scorer_score_ids(Scorer *s, PyObject *args) {
    const char *at[4];
    Py_ssize_t n[4];
    unsigned int size;
    if (!PyArg_ParseTuple(args, "Iy#y#y#y#", &size, at, n, at + 1, n + 1, at + 2, n + 2, at + 3, n + 3)) return NULL;
    uint64_t core = take(s);
    double v[3 * KINDS];
#define NUMBERS(i) (const uint32_t *)at[i], n[i] / 4
    uint32_t r = core ? bloodrouge_ids(core, s->codes, s->kinds, size, NUMBERS(0), NUMBERS(1), NUMBERS(2), NUMBERS(3), v, 3 * s->kinds) : 0;
    if (!r) return trapped();
    give_back(s, core, (double)n[0] * n[2] > 4e9);
    return answer(s, v, r == 2);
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
    else {
        uint64_t core = take(s), n = core ? bloodrouge_words(core, bytes(&t), t.size, room, t.size + 1) : 0;
        if (n) {
            give_back(s, core, t.size > 1 << 22);
            out = PyUnicode_FromStringAndSize((char *)room, n - 1);
        } else trapped();
    }
    free(room);
    Py_XDECREF(t.hold);
    return out;
}

static PyObject *Scorer_new(PyTypeObject *type, PyObject *args, PyObject *kw) {
    (void)kw;
    PyObject *names, *score, *tokenizer = Py_None, *split = Py_None, *parts = NULL;
    const char *codes;
    Py_ssize_t kinds;
    int stemmer;
    if (!PyArg_ParseTuple(args, "O!y#pO!|OOO!", &PyTuple_Type, &names, &codes, &kinds, &stemmer, &PyType_Type, &score, &tokenizer, &split, &PyTuple_Type, &parts)) return NULL;
    Scorer *s = NULL;
    if (kinds > KINDS || kinds != PyTuple_Size(names) || !PyType_IsSubtype((PyTypeObject *)score, &PyTuple_Type)) PyErr_SetString(PyExc_ValueError, "names, codes and a kind of tuple");
    else s = (Scorer *)((allocfunc)PyType_GetSlot(type, Py_tp_alloc))(type, 0);
    if (s) {
        memcpy(s->codes, codes, kinds);
        s->kinds = kinds;
        s->stemmer = stemmer;
        s->names = Py_NewRef(names);
        s->tokenizer = Py_NewRef(tokenizer);
        s->split = Py_NewRef(split);
        s->score = (PyTypeObject *)Py_NewRef(score);
        s->make = (newfunc)PyType_GetSlot(&PyTuple_Type, Py_tp_new);
        s->zero = PyLong_FromLong(0);
        s->parts = parts ? Py_NewRef(parts) : PyTuple_New(0);
        s->name = PyUnicode_InternFromString("tokenize");
        for (int i = 0; parts && i < PARTS; i++) {
            PyObject *part = PyTuple_GetItem(parts, i);
            if (!part || !PyArg_ParseTuple(part, "O!OO", &PyDict_Type, &s->part[i].at, &s->part[i].name, &s->part[i].was)) {
                Py_DECREF(s);
                return NULL;
            }
        }
        if (s->name && parts) s->tokenize = PyObject_GetAttr((PyObject *)Py_TYPE(tokenizer), s->name);
        if (!s->zero || !s->parts || !s->name || (parts && !s->tokenize)) Py_CLEAR(s);
    }
    return (PyObject *)s;
}

// A tokenizer may hold the scorer that holds it.
static int Scorer_traverse(Scorer *s, visitproc visit, void *arg) {
    Py_VISIT(Py_TYPE(s));
    Py_VISIT(s->names);
    Py_VISIT(s->tokenizer);
    Py_VISIT(s->split);
    Py_VISIT(s->parts);
    Py_VISIT(s->tokenize);
    Py_VISIT(s->score);
    return 0;
}

static int Scorer_clear(Scorer *s) {
    Py_CLEAR(s->tokenizer);
    Py_CLEAR(s->split);
    Py_CLEAR(s->parts);
    Py_CLEAR(s->tokenize);
    return 0;
}

static void Scorer_dealloc(Scorer *s) {
    PyTypeObject *type = Py_TYPE(s);
    PyObject_GC_UnTrack(s);
    if (s->core) bloodrouge_close(s->core);
    Py_XDECREF(s->names);
    Py_XDECREF(s->tokenizer);
    Py_XDECREF(s->split);
    Py_XDECREF(s->parts);
    Py_XDECREF(s->name);
    Py_XDECREF(s->tokenize);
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
    {"score", (PyCFunction)(void (*)(void))Scorer_score, METH_FASTCALL, NULL},
    {"score_batch", (PyCFunction)Scorer_score_batch, METH_VARARGS, NULL},
    {"score_ids", (PyCFunction)Scorer_score_ids, METH_VARARGS, NULL},
    {"words", (PyCFunction)Scorer_words, METH_O, NULL},
    {0},
};
static PyType_Slot scorer_slots[] = {{Py_tp_new, Scorer_new}, {Py_tp_dealloc, Scorer_dealloc}, {Py_tp_traverse, Scorer_traverse}, {Py_tp_clear, Scorer_clear}, {Py_tp_methods, scorer_methods}, {0}};
static PyType_Spec scorer_spec = {"bloodrouge._core.Scorer", sizeof(Scorer), 0, Py_TPFLAGS_DEFAULT | Py_TPFLAGS_HAVE_GC, scorer_slots};

static int start(PyObject *m) {
#ifdef __x86_64__
    __builtin_cpu_init();
    if (!__builtin_cpu_supports("avx2") || !__builtin_cpu_supports("bmi2") || !__builtin_cpu_supports("fma")) {
        PyErr_SetString(PyExc_ImportError, "bloodrouge needs a processor with AVX2, BMI2 and FMA (x86-64-v3, from about 2013 on)");
        return -1;
    }
#endif
    PyObject *type = PyType_FromSpec(&scorer_spec);
    int bad = !type || PyModule_AddObjectRef(m, "Scorer", type) < 0;
    Py_XDECREF(type);
    return bad ? -1 : 0;
}

static PyMethodDef methods[] = {{"resample", resample, METH_VARARGS, NULL}, {0}};
static PyModuleDef_Slot slots[] = {{Py_mod_exec, start}, {0}};
static PyModuleDef module = {PyModuleDef_HEAD_INIT, "bloodrouge._core", NULL, 0, methods, slots, NULL, NULL, NULL};
PyMODINIT_FUNC PyInit__core(void) { return PyModuleDef_Init(&module); }
