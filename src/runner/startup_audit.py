"""Native Python startup binding shared by the real production Python drivers."""
import hashlib,json,os,struct

def enabled():return 'DRR_STARTUP_CONTEXT' in os.environ

class Probe:
    def __init__(self,path,algorithm):
        self.file=open(path,'rb');self.algorithm=algorithm
        self.identity=os.fstat(self.file.fileno());self.validate()
        prefix=self.file.read(8);self.square=prefix==b'SQUARE1\0'
        if self.square:self.dimension,self.n,self.queries=struct.unpack('<IQQ',self.file.read(20))
        elif prefix==b'ESA2D01\0':self.dimension=2;self.n,self.queries=struct.unpack('<QQ',self.file.read(16))
        else:self.file.seek(0);self.dimension,self.n,self.queries=struct.unpack('<IQQ',self.file.read(20))
        self.point_offset=self.file.tell();self.record=self.file.read(4*self.dimension)
        if not self.n or len(self.record)!=4*self.dimension:raise ValueError('Startup requires one nonempty real point')
        self.point=struct.unpack('<'+'I'*self.dimension,self.record)
    def validate(self):
        st=os.fstat(self.file.fileno())
        for field,key in [('st_dev','DEV'),('st_ino','INO'),('st_size','SIZE'),('st_mtime_ns','MTIME_NS')]:
            if getattr(st,field)!=int(os.environ['DRR_STARTUP_'+key]):raise ValueError('Original input certificate changed')
    def first_query(self):
        if not self.queries:raise ValueError('Control startup requires a real query')
        self.file.seek(self.point_offset+4*self.dimension*self.n)
        center=struct.unpack('<'+'I'*self.dimension,self.file.read(4*self.dimension))
        if self.square:return center,struct.unpack('<'+'I'*self.dimension,self.file.read(4*self.dimension))
        lo,hi=struct.unpack('<QQ',self.file.read(16));return center,lo+(hi<<64)
    def loaded_identity(self):
        import sys,importlib.metadata
        from pathlib import Path
        modules=[]
        selected={'sklearn.neighbors._kd_tree','sklearn.neighbors._ball_tree','snnpy','snnpy.snnpy','scipy.linalg._fblas','scipy.linalg._flapack','numpy._core._multiarray_umath'}
        def identity(path):
            path=Path(path).resolve()
            with path.open('rb') as stream:sha=hashlib.file_digest(stream,'sha256').hexdigest()
            st=path.stat();return dict(path=str(path),sha256=sha,device=st.st_dev,inode=st.st_ino,size=st.st_size)
        for name in sorted(selected & set(sys.modules)):
            path=getattr(sys.modules[name],'__file__',None)
            if path:modules.append(dict(module=name,**identity(path)))
        packages=[]
        for name in ('numpy','scipy','scikit-learn'):
            if {'scikit-learn':'sklearn'}.get(name,name) not in sys.modules:continue
            try:
                dist=importlib.metadata.distribution(name)
                metadata=[]
                for item in dist.files or []:
                    if str(item).endswith(('.dist-info/RECORD','.dist-info/METADATA','.dist-info/WHEEL')):metadata.append(identity(dist.locate_file(item)))
                packages.append(dict(distribution=name,version=dist.version,wheel_metadata=metadata))
            except importlib.metadata.PackageNotFoundError:pass
        mappings=[]
        for line in Path('/proc/self/maps').read_text().splitlines():
            fields=line.split(maxsplit=5)
            if len(fields)!=6 or not any(name in fields[5] for name in ('libsfc_esa2026','libpq.so')):continue
            info=identity(fields[5]);
            if info['inode']!=int(fields[4]):raise ValueError('Loaded native library was replaced during startup')
            if info not in mappings:mappings.append(info)
        return dict(modules=modules,packages=packages,mapped_native_libraries=mappings)

    def complete(self,operation):
        self.validate();st=os.fstat(self.file.fileno())
        result=dict(status='startup_complete',scope='partial_first_real_record',phase='first_actual_operation',algorithm=self.algorithm,dimension=self.dimension,declared_n=self.n,declared_queries=self.queries,consumed_records=1,first_record_hex=self.record.hex(),operation=operation,input_stat=dict(dev=st.st_dev,ino=st.st_ino,size=st.st_size,mtime_ns=st.st_mtime_ns),context=json.loads(os.environ['DRR_STARTUP_CONTEXT']))
        result['loaded_runtime_identity']=self.loaded_identity()
        result['selected_native_type']=getattr(self,'selected_native_type',None)
        self.file.close();print(json.dumps(result));raise SystemExit(0)
