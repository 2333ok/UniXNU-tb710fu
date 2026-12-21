import struct,sys,pathlib,subprocess
b=pathlib.Path(sys.argv[1]).read_bytes()
for arg in sys.argv[2:]:
 addr,z=(int(a,16) for a in arg.split(','))
 p=32
 for _ in range(struct.unpack_from('<I',b,16)[0]):
  c,n=struct.unpack_from('<II',b,p)
  if c==25:
   v,s,o,l=struct.unpack_from('<4Q',b,p+24)
   if v<=addr<v+l:
    raw=b[o+addr-v:o+addr-v+z]
    out=subprocess.check_output(['llvm-mc','-disassemble','-triple=aarch64','-mattr=+pauth'],input=' '.join(hex(i) for i in raw),text=True)
    for i,line in enumerate(out.strip().splitlines()[1:]):print(hex(addr+4*i),line)
  p+=n
