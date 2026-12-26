(() => {
  const films = [
    {name:'人物短片', note:'近景、换装和五个互动动作', src:'showcase.mp4', cover:'cover.png', time:14.4},
    {name:'掌心送星', note:'竖屏 · 从发夹到手心', src:'star.mp4', cover:'vertical-cover.png', time:3.8},
    {name:'模拟面捕', note:'同一组输入 · 左旧右新', src:'compare.mp4', cover:'compare-cover.png', time:5.2},
    {name:'透明叠加', note:'切换底色看发丝和星光', src:'star-cutout.webm', cover:'cutout-cover.png', time:3.8, alpha:true},
    {name:'造型对照', note:'拖动分界线 · 同机位', src:'comparison.png', cover:'portrait.png', still:true},
  ];
  const vector = {
    play:'<path d="M6 3 21 12 6 21Z" fill="currentColor"/>',
    pause:'<path d="M5 3H10V21H5ZM14 3H19V21H14Z" fill="currentColor"/>',
    zoom:'<path d="M3 9V3H9 M15 3H21V9 M21 15V21H15 M9 21H3V15" stroke="currentColor" stroke-width="1.9" fill="none"/>',
    shrink:'<path d="M3 9H9V3 M15 3V9H21 M21 15H15V21 M9 21V15H3" stroke="currentColor" stroke-width="1.9" fill="none"/>',
    compare:'<path d="M4 12H20 M8 8L4 12 8 16 M16 8L20 12 16 16" stroke="currentColor" stroke-width="1.7" fill="none"/>',
  };
  const icon = key => '<svg aria-hidden="true" viewBox="0 0 24 24">'+vector[key]+'</svg>';
  const glyph = (button,key,label) => {
    button.setAttribute('aria-label',label);
    button.title=label;
    button.innerHTML=icon(key);
  };

  class FilmList extends HTMLElement {
    connectedCallback() {
      const view=document.getElementById(this.getAttribute('for'));
      this.setAttribute('role','group');
      this.setAttribute('aria-label','选择作品');
      this.innerHTML=films.map((f,i)=>`
        <button class="choice" type="button" aria-pressed="${i===0}" aria-controls="${view.id}">
          <img src="${f.cover}" alt="">
          <span><strong>${f.name}</strong><small>${f.note}</small></span>
          <span class="duration">${f.still?icon('compare'):f.time.toFixed(1)+' s'}</span>
        </button>`).join('');
      const items=[...this.querySelectorAll('button')];
      items.forEach((button,i)=>{
        button.onclick=()=>{
          if (button.getAttribute('aria-pressed')==='true') return;
          items.forEach(b=>b.setAttribute('aria-pressed',String(b===button)));
          view.select(i);
          if (matchMedia('(max-width:56rem)').matches && view.getBoundingClientRect().top<0)
            view.scrollIntoView({block:'start'});
        };
      });
    }
  }

  class FilmViewer extends HTMLElement {
    connectedCallback() {
      this.innerHTML=`
        <div class="screen">
          <video muted playsinline preload="metadata"></video>
          <div class="wipe" hidden>
            <img src="comparison.png" class="after" alt="新版星盘造型">
            <div class="before"><img src="comparison.png" alt="上版星盘造型"></div>
            <span class="tag old">上版</span><span class="tag now">本轮</span>
            <div class="seam">${icon('compare')}</div>
            <input type="range" min="0" max="100" value="50" aria-label="调节上版画面的占比">
          </div>
          <div class="grounds" role="group" aria-label="透明视频底色" hidden>
            <button data-mat="grid" aria-pressed="true">格纹</button>
            <button data-mat="light" aria-pressed="false">浅底</button>
            <button data-mat="dark" aria-pressed="false">深底</button>
          </div>
          <p class="failure" role="alert" hidden>这段视频无法播放，请用支持该格式的播放器打开原片。</p>
        </div>
        <div class="transport">
          <button type="button" class="play"></button>
          <input class="seek" type="range" min="0" step="0.01" value="0" aria-label="播放进度">
          <span class="clock"></span>
          <span class="hint" hidden>拖动或用左右键对照</span>
          <a class="source">原片</a>
          <button type="button" class="expand"></button>
        </div>
        <span class="announce" aria-live="polite"></span>`;
      const el=sel=>this.querySelector(sel);
      const video=el('video'), play=el('.play'), seek=el('.seek'), expand=el('.expand');
      const wipe=el('.wipe'), split=el('.wipe input'), screen=el('.screen');
      const failure=el('.failure'), grounds=el('.grounds');
      const updateSplit=()=>{
        wipe.style.setProperty('--pos',split.value+'%');
        split.setAttribute('aria-valuetext','上版占 '+split.value+'%');
      };
      split.oninput=updateSplit;
      updateSplit();
      const toggle=()=>{
        if(video.paused)video.play().catch(e=>{if(e.name!=='AbortError') failure.hidden=false;});
        else video.pause();
      };
      play.onclick=video.onclick=toggle;
      const progress=()=>{
        const t=video.currentTime;
        seek.value=t;
        el('.clock').textContent=t.toFixed(1)+' / '+Number(seek.max).toFixed(1)+' s';
        seek.setAttribute('aria-valuetext',t.toFixed(1)+' 秒');
      };
      seek.oninput=()=>{video.currentTime=Number(seek.value);progress();};
      video.ontimeupdate=progress;
      video.onloadedmetadata=()=>{if(Number.isFinite(video.duration))seek.max=video.duration;progress();};
      video.onplay=()=>glyph(play,'pause','暂停');
      video.onpause=video.onended=()=>glyph(play,'play','播放');
      video.onerror=()=>{if(video.hasAttribute('src'))failure.hidden=false;};
      const syncExpand=()=>document.fullscreenElement===this?
        glyph(expand,'shrink','退出全屏'):glyph(expand,'zoom','全屏');
      syncExpand();
      expand.hidden=!document.fullscreenEnabled;
      expand.onclick=()=>document.fullscreenElement===this?document.exitFullscreen():this.requestFullscreen();
      this.onfullscreenchange=syncExpand;
      this.backgroundPause=()=>{if(document.hidden)video.pause();};
      document.addEventListener('visibilitychange',this.backgroundPause);
      const mats=[...grounds.querySelectorAll('button')];
      mats.forEach(b=>b.onclick=()=>{
        screen.dataset.mat=b.dataset.mat;
        mats.forEach(other=>other.setAttribute('aria-pressed',String(b===other)));
      });
      this.select=i=>{
        const film=films[i];
        video.pause();
        failure.hidden=true;
        video.hidden=play.hidden=seek.hidden=el('.clock').hidden=!!film.still;
        el('.hint').hidden=wipe.hidden=!film.still;
        el('.source').href=film.src;
        el('.source').textContent=film.still?'原图':'原片';
        el('.announce').textContent=film.name+'，'+film.note;
        grounds.hidden=!film.alpha;
        screen.dataset.mat=film.alpha ? grounds.querySelector('[aria-pressed=true]').dataset.mat : '';
        if(film.still){
          video.removeAttribute('src');
          split.value=50;
          updateSplit();
        }else{
          video.src=film.src;
          video.poster=film.cover;
          video.setAttribute('aria-label',film.name+'，无声');
          glyph(play,'play','播放');
          seek.max=film.time;
          progress();
        }
        video.load();
      };
      this.select(0);
    }

    disconnectedCallback() {
      document.removeEventListener('visibilitychange',this.backgroundPause);
    }
  }
  customElements.define('film-viewer',FilmViewer);
  customElements.define('film-list',FilmList);
})();
