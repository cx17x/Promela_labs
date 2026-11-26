'use strict';
const $ = id => document.getElementById(id);
const names={OUTSIDE:'Снаружи',APPROACH:'Подходит к станции',REQUESTING:'Запрашивает доступ',WAITING:'Проверяет возможность входа',ENTERED:'Вошёл в зону',LOADING:'Загружает деталь',UNLOADING:'Выгружает деталь',DONE:'Операция завершена',LEAVING:'Выходит — зона ещё занята',RELEASING:'Вышел, снимает флаг'};
let data=window.SCENARIOS, index=0, selected=0, timer=null, imported=false;
const frames=()=>data.scenarios[selected].frames;
const motion=[null,null];
function moveArm(i,target){
 cancelAnimationFrame(motion[i]);const arm=$('arm'+i),joint=$('joint'+i);
 const start=arm.getAttribute('points').trim().split(/[ ,]+/).map(Number);const began=performance.now();
 const duration=matchMedia('(prefers-reduced-motion: reduce)').matches?0:Math.min(450,Number($('speed').value)*0.8);
 function tick(now){const t=duration?Math.min(1,(now-began)/duration):1;const eased=1-Math.pow(1-t,3);const v=target.map((n,j)=>start[j]+(n-start[j])*eased);arm.setAttribute('points',`${v[0]},${v[1]} ${v[2]},${v[3]} ${v[4]},${v[5]}`);joint.setAttribute('cx',v[2]);joint.setAttribute('cy',v[3]);if(t<1)motion[i]=requestAnimationFrame(tick);}
 motion[i]=requestAnimationFrame(tick);
}
function pause(){clearInterval(timer);timer=null;$('play').textContent='Запуск';}
function render(){const f=frames()[index],prev=frames()[Math.max(0,index-1)];
 for(let i=0;i<2;i++){const phase=f.phase[i];$('phase'+i).textContent=names[phase];$('flag'+i).textContent='Флаг намерения: '+(f.flag[i]?'поднят':'опущен');
 const base=i?690:110; const active=f.inside[i];const approach=['APPROACH','REQUESTING','WAITING'].includes(phase);
 const joint=active?(i?535:265):(i?625:175);const tip=active?(i?420:380):approach?(i?515:285):(i?565:235);
 moveArm(i,[base,195,joint,active?110:130,tip,active?185:165]);
 }
 updateGraphs(f);
 const occupant=f.inside.findIndex(Boolean);$('station').textContent=occupant<0?'Свободна':'Занята: '+occupant;$('zoneLabel').textContent=occupant<0?'В зоне никого нет':'Зону занимает манипулятор '+occupant;
 $('turn').textContent=f.turn;$('priority').textContent=f.flag.every(Boolean)?`Оба флага подняты. Очередь при споре: ${f.turn}. Если другой уже внутри, он сначала закончит посещение.`:'При одном запросе значение очереди не мешает входу.';
 $('counter').textContent=`Кадр ${index+1} / ${frames().length}`;$('seek').max=frames().length-1;$('seek').value=index;$('back').disabled=index===0;$('next').disabled=index===frames().length-1;
 const changed=[0,1].filter(i=>prev.phase[i]!==f.phase[i]);$('explanation').textContent=index===0?'Начало сохранённого фрагмента.':changed.map(i=>`Манипулятор ${i}: ${names[f.phase[i]].toLowerCase()}.`).join(' ')||'Изменились общие переменные модели.';
 if(index===frames().length-1){pause();$('explanation').textContent+=' Конец сохранённого фрагмента.';}
 $('source').textContent=(imported?'Источник: загруженный JSON (происхождение не проверено) · начальное значение ':'Источник: симуляция SPIN · сценарий с начальным значением ')+data.scenarios[selected].seed+' · ограниченный фрагмент выполнения';
}
function setup(){pause();createGraphs();selected=0;index=0;$('scenario').replaceChildren(...data.scenarios.map((s,i)=>{const o=document.createElement('option');o.value=i;o.textContent=s.name;return o;}));render();}
$('play').onclick=()=>{if(timer){pause();return;}if(index===frames().length-1)index=0;$('play').textContent='Пауза';timer=setInterval(()=>{index++;render();},Number($('speed').value));render();};
$('next').onclick=()=>{pause();index=Math.min(index+1,frames().length-1);render();};$('back').onclick=()=>{pause();index=Math.max(0,index-1);render();};$('reset').onclick=()=>{pause();index=0;render();};$('scenario').onchange=e=>{pause();selected=Number(e.target.value);index=0;render();};$('seek').oninput=e=>{pause();index=Number(e.target.value);render();};$('speed').onchange=()=>{if(timer){pause();$('play').click();}};
function validate(d){if(!d||!Array.isArray(d.scenarios)||!d.scenarios.length)throw Error('Нет сценариев');for(const s of d.scenarios){if(typeof s.name!=='string'||!Array.isArray(s.frames)||!s.frames.length)throw Error('Пустой сценарий');for(const f of s.frames){if(!Array.isArray(f.phase)||f.phase.length!==2||!f.phase.every(p=>Object.hasOwn(names,p))||!Array.isArray(f.flag)||f.flag.length!==2||!f.flag.every(v=>v===0||v===1)||!Array.isArray(f.inside)||f.inside.length!==2||!f.inside.every(v=>v===0||v===1)||![0,1].includes(f.turn)||f.inside[0]+f.inside[1]>1)throw Error('Некорректное состояние');for(let i=0;i<2;i++){if(f.inside[i]&&!f.flag[i]||(['ENTERED','LOADING','UNLOADING','DONE','LEAVING'].includes(f.phase[i]))!==!!f.inside[i])throw Error('Несогласованные фаза, зона и флаг');}}}}
$('upload').onchange=async e=>{pause();try{const file=e.target.files[0];if(!file)return;if(file.size>5000000)throw Error('Файл слишком большой');const d=JSON.parse(await file.text());validate(d);data=d;imported=true;setup();$('error').textContent='';}catch(err){$('error').textContent='Не удалось прочитать сценарии: '+err.message+'. Выберите файл, созданный экспортёром.';}};

