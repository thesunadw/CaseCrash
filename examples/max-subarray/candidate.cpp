#include <iostream>
#include <algorithm>
int main(){
    int n; if(!(std::cin >> n) || n < 1) return 1;
    // Intentionally buggy: allows an empty subarray, despite the problem requiring a nonempty one.
    long long best=0,s=0,x;
    while(n--){ if(!(std::cin >> x)) return 1; s=std::max(0LL,s+x); best=std::max(best,s); }
    std::cout << best << '\n';
}
