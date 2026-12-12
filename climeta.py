"""Read PE/CLI metadata as bytes, never load or execute an assembly."""
import struct
import hashlib

# ECMA-335 table schemas and coded index layouts.
CODED = {'TR':(2,(2,1,27)), 'C':(2,(4,8,23)), 'CA':(5,(6,4,1,2,8,9,10,0,14,23,20,17,26,27,32,35,38,39,40,42,44,43)), 'FM':(1,(4,8)), 'DS':(2,(2,6,32)), 'MR':(3,(2,1,26,6,27)), 'S':(1,(20,23)), 'MD':(1,(6,10)), 'MF':(1,(4,6)), 'I':(2,(38,35,39)), 'CAT':(3,(None,None,6,10)), 'RS':(2,(0,26,35,1)), 'TM':(1,(2,6))}
SCHEMA = [
    'h s g g g','RS s s','i s s TR 4 6','4','h s b','6','i h h s b 8','8','h h s',
    '2 TR','MR s b','h C b','CA CAT b','FM b','h DS b','h i 2','i 4','b','2 20','20',
    'h s TR','2 23','23','h s b','h 6 S','2 MD MD','s','b','h MF s 26','i 4','i i','i',
    'i h h h h i b s s','i','i i i','h h h h i b s s b','i 35','i i i 35','i s b',
    'i i s s I','i i s I','2 2','h h TM s','MD b','42 TR']


def compressed(data, p):
    x = data[p]
    if x < 128:
        return x, p+1
    if x < 192:
        return ((x & 63) << 8) | data[p+1], p+2
    if x < 224:
        return ((x & 31) << 24) | int.from_bytes(data[p+1:p+4], 'big'), p+4
    raise ValueError('invalid compressed integer')