const graphNodes=[
 ['OUTSIDE',180,65,'Снаружи'],['APPROACH',180,130,'Подход'],
 ['REQUESTING',180,195,'Запрос доступа'],['WAITING',180,260,'Ожидание входа'],
 ['ENTERED',180,325,'Вход в зону'],['LOADING',95,405,'Загрузка'],
 ['UNLOADING',265,405,'Выгрузка'],['DONE',180,485,'Работа завершена'],
 ['LEAVING',180,550,'Выход из зоны'],['RELEASING',180,615,'Снятие флага']
];
function createGraphs(){for(let robot=0;robot<2;robot++){
 const paths=['M180 89V106','M180 154V171','M180 219V236','M180 284V301','M160 349L95 381','M200 349L265 381','M95 429L160 461','M265 429L200 461','M180 509V526','M180 574V591','M110 615H18V65H110'];
 const svg=`<svg class="phasegraph" style="--robot:${robot?'#a34c23':'#286494'}" viewBox="0 0 360 665" role="img" aria-label="Граф фаз манипулятора ${robot}"><defs><marker id="arrow${robot}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="#aab7ad"/></marker></defs><text class="graph-title" x="180" y="25" text-anchor="middle">Манипулятор ${robot}</text>${paths.map(d=>`<path class="graphedge" d="${d}" marker-end="url(#arrow${robot})"/>`).join('')}${graphNodes.map(([phase,x,y,label])=>`<g class="state" data-phase="${phase}" transform="translate(${x},${y})"><rect x="-73" y="-24" width="146" height="48" rx="8"/><text text-anchor="middle" y="-2">${label}</text><text class="now" text-anchor="middle" y="15">СЕЙЧАС</text></g>`).join('')}</svg>`;
 $('graph'+robot).innerHTML=svg;
}
 $('graphShared').innerHTML=$('graph0').innerHTML.replaceAll('arrow0','arrowShared').replace('Манипулятор 0</text>','Фазы двух манипуляторов</text>');
 for(const n of $('graphShared').querySelectorAll('.state')){n.querySelector('.now').remove();for(let i=0;i<2;i++){const g=document.createElementNS('http://www.w3.org/2000/svg','g');g.dataset.robot=i;g.innerHTML=`<circle cx="${i?14:-14}" cy="13" r="9" fill="${i?'#a34c23':'#286494'}"/><text class="marker-label" x="${i?14:-14}" y="17" text-anchor="middle">${i}</text>`;n.append(g);}}
}
function updateGraphs(frame){for(let i=0;i<2;i++)for(const node of $('graph'+i).querySelectorAll('.state')){const active=node.dataset.phase===frame.phase[i];node.classList.toggle('current',active);if(active)node.setAttribute('aria-current','step');else node.removeAttribute('aria-current');}
 for(const node of $('graphShared').querySelectorAll('.state')){node.classList.toggle('current',frame.phase.includes(node.dataset.phase));for(const marker of node.querySelectorAll('[data-robot]'))marker.style.display=frame.phase[Number(marker.dataset.robot)]===node.dataset.phase?'':'none';}
}

setup();
