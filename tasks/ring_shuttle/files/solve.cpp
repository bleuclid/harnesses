// Baseline: identity layout, no swaps, serve each batch in the order given.
#include <bits/stdc++.h>
using namespace std;
int main() {
    int N, B, S0, maxsw;
    scanf("%d %d %d %d", &N, &B, &S0, &maxsw);
    vector<vector<int>> bt(B);
    for (auto& b : bt) { int m; scanf("%d", &m); b.resize(m); for (int& x : b) scanf("%d", &x); }
    for (int s = 0; s < N; s++) printf("%d ", s);   // slot s holds item s
    printf("\n");
    for (auto& b : bt) {
        printf("0\n");                               // no swaps
        for (int x : b) printf("%d ", x);
        printf("\n");
    }
}
