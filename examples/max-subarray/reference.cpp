#include <iostream>
#include <vector>
#include <limits>
#include <algorithm>
int main(){
    int n; if(!(std::cin >> n) || n < 1) return 1;
    std::vector<long long> a(n); for(auto &x:a) if(!(std::cin >> x)) return 1;
    long long best=std::numeric_limits<long long>::lowest();
    for(int i=0;i<n;i++){ long long s=0; for(int j=i;j<n;j++){s+=a[j];best=std::max(best,s);} }
    std::cout << best << '\n';
}
