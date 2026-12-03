"""Concrete constructor/insert options at production driver call sites.

These are candidate evidence for independent review, not a coverage allowlist.
Unspecified upstream tuning uses the pinned production constructor defaults.
"""
def parameters(key):
    a=key['algorithm_variant'];d=key['dimension'];g=key['geometry']
    options={};constructor=None
    if g=='square':
        if a.startswith('boost_'):
            kind={'boost_linear':'linear','boost_quadratic':'quadratic','boost_rstar':'rstar'}[a]
            constructor='boost::geometry::index::rtree<Point,'+kind+'<16>>(begin,end)';options={'node_capacity':16,'split_policy':kind}
        elif a.startswith('indexicon_kdtree_'):
            split=a.removeprefix('indexicon_kdtree_').upper();constructor='KDTree<double,Id,D,128,'+split+'>(begin,end)';options={'leaf_capacity':128,'split':split,'coordinate_scale':'ldexp(uint32,-32)'}
        elif a.startswith('indexicon_quadtree_'):
            split={'indexicon_quadtree_pr':'PR','indexicon_quadtree_pseudo_median':'PSEUDO_MEDIAN','indexicon_quadtree_longest_axis':'POINT_LONGEST_AXIS'}[a];constructor='QuadTreeNode<double,Id,128,'+split+'>(begin,end)';options={'leaf_capacity':128,'split':split,'coordinate_scale':'ldexp(uint32,-32)'}
        elif a.startswith('lsi_'):
            kind={'lsi_linear':'RV_LINEAR','lsi_quadratic':'RV_QUADRATIC','lsi_rstar':'RV_RSTAR','lsi_str':'RV_RSTAR'}[a];constructor='SpatialIndex::RTree::'+('createAndBulkLoadNewRTree' if a=='lsi_str' else 'createNewRTree+insertData');options={'fill_factor':.7 if kind=='RV_RSTAR' else .5,'index_capacity':16,'leaf_capacity':16,'variant':kind,'bulk_load':'BLM_STR' if a=='lsi_str' else False}
        elif a=='pgm':constructor='pgm::MultidimensionalPGMIndex<D,uint64_t,64>(begin,end)';options={'epsilon':64,'cell_shift':32-(64//d-1)}
        elif a=='nanoflann':constructor='nanoflann::KDTreeSingleIndexAdaptor(D,cloud,KDTreeSingleIndexAdaptorParams(16))';options={'leaf_max_size':16}
        elif a=='phtree':constructor='improbable::phtree::PhTreeMultiMap<D,Id>::emplace(key,id)'
        elif a=='cgal_kd':constructor='CGAL::Kd_tree<Traits>(begin,end); build()'
        elif a=='cgal_range':constructor='CGAL::Range_tree_2<RT>(begin,end)'
        elif a=='psi_kd':constructor='psi::kd_tree<tree_traits<P,orthogonal_split_rule<max_stretch_dim,object_median>>>::build(slice)'
        elif a=='psi_orth':constructor='psi::orth_tree<orth_tree_traits<P,orthogonal_split_rule<rotate_dim,spatial_median>,box_leaf_aug,box_interior_aug>>::build(slice)'
        elif a.startswith('psi_spac_'):constructor='psi::p_tree<tree_traits<P,spatial_filling_curve<'+('morton_curve' if a.endswith('z') else 'hilbert_curve')+'>>>::build(slice)'
        elif a=='pam':constructor='PamIndex::outer_map(entries,sum_uint32)';options={'reserve':'one per real prefix point','value':1}
        elif a=='pargeo':constructor='pargeo::buildKdt<2>(points,false,false,&items)';options={'argument_2':False,'argument_3':False}
        elif a=='pkd':constructor='cpdd::ParallelKDtree<PointType<uint32,2>>::build(slice,2)';options={'build_argument':2}
        elif a=='thst_quadtree':constructor='spatial::QuadTree<int64,ThstPoint,2,ThstIndexable>(lo,hi,begin,end)';options={'root_low':[0,0],'root_high':[4294967295,4294967295]}
        elif a=='thst_rtree':constructor='spatial::RTree<int64,ThstPoint,2,8,4,ThstIndexable>(begin,end)';options={'max_children':8,'min_children':4}
        elif a=='scan':constructor='square::Box<D>::contains(first_real_point,first_real_query)'
        else:constructor={'morton':'diskreport::morton_Morton::Morton(points)','morton_3d':'diskreport::morton3d::Morton3D(points)','morton_plus':'mortonplus::MortonPlus(points)','morton_plus_3d':'mortonplus3d::MortonPlus(points)','indexicon_rtree_point':'RTree<Id,double,D>(begin,end) point entries','indexicon_rtree_mbr':'RTree<Id,double,D>(begin,end) MBR entries','indexicon_mxcif_quadtree':'MXCIFQuadTreeNode<double,Id>(begin,end)','indexicon_octree':'OctreeNode<double,Id>(begin,end)'}.get(a)
    else:
        constructor={'Morton':'diskreport::morton_Morton::Morton(points)','MortonPlusCPP':'mortonplus::MortonPlus(points)','Morton3D':'diskreport::morton3d::Morton3D(points)','MortonPlus3D':'mortonplus3d::MortonPlus(points)','morton_d_dim':'diskreport::ddim::MortonDDim<D>(points)','MortonPlusDDim':'diskreport::ddimplus::MortonPlusDDim<D>(points)','esa_sprk_RUST_EXACT':'sprk::integer_reporting::IntegerPointSprk::new(points)','esa_sprk_RUST_EXACT_NOSIMD':'sprk::integer_reporting::IntegerPointSprk::new(points)','esa_sprk_RUST_EXACT_3D':'sprk::integer_reporting_3d::IntegerPointSprk3D::new(points)','esa_sprk_RUST_EXACT_DDIM':'sprk::Sprk<D,8,f64,u32>::new(coords)','esa_sprk_CHEATING_IDS_ONLY':'sprk::Sprk<D,8,f64,u32>::new(coords)','esa_sklearn_kd':'sklearn.neighbors.KDTree(coords)','esa_sklearn_ball':'sklearn.neighbors.BallTree(coords)','esa_snn':'snnpy.build_snn_model(coords,0)','brute_force':'Python exact integer distance(first_real_point,first_real_query)','postgres_zrange':'GenZOrderCode COPY generated row; CREATE INDEX points_z'}.get(a)
        if a=='esa_sprk_RUST_EXACT_NOSIMD':options['feature']='compiler-only'
    return dict(dimension=d,constructor=constructor or ('selected production constructor for '+a),explicit_options=options,unpassed_options='pinned upstream production constructor defaults')
