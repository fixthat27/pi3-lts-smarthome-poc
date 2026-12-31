"""Voice dialogue with short-lived recommendations. No free text reaches the bus."""
from taste import *
class Chat:
 def __init__(self,clock=time.monotonic):
    self.clock=clock;self.recent=[]
    self.until=0
    self.recommendation=None
    self.topic=None
    self.reason=None
    self.asking=False
 def reset(self):
    self.recent=[];self.until=0;self.topic=None;self.reason=None;self.recommendation=None;self.asking=False
 def remember(self,ctx,p,brain,proposal=False):
    self.until=self.clock()+60
    self.topic=ctx
    if p not in self.recent:self.recent.append(p)
    self.recommendation=p if proposal else None
    self.asking=False
    self.reason={'work':'whywork','relax':'whyrelax','guest':'whyguest','party':'whyparty','energy':'whyenergy','random':'whynew','change':'whynew'}.get(ctx)
    if not self.reason:self.reason='whylike' if brain.score(p,brain.clock(),ctx)>0 else 'whytime' if ctx=='any' else 'whynew'
 def turn(self,text,brain,submit,preview):
    t=clean(text)
    t=re.sub(r'^(?:an pha ơi|alpha ơi|em ơi|em) ','',t)
    t=re.sub(r'(?: (?:đi|nhé|nha|em|ạ|giúp anh|cho anh|với))+$','',t)
    if self.clock()>=self.until:self.reset()
    if t in ('biết làm gì','làm được gì','làm được những gì','có thể làm gì','biết làm những gì','giúp được gì cho anh','có thể giúp gì cho anh','hướng dẫn anh'):
        return ['mu_help'],None,None
    if self.until:
        t=re.sub(r' (?:ạ|ấy|vậy|nhỉ|nữa nhỉ|không nhỉ|nào em|được không em|vậy em|anh xem|hay hơn)$','',t)
        if has(t,'khác|khác nữa|khắc|khát|khác biệt|mới hơn|còn gì|còn loại|còn bài|còn kiểu|còn thể loại|còn lựa chọn|gợi ý nữa|gợi ý tiếp|đổi gợi ý|đổi cái|có gì nữa|cái nữa|bài nữa') and not has(t,'đừng|chưa|hủy|huỷ|khỏi|dừng|bỏ qua|tắt|đèn|bật|mở|phát|chuyển bài|đổi bài|đổi gu|không cần|không muốn|không đổi|không thích|khoan'):
            t='còn loại khác không'
        if (has(t,'vì sao|tại sao|lý do|sao lại|sao em chọn') and self.reason and not has(t,'đèn|tắt|bật|loa|dừng')):
            t='vì sao'
    if self.until and t in ('thôi','thôi bỏ qua','bỏ qua','không','không cần','không nghe nữa đâu','thôi khỏi','thôi không cần','hủy','huỷ'):
        self.reset();return ['mu_cancel'],None,None
    if self.until and t in ('vì sao','tại sao','tại sao vậy','sao thế','vì sao vậy','sao lại chọn bài này','sao em chọn bài này','sao em chọn nhạc này','sao em lại chọn nhạc này','vì sao em chọn','sao em chọn thế','sao em chọn','tại sao lại chọn bài này','sao lại chọn nhạc này','vì sao chọn bài này','sao lại chọn bài đó','sao chọn bài này') and self.reason:
        self.until=self.clock()+60
        return ['mu_'+self.reason],None,None
    if self.recommendation and t in ('nghe thử','bật thử','cho anh nghe thử','bật đi anh nghe','bật luôn','bật bài đó','mở thử','phát thử','bật cái đó','bật','nghe luôn','bật nhạc đó','mở luôn','chốt bài này','ừ','ok','được','ừ được','okie','chốt','nghe đi','bật đi') and '?' not in text:
        p=self.recommendation;ctx=self.topic
        self.reset()
        return None,[action(LIST,p),action(PLAY,True)],ctx
    if t in ('tư vấn nhạc','tư vấn cho anh nghe nhạc','anh đang phân vân','anh muốn nghe nhạc mà chưa biết nghe gì','anh chưa biết nghe gì','anh nên nghe nhạc gì','anh nên nghe gì','anh muốn nghe nhạc'):
        self.reset();self.until=self.clock()+60;self.asking=True
        return ['mu_ask'],None,None
    ctx=None
    if t in ('gợi ý','gợi ý nhạc','hôm nay nghe gì','hôm nay nghe gì nhỉ','hôm nay nghe nhạc gì','hôm nay nghe nhạc gì nhỉ','giờ nghe gì','có nhạc gì hay','có nhạc gì hay không','chọn giúp anh một bài','đề xuất nhạc','gợi ý cho anh','gợi ý cho anh đi','anh nên nghe gì hôm nay'):
        ctx='any'
    elif t in ('anh hơi mệt','anh mệt quá','anh đang mệt','hôm nay anh hơi mệt','anh muốn nghỉ ngơi','anh muốn thư giãn','anh hơi căng thẳng'):ctx='relax'
    elif t in ('anh buồn ngủ quá','anh cần tỉnh táo','anh đang buồn ngủ'):ctx='energy'
    elif t in ('anh sắp có khách','anh chuẩn bị tiếp khách','sắp có khách','chuẩn bị có khách'):ctx='guest'
    elif t in ('anh muốn tập trung làm việc','anh cần tập trung','anh đang làm việc'):ctx='work'
    elif self.until and t in ('khác','còn gì khác','còn gì khác không','còn loại khác không','còn loại nào khác không','còn bài khác không','còn nhạc khác không','loại khác','gợi ý khác','đổi gợi ý','còn gì nữa','đổi cái khác','khác nữa','cái khác'):
        ctx=self.topic or 'any'
    elif self.asking or self.recommendation:
        ctx={'nhẹ':'relax','nhạc nhẹ':'relax','nhẹ nhàng':'relax','chill':'relax','thư giãn':'relax','tập trung':'work','làm việc':'work','sôi động':'party','nhạc vui':'party','nhạc sôi động':'party','vui':'party','tiếp khách':'guest','để em chọn':'any','tùy em':'any','tỉnh ngủ':'energy','nhẹ thôi':'relax'}.get(t)
    if ctx:
        p=brain.pick(ctx,self.recommendation)
        candidates=list(pool.get(ctx,ids))
        options=[x for x in candidates if x not in self.recent and x!=self.recommendation]
        if not options:
            self.recent=[self.recommendation]
            options=[x for x in candidates if x!=self.recommendation]
        if p not in options:p=max(options,key=lambda x:brain.score(x,brain.clock(),ctx))
        self.remember(ctx,p,brain,True)
        return ['mu_suggest','p'+str(p),'mu_confirm'],None,None
    # If the user changed their mind to a room/device command, clear recommendation and let the command execute.
    if self.until and not has(t,'đừng|chưa cần|không cần|không muốn|khoan|hủy|huỷ') and (has(t,'đèn|nhạc|loa|âm lượng|cảnh|phòng|kiểm tra|check') or (has(t,'bật|mở|tắt|chuyển|đổi|tăng|giảm|chỉnh') and len(t.split())>=3)):
        self.reset()
        return None,None,None
    if self.recommendation and has(t,'đừng|chưa cần|không cần|không muốn|bỏ qua|khoan|hủy|huỷ'):
        self.reset()
        return ['mu_cancel'],None,None
    if self.recommendation and (t.endswith(' không') or t.endswith(' nhỉ')) and not has(t,'đèn|loa|nhạc đang|âm lượng|kiểm tra|trạng thái|nhớ|thích'):
        p=brain.pick(self.topic or 'any',self.recommendation)
        candidates=list(pool.get(self.topic or 'any',ids))
        options=[x for x in candidates if x not in self.recent and x!=self.recommendation]
        if not options:
            self.recent=[self.recommendation]
            options=[x for x in candidates if x!=self.recommendation]
        if p not in options:p=max(options,key=lambda x:brain.score(x,brain.clock(),self.topic or 'any'))
        self.remember(self.topic or 'any',p,brain,True)
        return ['mu_suggest','p'+str(p),'mu_confirm'],None,None
    return None,None,None
