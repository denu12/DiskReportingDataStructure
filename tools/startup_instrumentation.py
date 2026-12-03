"""Instrument captured driver copies without modifying frozen scientific sources."""
from pathlib import Path

def instrument(source, destination, root, profile):
    text=Path(source).read_text()
    text='#include "'+str(Path(root)/'src/runner/startup_audit.hpp')+'"\n'+text
    if profile=='parity':
        old='explicit Data(const char* path){'
        assert old in text
        text=text.replace(old,old+'if(drr_audit::enabled()){d=drr_audit::dimension;points.push_back(drr_audit::first_point);return;}')
        text=text.replace(' Data data(argv[1]);',' drr_audit::bind(argv[1],algorithm);\n Data data(argv[1]);')
        old=' Query query=create(data,algorithm);'
        assert old in text
        text=text.replace(old,old+'\n if(drr_audit::enabled()){asm volatile("" :: "r"(&query) : "memory");}\n drr_audit::checkpoint("disk::frozen_parity_selected_create(first_real_point)");')
        text=text.replace('std::chrono::steady_clock::now()','drr_audit::now<std::chrono::steady_clock>()')
    else:
        text=text.replace('        std::ifstream in(argv[1],std::ios::binary);','        drr_audit::bind(argv[1],argv[2]);\n        std::ifstream in(argv[1],std::ios::binary);')
        old='    Case<D> data;'
        assert old in text
        text=text.replace(old,old+'\n    if(drr_audit::enabled()){if(D!=drr_audit::dimension)throw std::runtime_error("Startup dimension mismatch");Point<D> p;std::copy(drr_audit::first_point.begin(),drr_audit::first_point.end(),p.begin());data.points.push_back(p);return data;}')
        old='    std::size_t answers=0;'
        assert old in text
        text=text.replace(old,'    if(drr_audit::enabled()){asm volatile("" :: "r"(&search) : "memory");}\n    drr_audit::checkpoint("disk::frozen_ph_psi_selected_native_constructor(first_real_point)");\n'+old)
        text=text.replace('Clock::now()','drr_audit::now<Clock>()')
    destination=Path(destination);destination.parent.mkdir(parents=True,exist_ok=True)
    destination.write_text(text)
    return destination
