import json,re,base64,sys,os
AF=sys.argv[1]; OUT=sys.argv[2]; H=os.path.expanduser
D=H('~/Desktop/new_train_capture/docs/실제영상결과/수정안_1208')
A={ '950143a058fc210b0cfb6fc91c1d8c4e':(D+'/area_trim.png','image/png'),
    'ece44bea9c2ff3c15ca2e54c078093dc':(D+'/area_full.png','image/png'),
    '559b55f300e64116c22b0943e02c1ff2':(H('~/Desktop/new_train_capture/docs/실제영상결과/roi_change.jpg'),'image/jpeg'),
    '8ba2b974a33e6661c5327a4f2d6ee248':(H('~/Desktop/new_train_capture/docs/제어판/03_roi_draw.png'),'image/png'),
    '21757be6e6cfef98c4317c04843dabcd':(D+'/first508.jpg','image/jpeg'),
    '3a7eb658ad49fc1e6fda3e0d10833d04':(D+'/sim_final_poster.jpg','image/jpeg'),
    '4ab8aeab4e784667a8245dcaf212b782':(D+'/sim_final_short.mp4','video/mp4'),
    '2545fc45a6700bf788c85eb0707be506':(H('~/railcam/report3/still_blue.jpg'),'image/jpeg'),
    '9dbd50677fcdfdad9ea122bb03a07fe4':(H('~/railcam/report3/clip_blue.mp4'),'video/mp4'),
    'a57597ed2e7a951c40e7c666bb9354fe':('camera.jpg','image/jpeg'),
    '8be4bba55cd891050dab8cd76f49883f':('camera.mp4','video/mp4'),
    '2c77b3123fd75534ada7622fba231fe1':('result.jpg','image/jpeg'),
    'e691643a549341c6c353f9fc1f7523d8':('result.mp4','video/mp4') }
def uri(i):
    p,t=A[i]; return f'data:{t};base64,'+base64.b64encode(open(p,'rb').read()).decode()
d=json.load(open(AF+'/deck.json')); css=open(AF+'/deck.css',encoding='utf-8').read()
body=[]
for sid in d['order']:
    h=open(f'{AF}/slides/{sid}.html',encoding='utf-8').read().strip()
    def vid(m):
        tag=m.group(0); src=re.search(r'src="/?_blob/([0-9a-f]+)"',tag).group(1); v=re.search(r'data-video="/?_blob/([0-9a-f]+)"',tag).group(1)
        cls=re.search(r'class="([^"]*)"',tag).group(1); st=re.search(r'style="([^"]*)"',tag); alt=re.search(r'alt="([^"]*)"',tag)
        return f'<video class="{cls}"'+(f' style="{st.group(1)}"' if st else '')+f' poster="{uri(src)}" src="{uri(v)}" controls muted loop playsinline preload="metadata"'+(f' aria-label="{alt.group(1)}"' if alt else '')+'></video>'
    h=re.sub(r'<img[^>]*data-video="[^"]*"[^>]*>',vid,h)
    h=re.sub(r'src="/?_blob/([0-9a-f]+)"',lambda m:f'src="{uri(m.group(1))}"',h)
    assert '_blob' not in h, sid
    body.append(h)
fonts=''.join(f'<link rel="stylesheet" href="{f["href"]}" media="print" onload="this.media=&quot;all&quot;">' for f in d['faces'].values())
shell='''html,body{margin:0;height:100%;background:#0B1020;overflow:hidden}
#stage{position:absolute;left:50%;top:50%;width:1920px;height:1080px;transform-origin:0 0}
#stage>section{position:absolute;inset:0;width:1920px;height:1080px;box-sizing:border-box;overflow:hidden}
#stage>section.off{display:none}
section>aside{display:none}
#bar{position:fixed;left:0;right:0;bottom:0;height:44px;display:flex;align-items:center;justify-content:center;gap:14px;font:15px 'Noto Sans KR',Arial,sans-serif;color:#C9D2E3;background:rgba(11,16,32,.85);opacity:.25;transition:opacity .2s}
#bar:hover{opacity:1}
#bar button{font:inherit;color:#F3F1EA;background:#24304F;border:0;border-radius:6px;padding:6px 14px;cursor:pointer}
#notes{position:fixed;left:0;right:0;bottom:44px;max-height:30%;overflow:auto;padding:14px 24px;font:17px/1.6 'Noto Sans KR',Arial,sans-serif;color:#F3F1EA;background:rgba(11,16,32,.94);display:none}
#notes.on{display:block}
@media print{@page{size:1920px 1080px;margin:0}html,body{height:auto;overflow:visible;background:none}#bar,#notes{display:none!important}#stage{position:static;transform:none!important;width:auto;height:auto}#stage>section,#stage>section.off{position:relative;display:flex;break-after:page}*{-webkit-print-color-adjust:exact;print-color-adjust:exact}}'''
js='''(function(){var S=[].slice.call(document.querySelectorAll('#stage>section')),st=document.getElementById('stage'),pg=document.getElementById('pg'),nt=document.getElementById('notes'),i=0;
function fit(){var k=Math.min(innerWidth/1920,(innerHeight-0)/1080);st.style.transform='scale('+k+') translate(-50%,-50%)';}
function show(n){i=Math.max(0,Math.min(S.length-1,n));S.forEach(function(s,j){s.classList.toggle('off',j!==i);var v=s.querySelector('video');if(v){if(j===i){v.currentTime=0;var p=v.play();if(p&&p.catch)p.catch(function(){});}else v.pause();}});
pg.textContent=(i+1)+' / '+S.length;var a=S[i].querySelector('aside');nt.textContent=a?a.textContent:'';try{history.replaceState(null,'','#'+(i+1));}catch(e){}}
document.getElementById('navPrev').onclick=function(){show(i-1)};document.getElementById('navNext').onclick=function(){show(i+1)};document.getElementById('nb').onclick=function(){nt.classList.toggle('on')};
addEventListener('keydown',function(e){var k=e.key;if(k==='ArrowRight'||k==='PageDown'||k===' '||k==='Enter'){e.preventDefault();show(i+1)}else if(k==='ArrowLeft'||k==='PageUp'||k==='Backspace'){e.preventDefault();show(i-1)}else if(k==='Home')show(0);else if(k==='End')show(S.length-1);else if(k==='n'||k==='N')nt.classList.toggle('on');else if(k==='f'||k==='F'){if(document.fullscreenElement)document.exitFullscreen();else document.documentElement.requestFullscreen&&document.documentElement.requestFullscreen();}});
addEventListener('resize',fit);fit();show((parseInt(location.hash.slice(1))||1)-1);})();'''
html='<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+d['title'].replace(' (수정안 12-08)','')+'</title>'+fonts+'<style>'+css+shell+'</style></head><body><div id="stage">'+'\n'.join(body)+'</div><div id="notes"></div><div id="bar"><button id="navPrev">◀ 이전</button><span id="pg"></span><button id="navNext">다음 ▶</button><button id="nb">발표자 노트 (N)</button><span>← → 키로 넘기기 · F 전체 화면</span></div><script>'+js+'</script></body></html>'
open(OUT,'w',encoding='utf-8').write(html); print(len(html)/1e6,'MB',len(body),'slides')
