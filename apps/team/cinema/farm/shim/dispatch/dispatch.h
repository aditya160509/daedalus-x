// RallyBench's rain solver needs of Grand Central Dispatch only this: a parallel loop. Threads by hand.
#pragma once
#include <stddef.h>
#include <pthread.h>
#include <stdatomic.h>
#define QOS_CLASS_USER_INITIATED 0
typedef void *dispatch_queue_t;
__attribute__((weak)) void *_NSConcreteStackBlock[32]; __attribute__((weak)) void *_NSConcreteGlobalBlock[32];
static inline dispatch_queue_t dispatch_get_global_queue(long a, unsigned long b) { return 0; }
typedef struct { atomic_size_t next; size_t n, step; void (^f)(size_t); } _job;
static void *_work(void *p) { _job *j = p; for (;;) { size_t a = atomic_fetch_add(&j->next, j->step); if (a >= j->n) return 0; size_t b = a + j->step < j->n ? a + j->step : j->n; for (size_t k = a; k < b; k++) j->f(k); } }
static inline void dispatch_apply(size_t n, dispatch_queue_t q, void (^f)(size_t)) {
  if (n < 64) { for (size_t k = 0; k < n; k++) f(k); return; }
  _job j; atomic_init(&j.next, 0); j.n = n; j.step = n / 24 + 1; j.f = f; pthread_t t[2];
  for (int i = 0; i < 2; i++) pthread_create(t + i, 0, _work, &j);
  _work(&j); for (int i = 0; i < 2; i++) pthread_join(t[i], 0);
}
