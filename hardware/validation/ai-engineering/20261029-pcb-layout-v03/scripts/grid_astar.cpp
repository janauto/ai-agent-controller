// Offline PCB route proposals only. Legality masks are generated from native geometry.
#include <cmath>
#include <cstdint>
#include <iostream>
#include <limits>
#include <queue>
#include <tuple>
#include <vector>
#include <algorithm>
template<class T> void read(std::vector<T>& a){std::cin.read(reinterpret_cast<char*>(a.data()),a.size()*sizeof(T));}
int main(){
 std::ios::sync_with_stdio(false);std::cin.tie(nullptr);
 uint32_t w,h;std::cin.read(reinterpret_cast<char*>(&w),4);std::cin.read(reinterpret_cast<char*>(&h),4);
 if(!w||!h||uint64_t(w)*h>20000000)return 2;uint32_t n=w*h;
 std::vector<uint8_t> source(2*n),goal(2*n),via(n);std::vector<uint16_t> edges(2*n);std::vector<double> heuristic(n);
 read(source);read(goal);read(via);read(edges);read(heuristic);if(!std::cin)return 3;
 std::vector<double> score(2*n,std::numeric_limits<double>::infinity());std::vector<int32_t> parent(2*n,-1);
 using Q=std::tuple<double,double,uint32_t>;std::priority_queue<Q,std::vector<Q>,std::greater<Q>> q;
 for(uint32_t u=0;u<2*n;u++)if(source[u]){score[u]=0;q.emplace(heuristic[u%n],0,u);}
 int dx[]={1,-1,0,0,1,1,-1,-1},dy[]={0,0,1,-1,1,-1,1,-1};uint32_t expanded=0;std::vector<uint32_t> path;double finalcost=-1;
 while(!q.empty()){
  auto top=q.top();double c=std::get<1>(top);uint32_t u=std::get<2>(top);q.pop();if(c>score[u]+1e-8)continue;
  if(goal[u]){finalcost=c;for(int32_t v=u;v>=0;v=parent[v])path.push_back(v);std::reverse(path.begin(),path.end());break;}
  expanded++;if(expanded>2*n)break;
  auto offer=[&](uint32_t v,double nc){if(nc+1e-8<score[v]){score[v]=nc;parent[v]=u;q.emplace(nc+heuristic[v%n],nc,v);}};
  for(int d=0;d<8;d++)if(edges[u]&(1<<d)){int64_t v=int64_t(u)+dy[d]*int64_t(w)+dx[d];if(v<0||v>=2*n||v/n!=u/n)return 4;offer(v,c+(d>=4?std::sqrt(2.):1.));}
  if(via[u%n])offer(u<n?u+n:u-n,c+18);
 }
 uint32_t size=path.size();std::cout.write(reinterpret_cast<char*>(&size),4);std::cout.write(reinterpret_cast<char*>(&expanded),4);std::cout.write(reinterpret_cast<char*>(&finalcost),8);std::cout.write(reinterpret_cast<char*>(path.data()),path.size()*4);return 0;
}
