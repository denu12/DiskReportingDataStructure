#define main foreign_main
#include "foreign_check.cpp"
#undef main
#include <random>
#include <iomanip>
#include <sstream>

using namespace indexicon_adapter;
using GridPoint = std::array<uint32_t,3>;
using Box = RBox<double,3>;
using Clock = std::chrono::steady_clock;

struct Workload {
    std::string path;
    Data ball;
    std::vector<std::pair<GridPoint,GridPoint>> cubes;
    Workload(std::string p, const char* empty, uint64_t width) : path(p), ball(empty) {
        std::ifstream in(p,std::ios::binary);
        if(read<unsigned>(in)!=3) throw std::runtime_error("expected 3D");
        const auto n=read<uint64_t>(in), q=read<uint64_t>(in);
        in.seekg(12*n,std::ios::cur);
        for(size_t j=0;j<q;++j) {
            Point c(3); GridPoint lo{},hi{};
            for(size_t a=0;a<3;++a) {
                c[a]=read<uint32_t>(in);
                lo[a]=std::clamp<int64_t>(int64_t(c[a])-int64_t(width/2),0,int64_t(UINT32_MAX-width));
                hi[a]=lo[a]+width;
            }
            auto low=read<uint64_t>(in), high=read<uint64_t>(in);
            ball.radii.push_back((Wide(high)<<64)|low);
            ball.centers.push_back(std::move(c));
            cubes.emplace_back(lo,hi);
        }
    }
};

template<class V> auto build(const std::string& path) {
    std::ifstream in(path,std::ios::binary);
    read<unsigned>(in);
    auto n=read<uint64_t>(in); read<uint64_t>(in);
    std::vector<std::pair<Box,V>> records;
    records.reserve(n);
    std::array<GridPoint,8192> block;
    for(size_t i=0;i<n;) {
        auto count=std::min(n-i,block.size());
        if(!in.read(reinterpret_cast<char*>(block.data()),count*12)) throw std::runtime_error("points truncated");
        for(size_t k=0;k<count;++k,++i) {
            RPoint<double,3> p;
            for(size_t a=0;a<3;++a) p[a]=coord(block[k][a]);
            if constexpr(std::is_same_v<V,Id>) records.emplace_back(Box(p,p),i);
            else records.emplace_back(Box(p,p),V{i,block[k]});
        }
    }
    return std::make_unique<RTree<V,double,3>>(records.begin(),records.end());
}

template<class Report>
void measure(Workload& w, const char* mode, int rep, Report report) {
    std::vector<Id> hits;
    size_t answers=0;
    const auto start=Clock::now();
    for(size_t q=0;q<w.cubes.size();++q) {
        hits.clear();
        report(q,hits);
        asm volatile("" :: "r"(hits.data()), "r"(hits.size()) : "memory");
        answers+=hits.size();
    }
    auto elapsed=std::chrono::duration<double>(Clock::now()-start).count();
    std::cout<<w.path<<","<<mode<<","<<rep<<","<<std::setprecision(10)<<elapsed<<","<<answers<<std::endl;
}

int main(int argc,char** argv) try {
    std::ifstream group(argv[1]);
    std::vector<Workload> cases;
    std::string path;
    uint64_t width;
    while(group>>path>>width) cases.emplace_back(path,argv[2],width);
    int seed=std::stoi(argv[4]);
    std::mt19937 rng(seed);
    std::vector<size_t> order(cases.size()); std::iota(order.begin(),order.end(),0);
    if(std::string(argv[3])=="cube") {
        auto tree=build<Id>(cases.at(0).path);
        for(int rep=0;rep<3;++rep){
            std::shuffle(order.begin(),order.end(),rng);
            for(auto i:order){
                auto& w=cases[i];
                measure(w,"cube",rep,[&](size_t q,auto& hits){
                    RPoint<double,3> lo,hi;
                    for(size_t a=0;a<3;++a) {lo[a]=coord(w.cubes[q].first[a]);hi[a]=coord(w.cubes[q].second[a]);}
                    tree->query(Box(lo,hi),std::back_inserter(hits));
                });
            }
        }
    } else {
        auto tree=build<Candidate<3>>(cases.at(0).path);
        for(int rep=0;rep<3;++rep){
            std::shuffle(order.begin(),order.end(),rng);
            for(auto i:order) for(int step=0;step<2;++step) {
                auto& w=cases[i];
                bool new_first=(seed+i+rep)%2;
                auto run=[&]<bool New>(){
                    measure(w,New?"new":"old",rep,[&](size_t q,auto& hits){
                        GridPoint center; std::copy_n(w.ball.centers[q].begin(),3,center.begin());
                        DiskOutput<3> ball{hits,center,w.ball.radii[q]};
                        if constexpr(New) query_ball(*tree,ball);
                        else {
                            auto [lower,upper]=bounds<3>(w.ball,q);
                            RPoint<double,3> lo,hi;lo.coords=lower;hi.coords=upper;
                            tree->query(Box(lo,hi),ball);
                        }
                    });
                };
                if(new_first!=(step!=0)) run.template operator()<true>();
                else run.template operator()<false>();
            }
        }
    }
    return 0;
} catch(const std::exception& e){std::cerr<<e.what()<<std::endl;return 1;}
