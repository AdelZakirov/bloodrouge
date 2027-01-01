// What a linker takes from glibc's libc_nonshared.a, or what glibc has as a function only from 2.33 on (fstat).
#include <sys/syscall.h>
#include <unistd.h>
#define HIDDEN __attribute__((visibility("hidden")))
struct stat;
extern void *__dso_handle HIDDEN;
int __cxa_atexit(void (*f)(void *), void *arg, void *dso);
int __register_atfork(void (*before)(void), void (*parent)(void), void (*child)(void), void *dso);

HIDDEN int fstat(int fd, struct stat *out) { return (int)syscall(SYS_fstat, fd, out); }
HIDDEN int atexit(void (*f)(void)) { return __cxa_atexit((void (*)(void *))f, 0, &__dso_handle); }
HIDDEN int pthread_atfork(void (*before)(void), void (*parent)(void), void (*child)(void)) { return __register_atfork(before, parent, child, &__dso_handle); }