class Metadata:
    def __init__(self, path):
        self.data = d = path.read_bytes()
        u16, u32 = self.u16, self.u32
        if d[:2] != b'MZ':
            raise ValueError('not PE')
        pe = u32(60)
        if d[pe:pe+4] != b'PE\0\0':
            raise ValueError('invalid PE')
        opt = pe+24
        magic = u16(opt)
        if magic not in (0x10b, 0x20b):
            raise ValueError('unsupported PE')
        dd = opt + (112 if magic == 0x20b else 96)
        if u32(dd-4) < 15 or not u32(dd+14*8):
            raise ValueError('not managed CLI')
        self.sections = []
        for i in range(u16(pe+6)):
            p = opt+u16(pe+20)+40*i
            self.sections.append((u32(p+12), u32(p+16), u32(p+20)))
        md = self.offset(u32(self.offset(u32(dd+14*8))+8))
        if d[md:md+4] != b'BSJB':
            raise ValueError('invalid CLI metadata')
        p = (md+16+u32(md+12)+3)&~3
        n = u16(p+2); p += 4
        streams = {}
        for _ in range(n):
            a, size = u32(p), u32(p+4)
            q = d.index(0,p+8,min(p+48,len(d)))
            streams[d[p+8:q].decode('ascii')] = (md+a,size)
            p = (q+4)&~3
        self.strings,self.string_size = streams['#Strings']
        self.blobs,self.blob_size = streams['#Blob']
        start,size = streams.get('#~',streams.get('#-', (0,0)))
        if not start or start+size > len(d):
            raise ValueError('missing metadata tables')
        heap = d[start+6]
        valid = struct.unpack_from('<Q',d,start+8)[0]
        p = start+24
        counts = {}
        for i in range(64):
            if valid>>i&1:
                counts[i]=u32(p); p+=4
        if any(counts.get(i,0) for i in (3,5,7,19,22)):
            raise ValueError('unoptimized pointer tables unsupported')
        def width(x):
            if x.isdigit(): return 4 if counts.get(int(x),0)>=65536 else 2
            if x in ('h','i'): return 2 if x=='h' else 4
            if x in ('s','g','b'): return 4 if heap&{'s':1,'g':2,'b':4}[x] else 2
            bits,tabs=CODED[x]
            return 4 if max(counts.get(t,0) for t in tabs)>=1<<(16-bits) else 2
        self.tables={}
        for i,count in counts.items():
            if i>=len(SCHEMA):
                raise ValueError('unsupported metadata table '+str(i))
            ws=[width(x) for x in SCHEMA[i].split()]
            stride=sum(ws); end=p+stride*count
            if end>start+size: raise ValueError('truncated metadata table')
            fmt='<'+''.join('H' if w==2 else 'I' for w in ws)
            if i in (1,2,6,10,12,32,41):
                self.tables[i]=[None]+list(struct.iter_unpack(fmt,d[p:end]))
            p=end
        self.types={}
        self.owners={}
        rows=self.tables.get(2,[None])
        nested=dict(self.tables.get(41,[None])[1:])
        def typename(i, seen=()):
            if i in self.types: return self.types[i]
            if i in seen: raise ValueError('cyclic nested types')
            r=rows[i]
            name=self.string(r[1]); ns=self.string(r[2])
            full=typename(nested[i],seen+(i,))+'/'+name if i in nested else (ns+'.' if ns else '')+name
            self.types[i]=full
            return full
        for i,r in enumerate(rows[1:],1):
            name=typename(i)
            stop=rows[i+1][5] if i+1<len(rows) else counts.get(6,0)+1
            if not 1<=r[5]<=stop<=counts.get(6,0)+1: raise ValueError('invalid method list')
            for j in range(r[5],stop): self.owners[j]=name
        assembly=self.tables.get(32,[None])
        self.assembly=self.string(assembly[1][7]) if len(assembly)>1 else ''

    def u16(self,p): return struct.unpack_from('<H',self.data,p)[0]
    def u32(self,p): return struct.unpack_from('<I',self.data,p)[0]
    def offset(self,rva):
        for addr,size,pos in self.sections:
            if addr<=rva<addr+size: return pos+rva-addr
        raise ValueError('RVA outside file-backed section')
    def string(self,i):
        if not 0<=i<self.string_size: raise ValueError('bad string index')
        start=self.strings+i
        return self.data[start:self.data.index(0,start,self.strings+self.string_size)].decode('utf-8','replace')
    def blob(self,i):
        if not 0<=i<self.blob_size: raise ValueError('bad blob index')
        n,p=compressed(self.data,self.blobs+i)
        if p+n>self.blobs+self.blob_size: raise ValueError('bad blob length')
        return self.data[p:p+n]
    def body(self,row):
        if not row[0]: return b''
        p=self.offset(row[0]); first=self.data[p]
        if first&3==2: header,size=1,first>>2
        elif first&3==3: header,size=(self.u16(p)>>12)*4,self.u32(p+4)
        else: raise ValueError('unknown IL header')
        if header<1 or p+header+size>len(self.data): raise ValueError('bad method body')
        return self.data[p:p+header+size]
    def fingerprints(self, keys):
        result={k:[] for k in keys}
        for i,r in enumerate(self.tables.get(6,[None])[1:],1):
            key=self.owners.get(i,'?')+'::'+self.string(r[3])
            if key in result:
                sig=self.blob(r[4]); body=self.body(r)
                data=struct.pack('<HHI',r[1],r[2],len(sig))+sig+body
                result[key].append(hashlib.sha256(data).hexdigest())
        return {k:sorted(v) for k,v in result.items()}
    def method_names(self):
        return {self.owners.get(i,'?')+'::'+self.string(r[3]) for i,r in enumerate(self.tables.get(6,[None])[1:],1)}
    def plugins(self):
        """Decode BepInPlugin(string GUID,string Name,string Version) attributes."""
        result=[]
        for parent,ctor,value in self.tables.get(12,[None])[1:]:
            if parent&31!=3: continue  # HasCustomAttribute.TypeDef
            tag,index=ctor&7,ctor>>3
            if tag==3:  # MemberRef constructor
                r=self.tables[10][index]
                kind,idx=r[0]&7,r[0]>>3
                if kind==1:
                    t=self.tables[1][idx]
                    name=self.string(t[2])+'.'+self.string(t[1])
                elif kind==0: name=self.types[idx]
                else: continue
                if self.string(r[1])!='.ctor': continue
            elif tag==2: name=self.owners.get(index,'')
            else: continue
            if name not in ('BepInEx.BepInPlugin','BepInEx.BepInPluginAttribute'): continue
            d=self.blob(value)
            if d[:2]!=b'\x01\x00': raise ValueError('bad BepInPlugin attribute')
            p=2; fields=[]
            for _ in range(3):
                if d[p]==255: raise ValueError('null plugin attribute')
                n,p=compressed(d,p)
                if p+n>len(d): raise ValueError('truncated plugin attribute')
                fields.append(d[p:p+n].decode('utf-8','replace')); p+=n
            result.append(dict(zip(('guid','name','version'),fields)))
        return result
