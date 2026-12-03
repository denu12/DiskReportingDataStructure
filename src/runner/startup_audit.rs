//! First-real-record audit binding; no timer, fixture or query replacement.
use std::io::{Read,Seek,SeekFrom};
use std::os::unix::fs::MetadataExt;
use std::sync::OnceLock;
struct Probe{file:std::fs::File,algorithm:String,d:u32,n:u64,q:u64,point:Vec<u32>,record:Vec<u8>}
static PROBE:OnceLock<Probe>=OnceLock::new();
pub fn enabled()->bool{std::env::var_os("DRR_STARTUP_CONTEXT").is_some()}
fn expected(key:&str)->u64{std::env::var(format!("DRR_STARTUP_{}",key)).unwrap().parse().unwrap()}
fn validate(file:&std::fs::File){let m=file.metadata().unwrap();assert_eq!(m.dev(),expected("DEV"));assert_eq!(m.ino(),expected("INO"));assert_eq!(m.size(),expected("SIZE"));assert_eq!(m.mtime() as u64*1_000_000_000+m.mtime_nsec() as u64,expected("MTIME_NS"));}
fn u32r(f:&mut impl Read)->u32{let mut b=[0;4];f.read_exact(&mut b).unwrap();u32::from_le_bytes(b)}
fn u64r(f:&mut impl Read)->u64{let mut b=[0;8];f.read_exact(&mut b).unwrap();u64::from_le_bytes(b)}
pub fn dimension(f:&mut std::fs::File)->u32{if !enabled(){return u32r(f)}let mut head=[0;8];f.read_exact(&mut head).unwrap();if &head==b"ESA2D01\0"{2}else{f.seek(SeekFrom::Start(0)).unwrap();u32r(f)}}
pub fn bind(path:&str,algorithm:&str){if !enabled(){return}let mut file=std::fs::File::open(path).unwrap();validate(&file);let d=dimension(&mut file);let n=u64r(&mut file);let q=u64r(&mut file);assert!(n>0 && d>=2 && d<=1024);let mut record=vec![0;4*d as usize];file.read_exact(&mut record).unwrap();let point=record.chunks_exact(4).map(|c|u32::from_le_bytes(c.try_into().unwrap())).collect();assert!(PROBE.set(Probe{file,algorithm:algorithm.to_owned(),d,n,q,point,record}).is_ok());}
pub fn point<const D:usize>()->[u32;D]{let p=PROBE.get().unwrap();assert_eq!(p.d as usize,D);std::array::from_fn(|i|p.point[i])}
pub fn complete(operation:&str)->!{let p=PROBE.get().unwrap();validate(&p.file);let m=p.file.metadata().unwrap();let hex:String=p.record.iter().map(|b|format!("{:02x}",b)).collect();println!("{{\"status\":\"startup_complete\",\"scope\":\"partial_first_real_record\",\"phase\":\"first_actual_operation\",\"algorithm\":\"{}\",\"dimension\":{},\"declared_n\":{},\"declared_queries\":{},\"consumed_records\":1,\"first_record_hex\":\"{}\",\"operation\":\"{}\",\"input_stat\":{{\"dev\":{},\"ino\":{},\"size\":{},\"mtime_ns\":{}}},\"context\":{}}}",p.algorithm,p.d,p.n,p.q,hex,operation,m.dev(),m.ino(),m.size(),m.mtime() as u64*1_000_000_000+m.mtime_nsec() as u64,std::env::var("DRR_STARTUP_CONTEXT").unwrap());std::process::exit(0)}
