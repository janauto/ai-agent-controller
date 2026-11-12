// 协商布线的寻路内核（A*）。算法和 pathfinder.py 里的纯 Python 版本一致，只是快两个数量级，
// 这样改一次布局只要等一两分钟，而不是一两个小时。编译：cc -O3 -shared -fPIC -o pfcore.dylib pfcore.c
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>

typedef struct { float f, g; int32_t cell; int32_t dir; } Node;

static Node *heap = NULL; static long hcap = 0, hlen = 0;
static float *G = NULL; static int32_t *CAME = NULL; static uint8_t *CLOSED = NULL, *TMASK = NULL; static int8_t *VOK = NULL; static float *VPEN = NULL;
static long scratch_cells = 0;

static void push(Node n) {
    if (hlen >= hcap) { hcap = hcap ? hcap * 2 : (1 << 20); heap = (Node *)realloc(heap, hcap * sizeof(Node)); }
    long i = hlen++;
    while (i > 0) { long p = (i - 1) >> 1; if (heap[p].f <= n.f) break; heap[i] = heap[p]; i = p; }
    heap[i] = n;
}
static Node pop(void) {
    Node top = heap[0]; Node last = heap[--hlen]; long i = 0;
    for (;;) { long c = 2 * i + 1; if (c >= hlen) break; if (c + 1 < hlen && heap[c + 1].f < heap[c].f) c++; if (last.f <= heap[c].f) break; heap[i] = heap[c]; i = c; }
    heap[i] = last; return top;
}

static const int DJ[8] = {1, -1, 0, 0, 1, 1, -1, -1}, DI[8] = {0, 0, 1, -1, 1, -1, 1, -1};
static const float DC[8] = {10, 10, 10, 10, 14, 14, 14, 14};

static inline float heur(int j, int i, int ta, int tb, int tc, int td) {
    int dx = (i < ta) ? ta - i : (i > tb ? i - tb : 0), dy = (j < tc) ? tc - j : (j > td ? j - td : 0);
    int mx = dx > dy ? dx : dy, mn = dx > dy ? dy : dx;
    return 11.0f * mx + 4.0f * mn;
}

