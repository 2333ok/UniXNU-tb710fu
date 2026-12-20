struct probe {
  int * __ptrauth(2,1,1,"authenticates-null-values") p;
  int * __ptrauth(2,1,1) raw;
};
void put(struct probe *q) { q->p = 0; }
int *get(struct probe *q) { return q->p; }
void normal(struct probe *q) { q->raw = 0; }
void copy(struct probe *q,struct probe *s) { q->p=s->p; }
