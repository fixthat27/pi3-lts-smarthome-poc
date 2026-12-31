-- TechnicalOffice only. Resident, zero sleep. One authenticated request per connection.
local socket=require('socket')
local enc=require('encdec')
local json=require('json')
local function allowed()
  local m={}
  local function map(a,b,kind,lo,hi) m[a]={status=b or a,kind=kind,min=lo,max=hi} end
  for i=1,7 do
    map('0/2/'..i,'0/2/'..(100+i),'boolean')
    local k=(i-1)*6
    map('0/3/'..(k+1),'0/3/'..(k+4),'number',0,100)
    if i==1 or i==3 or i==6 or i==7 then map('0/3/'..(k+2),nil,'number',2700,6500) end
  end
  map('0/0/3',nil,'number',0,5)
  map('10/4/6',nil,'boolean')
  map('10/4/7',nil,'boolean')
  map('10/4/10',nil,'number',0,100)
  map('10/4/11',nil,'number',1,10)
  map('step',nil,'number',0,1)
  return m
end
local function enabled()
  require('apps')
  local cfg=config.getall('alpha609')
  if type(cfg)~='table' or cfg.mode~='live' or cfg.direction~='yes' or cfg.designated~='yes'
     or type(cfg.pilot)~='string' or not cfg.pilot:match('^L[1-5]$') or cfg.proof~=cfg.pilot then return false end
  for key in tostring(cfg.keys or ''):gmatch('[%w]+') do if key=='STEP' then return true end end
  return false
end
local function trivumRead(path)
  local host='192.0.2.254'
  local async=ngx and ngx.socket and ngx.socket.tcp
  local sock=async and ngx.socket.tcp() or require('socket').tcp()
  if not sock then return nil end
  local ok,body=pcall(function()
    sock:settimeout(async and 1200 or 1.2)
    if not sock:connect(host,80) then return end
    local line='GET '..path..' HTTP/1.0\r\nHost: '..host..'\r\nConnection: close\r\n\r\n'
    if not sock:send(line) then return end
    -- The controller closes the connection after its short XML response.
    local full,err,raw=sock:receive(4096)
    if full or err~='closed' or not raw or not raw:match('^HTTP/1%.[01] 200 ') then return end
    local xml=raw:match('\r\n\r\n(.*)$')
    if xml and xml:find('<userdata name="rc">0</userdata>',1,true) and xml:match('</rows>%s*$') then return xml end
  end)
  pcall(function() sock:close() end)
  if ok then return body end
end

local function zoneReady()
  local xml=trivumRead('/xml/zone/getAll.xml')
  if not xml then return false end
  for zone in xml:gmatch('<zone>(.-)</zone>') do
    if zone:match('<id>(%d+)</id>')=='0' then
      return zone:match('<description>(.-)</description>')=='Phòng Kỹ Thuật'
        and zone:match('<groupmaster>(%d+)</groupmaster>')=='255'
    end
  end
  return false
end
local function stepTrack(raw)
  if not zoneReady() then return 'zone' end
  local cmd=raw==1 and '400' or '401'
  if not trivumRead('/xml/zone/runCommand.xml?zone=@0&command='..cmd) then return 'trivum' end
  return nil
end



local function process(req)
  local m=allowed()
  local list=req.a
  assert(type(list)=='table' and #list>=1 and #list<=23)
  local out,seen={},{}
  for i,item in ipairs(list) do
    local a,op,v=item[1],item[2],item[3]
    local spec=assert(m[a])
    assert(not seen[a])
    seen[a]=true
    if a=='step' then assert(op=='set' and #list==1)
    else assert(grp.find(a) and grp.find(spec.status)) end
    if op=='read' then v=grp.getvalue(spec.status)
    elseif op=='delta' then
      assert(spec.kind=='number' and (spec.max==100 or spec.max==6500))
      local old=grp.getvalue(spec.status)
      assert(type(old)=='number' and old>=spec.min and old<=spec.max and type(v)=='number' and math.abs(v)<=spec.max)
      v=math.max(spec.min,math.min(spec.max,math.floor(old+v+.5)))
    else assert(op=='set') end
    if op~='read' then
      assert(type(v)==spec.kind)
      if spec.kind=='number' then assert(v==math.floor(v) and v>=spec.min and v<=spec.max) end
    end
    out[i]={a,op,v}
  end
  if req.preview==false then
    for _,x in ipairs(out) do
      if x[2]~='read' then
        if x[1]=='step' then assert(enabled() and not stepTrack(x[3]))
        else
          assert(grp.write(x[1],x[3])~=false)
          if x[1]=='10/4/11' then socket.sleep(.35) end
        end
      end
    end
  end
  return out
end
if PKT_TEST_ONLY then return process end
local function serve(c)
  c:settimeout(1.5,'t')
  local peer=c:getpeername()
  if peer~='192.0.2.36' and peer~='192.0.2.213' then return end
  local key=storage.get('alpha.voice608.v1')
  if type(key)~='string' or #key~=64 then return end
  local f=assert(io.open('/dev/urandom','rb'))
  local nonce=enc.sha256(f:read(32))
  f:close()
  assert(c:send(nonce..'\n'))
  local len=tonumber(c:receive(4))
  assert(len and len>0 and len<=3500)
  local mac=assert(c:receive(64))
  local payload=assert(c:receive(len))
  local expected=enc.hmacsha256('in:'..nonce..payload,key)
  local same=true
  for i=1,64 do if mac:byte(i)~=expected:byte(i) then same=false end end
  assert(same)
  local ok,r=pcall(process,json.decode(payload))
  local body=json.encode({ok=ok,result=ok and r or {}})
  c:send(enc.hmacsha256('out:'..nonce..body,key)..body..'\n')
end
if not alpha608srv then
  alpha608srv=socket.bind('192.0.2.253',47963,4)
  if not alpha608srv then socket.sleep(5) return end
  alpha608srv:settimeout(1)
end
local cli=alpha608srv:accept()
if cli then
  pcall(serve,cli)
  cli:close()
  socket.sleep(.08)
end
