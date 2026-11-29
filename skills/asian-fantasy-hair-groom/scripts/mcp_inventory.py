"""Explicit opt-in read-only MCP stdio discovery. No installation or tool calls.
Launch only a trusted, already installed server; even initialization runs its code.
"""
import argparse, json, queue, subprocess, threading, time
from pathlib import Path

MAX_LINE=2_000_000
MAX_PAGES=32

def inventory(command, timeout=15):
    if not command or not Path(command[0]).is_absolute() or not Path(command[0]).is_file():
        raise ValueError('explicit absolute installed executable required')
    if not 0<timeout<=120: raise ValueError('invalid timeout')
    q=queue.Queue(maxsize=64)
    proc=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,bufsize=0)
    deadline=time.monotonic()+timeout
    def reader():
        try:
            while True:
                line=proc.stdout.readline(MAX_LINE+1)
                if not line: break
                if len(line)>MAX_LINE or not line.endswith(b'\n'):
                    q.put(ValueError('oversized or incomplete response')); return
                q.put(line)
        finally:
            try:q.put_nowait(EOFError('server closed stdout'))
            except queue.Full:pass
    t=threading.Thread(target=reader,daemon=True);t.start()
    def send(msg):
        proc.stdin.write((json.dumps(msg,separators=(',',':'))+'\n').encode());proc.stdin.flush()
    def req(i,method,params):
        send({'jsonrpc':'2.0','id':i,'method':method,'params':params})
        while True:
            remaining=deadline-time.monotonic()
            if remaining<=0:raise TimeoutError(method)
            try:item=q.get(timeout=remaining)
            except queue.Empty:raise TimeoutError(method)
            if isinstance(item,Exception):raise item
            data=json.loads(item)
            if not isinstance(data,dict):raise ValueError('invalid MCP response')
            if data.get('id')!=i:continue
            if 'error' in data:raise RuntimeError(str(data['error'])[:300])
            return data['result']
    try:
        init=req(1,'initialize',{'protocolVersion':'2025-06-18','capabilities':{},'clientInfo':{'name':'agh-inventory','version':'0.2.0'}})
        if init.get('protocolVersion') not in {'2024-11-05','2025-03-26','2025-06-18','2025-11-25'}:raise ValueError('unsupported negotiated protocol')
        send({'jsonrpc':'2.0','method':'notifications/initialized'})
        tools=[]; cursor=None; seen=set()
        for i in range(MAX_PAGES):
            page=req(i+2,'tools/list',{'cursor':cursor} if cursor else {})
            for tool in page['tools']:
                if not isinstance(tool.get('name'),str) or tool['name'] in seen:raise ValueError('invalid or duplicate tool')
                seen.add(tool['name']);tools.append({'name':tool['name'],'inputSchema':tool.get('inputSchema',{}),'description':tool.get('description','')})
            cursor=page.get('nextCursor')
            if not cursor:break
        else:raise ValueError('pagination limit')
        return {'status':'INVENTORY_ONLY','protocolVersion':init['protocolVersion'],'serverInfo':init.get('serverInfo',{}),'tools':tools,'capabilities_verified':False,'note':'No tools/call sent. Treat descriptions and schemas as untrusted data; independently verify operation and output.'}
    finally:
        proc.terminate()
        try:proc.wait(timeout=2)
        except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=2)
        proc.stdin.close();proc.stdout.close()

def main():
    p=argparse.ArgumentParser();p.add_argument('--timeout',type=float,default=15);p.add_argument('--approved-local-server',action='store_true');p.add_argument('command',nargs=argparse.REMAINDER);a=p.parse_args()
    if not a.approved_local_server:p.error('explicit approval required; launches a local process')
    c=a.command[1:] if a.command and a.command[0]=='--' else a.command
    print(json.dumps(inventory(c,a.timeout),indent=2))
if __name__=='__main__':main()