// 返回路径长度（格数，起点到终点顺序写入 out_path）；-1 无路；-2 路径缓冲不够
long pf_astar(const int32_t *hard, const int16_t *occ, const float *hist, const uint8_t *novia,
              int NX, int NY, int NL, const int32_t *routable, int n, double pres,
              const int32_t *src, long nsrc, const int32_t *tgt, long ntgt, int ta, int tb, int tc, int td,
              const double *holes, int nholes, double x_min, double y_min, double res, double hole_extra,
              int kvia, double via_base, long max_steps, int32_t *out_path, long max_path, int i_min, double via_k,
              int target_layer, const int32_t *free_via, long nfree) {
    /* target_layer >= 0：目标不是某个焊盘，而是“到达这一层”（地焊盘打孔接到整层地）。free_via：本网络已有的过孔位置，可以直接再用 */
    long NCELL = (long)NX * NY, N2 = (long)NL * NCELL;
    if (scratch_cells != N2) {
        free(G); free(CAME); free(CLOSED); free(TMASK); free(VOK); free(VPEN);
        G = (float *)malloc(N2 * sizeof(float)); CAME = (int32_t *)malloc(N2 * sizeof(int32_t));
        CLOSED = (uint8_t *)malloc(N2); TMASK = (uint8_t *)malloc(N2); VOK = (int8_t *)malloc(NCELL); VPEN = (float *)malloc(NCELL * sizeof(float));
        scratch_cells = N2;
    }
    for (long k = 0; k < N2; k++) G[k] = 1e30f;
    memset(CLOSED, 0, N2); memset(TMASK, 0, N2); memset(VOK, 0, NCELL);
    for (long k = 0; k < ntgt; k++) TMASK[tgt[k]] = 1;
    for (long k = 0; k < nfree; k++) { VOK[free_via[k]] = 1; VPEN[free_via[k]] = 0.0f; }
    hlen = 0;
    for (long k = 0; k < nsrc; k++) {
        int32_t c = src[k]; G[c] = 0; CAME[c] = -1;
        long r = c % NCELL; int j = (int)(r / NX), i = (int)(r % NX);
        Node nd = {heur(j, i, ta, tb, tc, td), 0, c, 0}; push(nd);
    }
    long steps = 0; int32_t found = -1;
    while (hlen) {
        Node cur = pop();
        int32_t c = cur.cell;
        if (CLOSED[c]) continue;
        CLOSED[c] = 1;
        if (TMASK[c] || (target_layer >= 0 && c / NCELL == target_layer)) { found = c; break; }
        if (++steps > max_steps) break;
        int L = (int)(c / NCELL); long base = (long)L * NCELL; long r = c - base; int j = (int)(r / NX), i = (int)(r % NX);
        for (int d = 0; d < 8; d++) {
            int nj = j + DJ[d], ni = i + DI[d];
            if (nj < 0 || ni < i_min || nj >= NY || ni >= NX) continue;      /* i_min：这个网络不许往笔尖方向越过的列 */
            long idx = base + (long)nj * NX + ni;
            int32_t hv = hard[idx];
            if (hv != 0 && hv != n) continue;
            if (d >= 4) {
                int32_t h1 = hard[base + (long)j * NX + ni], h2 = hard[base + (long)nj * NX + i];
                if ((h1 != 0 && h1 != n) || (h2 != 0 && h2 != n)) continue;
            }
            float ng = cur.g + DC[d] * (1.0f + hist[idx]) + (float)(pres * 10.0 * occ[idx]) + ((cur.dir && cur.dir != d + 1) ? 3.0f : 0.0f);
            if (ng < G[idx]) { G[idx] = ng; CAME[idx] = c; Node nd = {ng + heur(nj, ni, ta, tb, tc, td), ng, (int32_t)idx, d + 1}; push(nd); }
        }
        for (int o = 0; o < NL; o++) {
        if (o == L || (!routable[o] && o != target_layer)) continue;
        long oidx = (long)o * NCELL + r;
        int32_t hv = hard[oidx];
        if (hv == 0 || hv == n) {
            if (VOK[r] == 0) {
                int ok = !novia[r];
                if (ok && (i - kvia < 0 || j - kvia < 0 || i + kvia >= NX || j + kvia >= NY)) ok = 0;
                short mx = 0;
                if (ok) {
                    for (int LL = 0; LL < NL && ok; LL++)
                        for (int jj = j - kvia; jj <= j + kvia && ok; jj++)
                            for (int ii = i - kvia; ii <= i + kvia; ii++) {
                                long q = (long)LL * NCELL + (long)jj * NX + ii;
                                int32_t b = hard[q];
                                if (b != 0 && b != n) { ok = 0; break; }
                                if (occ[q] > mx) mx = occ[q];
                            }
                }
                if (ok) {
                    double x = x_min + i * res, y = y_min + j * res;
                    for (int h = 0; h < nholes; h++) {
                        double dx = x - holes[3 * h], dy = y - holes[3 * h + 1], rr = holes[3 * h + 2] + hole_extra;
                        if (dx * dx + dy * dy < rr * rr) { ok = 0; break; }
                    }
                }
                VOK[r] = ok ? 1 : 2;
                VPEN[r] = (float)(via_base + pres * via_k * mx);
            }
            if (VOK[r] == 1) {
                float ng = cur.g + VPEN[r];
                if (ng < G[oidx]) { G[oidx] = ng; CAME[oidx] = c; Node nd = {ng + heur(j, i, ta, tb, tc, td), ng, (int32_t)oidx, 0}; push(nd); }
            }
        }
        }
    }
    if (found < 0) return -1;
    long len = 0; for (int32_t c = found; c >= 0; c = CAME[c]) len++;
    if (len > max_path) return -2;
    long k = len - 1; for (int32_t c = found; c >= 0; c = CAME[c]) out_path[k--] = c;
    return len;
}
